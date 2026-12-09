import asyncio
import base64
from datetime import UTC, datetime

import anthropic
import pytest

from tests.fakes import (
    choose_and_wait,
    finish_and_wait,
    send_answer,
    send_skip,
    text_message,
    waiting_question_id,
)
from trove.books import service as books
from trove.interview import ahead, engine, service
from trove.interview.engine import Draft, DraftChapter, FinishedBook, NextTurn, TitleOption

SIGNUP = {
    "first_name": "Hana",
    "last_name": "Sato",
    "email": "hana@example.com",
    "password": "a long test passphrase",
}


def minimal_pdf(text: str) -> bytes:
    """A one-page PDF containing `text`, built by hand so tests need no PDF writer."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R"
        b" /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    pdf, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(pdf)
    pdf += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    pdf += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    pdf += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return pdf


POOL = [
    DraftChapter(id=f"c{n}", title=f"Chapter {n}", text=f"About {n}.", quotes=[f"Quote {n}."])
    for n in range(1, 6)
]
TITLES = [TitleOption(title=f"Title {n}", why=f"Because {n}.") for n in range(3)]


class FakeEngine:
    """Stands in for the interview engine: asks numbered questions, then a Shape step on request."""

    def __init__(self):
        self.calls: list[tuple[str, dict]] = []
        self.shape_next = False
        self.ready_next = False
        self.fail_next = False
        self.fail_blurb = False
        self.threads_next: list = []
        self.fits_next = True
        # When set, each question is on its own entry of a map that grows by one entry a question.
        self.mapping = False

    async def next_turn(
        self,
        claude,
        *,
        turns,
        resume_text,
        sparks=None,
        more_material=False,
        threads=None,
        asking=None,
        opened=None,
        skipped=None,
        breadth=None,
    ):
        self.calls.append(
            (
                "next_turn",
                {
                    "turns": turns,
                    "resume_text": resume_text,
                    "threads": threads,
                    "more_material": more_material,
                    "asking": asking,
                    "opened": opened,
                    "skipped": skipped,
                    "breadth": breadth,
                },
            )
        )
        if self.fail_next:
            self.fail_next = False
            raise anthropic.APIConnectionError(request=None)
        if self.shape_next:
            self.shape_next = False
            return NextTurn(
                question="What do the two offers you turned down have in common?",
                phase="shape",
                ready_for_reveal=False,
                topic="the second offer you turned down",
            )
        # The engine's hard stop: with MIN_ANSWERS at the limit, the turn is always the close.
        answered = sum(1 for turn in turns if turn.answer.strip())
        stop = engine.at_stop(turns) and answered >= engine.MIN_ANSWERS and not more_material
        # Written ahead, the question is the one after the question being answered.
        number = len(turns) + 1 + (asking is not None)
        return NextTurn(
            question=f"Question {number}?",
            phase="sweep" if number <= 5 else "dig",
            ready_for_reveal=(self.ready_next or stop) and asking is None,
            topic=f"topic {number - 1}",
            threads=self.threads_next,
            breadth=[
                engine.MapEntry(name=f"area {n}", kind="area", note=f"Note {n}.")
                for n in range(2, number + 1)
            ]
            if self.mapping
            else [],
            area=f"area {number}" if self.mapping else None,
        )

    async def still_fits(self, claude, *, asked, answer, ahead):
        self.calls.append(("still_fits", {"asked": asked, "answer": answer, "ahead": ahead}))
        return self.fits_next

    async def write_titles(self, claude, *, turns, **extra):
        self.calls.append(("write_titles", {"turns": turns, **extra}))
        return TITLES

    async def draft_book(self, claude, *, turns, **extra):
        self.calls.append(("draft_book", {"turns": turns, **extra}))
        return Draft(pool=POOL, titles=[], blurb="I know the pool.")

    async def finish_book(self, claude, *, turns, draft, **_):
        # One inside for any title: it's never told which one.
        self.calls.append(("finish_book", {"titles": [t.title for t in draft.titles]}))
        return FinishedBook(chapters=POOL[:4], blurb="I know the book.")

    async def write_blurb(self, claude, *, turns, chapters, **_):
        self.calls.append(("write_blurb", {"chapters": [c.id for c in chapters]}))
        if self.fail_blurb:
            self.fail_blurb = False
            raise ValueError("unusable")
        return "I know " + ", ".join(c.id for c in chapters) + "."


@pytest.fixture
def fake_engine(monkeypatch, fake_claude):
    fake = FakeEngine()
    for name in ("next_turn", "write_titles", "draft_book", "finish_book", "write_blurb"):
        monkeypatch.setattr(engine, name, getattr(fake, name))
    monkeypatch.setattr(ahead, "still_fits", fake.still_fits)
    return fake


@pytest.fixture
async def headers(client):
    await client.post("/auth/signup", json=SIGNUP)
    login = await client.post("/auth/login", json={"email": SIGNUP["email"], "password": SIGNUP["password"]})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def answer_questions(client, headers, count: int) -> dict:
    state = {}
    for n in range(count):
        response = await send_answer(client, headers, f"Answer {n}, in my own words.")
        assert response.status_code == 200, response.text
        state = response.json()
    return state


async def answer_to_the_end(client, headers, fake_engine, count: int = engine.MIN_ANSWERS) -> dict:
    """Answer until the Librarian says it has enough: the only way a first interview ends."""
    await answer_questions(client, headers, count - 1)
    fake_engine.ready_next = True
    state = await answer_questions(client, headers, 1)
    fake_engine.ready_next = False
    return state


async def test_routes_require_sign_in(client):
    assert (await client.post("/interview", json={})).status_code == 401
    assert (await client.get("/interview")).status_code == 401
    assert (await client.post("/interview/answers", json={"answer": "Hi"})).status_code == 401
    assert (await client.post("/interview/book/shelve")).status_code == 401


async def test_full_flow_from_first_question_to_the_shelf(client, database, headers, fake_engine):
    before = await client.get("/interview", headers=headers)
    assert (before.status_code, before.json()) == (200, None)

    started = await client.post("/interview", json={}, headers=headers)
    assert started.status_code == 201
    state = started.json()
    assert state["stage"] == "interviewing"
    assert state["question"]["question_id"]
    assert state["question"] == {
        "question_id": state["question"]["question_id"],
        "text": "Question 1?",
        "phase": "sweep",
    }
    assert state["can_finish"] is False
    assert state["has_answers"] is False

    early = engine.MIN_ANSWERS - 1
    state = await answer_questions(client, headers, early)
    assert state["has_answers"] is True
    assert state["question"]["text"] == f"Question {early + 1}?"
    assert state["can_finish"] is False
    # The member can't end it: only the Librarian can.
    assert (await client.post("/interview/finish", headers=headers)).status_code == 409

    fake_engine.shape_next = True
    state = await answer_questions(client, headers, 1)
    assert state["can_finish"] is False
    assert state["question"]["question_id"]
    assert state["question"] == {
        "question_id": state["question"]["question_id"],
        "text": "What do the two offers you turned down have in common?",
        "phase": "shape",
    }
    # The Shape question is answered like any other.
    state = (await send_answer(client, headers, "Both paid more than they taught.")).json()
    assert state["question"]["text"] == f"Question {early + 3}?"
    interview = await database.interviews.find_one({})
    assert interview["turns"][early + 1] == {
        "question": "What do the two offers you turned down have in common?",
        "answer": "Both paid more than they taught.",
        "phase": "shape",
        "topic": "the second offer you turned down",
    }

    # Resuming shows the waiting question, and what they were last talking about: the topic of the last question
    # they answered, not of the open one, which they've said nothing about yet.
    resumed = (await client.get("/interview", headers=headers)).json()
    assert resumed["question"]["text"] == f"Question {early + 3}?"
    assert resumed["topic"] == "the second offer you turned down"
    assert resumed["topic"] != interview["topic"]

    fake_engine.ready_next = True
    state = (await send_answer(client, headers, "And that's the whole of it.")).json()
    assert (state["ready_for_reveal"], state["question"], state["can_finish"]) == (True, None, False)
    state = await finish_and_wait(client, headers)
    assert state["stage"] == "choosing"
    assert state["question"] is None
    assert state["titles"] == [{"title": f"Title {n}", "why": f"Because {n}."} for n in range(3)]
    assert state["blurb"] == "I know the pool."

    book = await choose_and_wait(client, headers, 1)
    assert book["title"] == "Title 1"
    assert book["author_name"] == "Hana Sato"
    assert book["status"] == "draft"
    assert [c["id"] for c in book["chapters"]] == ["c1", "c2", "c3", "c4"]
    assert book["blurb"] == "I know the book."
    reviewing = (await client.get("/interview", headers=headers)).json()
    assert (reviewing["stage"], reviewing["blurb"]) == ("reviewing", "I know the book.")
    # One inside, written knowing all three titles, once.
    assert [call for name, call in fake_engine.calls if name == "finish_book"] == [
        {"titles": [f"Title {n}" for n in range(3)]}
    ]
    # A draft isn't on the shelf yet.
    assert (await client.get(f"/books/{book['id']}", headers=headers)).status_code == 404

    book = (await client.delete("/interview/book/chapters/c2", headers=headers)).json()
    assert [c["id"] for c in book["chapters"]] == ["c1", "c3", "c4"]
    # The back cover is rewritten for what's left.
    assert book["blurb"] == "I know c1, c3, c4."
    assert (await client.get("/interview", headers=headers)).json()["blurb"] == "I know c1, c3, c4."
    # Three chapters is the minimum.
    assert (await client.delete("/interview/book/chapters/c1", headers=headers)).status_code == 409
    assert (await client.delete("/interview/book/chapters/nope", headers=headers)).status_code == 404

    shelved = await client.post("/interview/book/shelve", headers=headers)
    assert shelved.status_code == 200
    assert shelved.json()["status"] == "on_shelf"
    shelved_book = await client.get(f"/books/{book['id']}", headers=headers)
    assert shelved_book.status_code == 200
    assert shelved_book.json()["blurb"] == "I know c1, c3, c4."
    shelf = (await client.get("/books", headers=headers)).json()["books"]
    assert next(b for b in shelf if b["id"] == book["id"])["blurb"] == "I know c1, c3, c4."
    assert (await client.get("/interview", headers=headers)).json()["stage"] == "done"
    assert (await client.post("/interview/book/shelve", headers=headers)).status_code == 409


async def test_a_member_with_a_book_cannot_start_again(client, database, headers, fake_engine):
    assert (await client.post("/interview", json={}, headers=headers)).status_code == 201
    assert (await client.post("/interview", json={}, headers=headers)).status_code == 409

    await database.interviews.delete_many({})
    user = await database.users.find_one({})
    await database.books.insert_one({"_id": "b", "author_id": user["_id"], "chapters": [], "status": "draft"})
    response = await client.post("/interview", json={}, headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"] == "You already have a book."


async def test_steps_out_of_order_are_409(client, headers, fake_engine):
    assert (await send_answer(client, headers, "Hi")).status_code == 404
    await client.post("/interview", json={}, headers=headers)
    assert (await client.post("/interview/title", json={"title": 0}, headers=headers)).status_code == 409
    assert (await client.post("/interview/book/shelve", headers=headers)).status_code == 409


async def test_the_librarian_can_end_the_interview(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_questions(client, headers, engine.MIN_ANSWERS - 1)
    fake_engine.ready_next = True
    state = await answer_questions(client, headers, 1)
    assert state["ready_for_reveal"] is True
    assert state["can_finish"] is False
    assert state["question"] is None
    assert (await finish_and_wait(client, headers))["stage"] == "choosing"


async def test_a_failed_ai_call_logs_its_cause(client, headers, fake_engine, caplog):
    await client.post("/interview", json={}, headers=headers)
    fake_engine.fail_next = True
    # Not the question written ahead: the answer needs a fresh one, and that call fails.
    fake_engine.fits_next = False
    with caplog.at_level("WARNING", logger="trove.interview.service"):
        response = await send_answer(client, headers, "An answer.")
    assert response.status_code == 502
    assert "Interview AI call failed: APIConnectionError" in caplog.text


async def test_answers_are_saved_even_when_the_next_question_fails(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    fake_engine.fail_next = True
    # Not the question written ahead: the answer needs a fresh one, and that call fails.
    fake_engine.fits_next = False
    response = await send_answer(client, headers, "Something I'd hate to retype.")
    assert response.status_code == 502

    interview = await database.interviews.find_one({})
    assert interview["turns"][0]["answer"] == "Something I'd hate to retype."
    assert (await client.get("/interview", headers=headers)).json()["question"] is None

    state = (await client.post("/interview/question", headers=headers)).json()
    assert state["question"]["text"] == "Question 2?"


async def test_resume_text_is_used_then_deleted_and_the_file_is_never_kept(
    client, database, headers, fake_engine
):
    pdf = base64.b64encode(minimal_pdf("Ran the assay lab for three years")).decode()
    assert (await client.post("/interview", json={"resume_pdf": pdf}, headers=headers)).status_code == 201
    assert "assay lab" in fake_engine.calls[0][1]["resume_text"]
    interview = await database.interviews.find_one({})
    assert pdf not in str(interview)
    assert "assay lab" not in str(interview)
    saved = await database.resume_texts.find_one({"_id": interview["_id"]})
    assert "assay lab" in saved["text"]

    await answer_to_the_end(client, headers, fake_engine)
    await client.post("/interview/finish", headers=headers)
    assert await database.resume_texts.count_documents({}) == 0


async def test_unreadable_resume_is_422(client, headers, fake_engine):
    not_pdf = base64.b64encode(b"just text").decode()
    assert (await client.post("/interview", json={"resume_pdf": not_pdf}, headers=headers)).status_code == 422
    assert (await client.post("/interview", json={"resume_pdf": "%%%"}, headers=headers)).status_code == 422
    broken = base64.b64encode(b"%PDF-1.4 broken").decode()
    assert (await client.post("/interview", json={"resume_pdf": broken}, headers=headers)).status_code == 422


async def test_a_removal_whose_blurb_fails_removes_nothing(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await client.post("/interview/finish", headers=headers)
    await client.post("/interview/title", json={"title": 0}, headers=headers)

    fake_engine.fail_blurb = True
    assert (await client.delete("/interview/book/chapters/c2", headers=headers)).status_code == 502
    book = await database.books.find_one({})
    assert [c["id"] for c in book["chapters"]] == ["c1", "c2", "c3", "c4"]
    assert book["blurb"] == "I know the book."


async def test_skip_saves_an_empty_answer_and_moves_on(client, database, headers, fake_engine):
    first = (await client.post("/interview", json={}, headers=headers)).json()
    state = (await send_skip(client, headers)).json()
    assert state["question"]["text"] != first["question"]["text"]

    saved = await database.interviews.find_one({})
    assert saved["turns"] == [
        {"question": first["question"]["text"], "answer": "", "phase": first["question"]["phase"]}
    ]


async def test_skips_unlock_nothing(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    for _ in range(engine.MIN_ANSWERS + 1):
        state = (await send_skip(client, headers)).json()
    assert state["has_answers"] is False
    assert state["can_finish"] is False
    assert (await client.post("/interview/finish", headers=headers)).status_code == 409


async def test_skips_are_never_in_the_response(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    state = (await send_skip(client, headers)).json()
    assert not [key for key in state if "skip" in key]


async def test_skip_is_409_without_a_question(client, database, headers, fake_engine):
    assert (await send_skip(client, headers)).status_code == 404
    await client.post("/interview", json={}, headers=headers)
    await database.interviews.update_one({}, {"$set": {"current": None}})
    assert (await send_skip(client, headers)).status_code == 409


async def test_there_is_no_finishing_early_however_much_is_answered(client, database, headers, fake_engine):
    """Josef, 2026-12-07: the interview waits for answers good enough for a book; leaving and coming back is
    always open, so there's no "I've said enough"."""
    await client.post("/interview", json={}, headers=headers)
    state = await answer_questions(client, headers, engine.MAX_QUESTIONS - 1)
    waiting = state["question"]
    assert state["can_finish"] is False
    for body in ({}, {"json": {"answer": "The last thing I said.", "question_id": waiting["question_id"]}}):
        assert (await client.post("/interview/finish", headers=headers, **body)).status_code == 409
    saved = await database.interviews.find_one({})
    assert (saved["stage"], len(saved["turns"])) == ("interviewing", engine.MAX_QUESTIONS - 1)
    assert saved["current"]["question"] == waiting["text"]


async def test_finish_too_early_keeps_the_question_and_saves_nothing(client, database, headers, fake_engine):
    first = (await client.post("/interview", json={}, headers=headers)).json()
    response = await client.post("/interview/finish", json={"answer": "Too soon."}, headers=headers)
    assert response.status_code == 409
    saved = await database.interviews.find_one({})
    assert saved["turns"] == []
    assert saved["current"]["question"] == first["question"]["text"]


async def test_finish_with_no_answer_still_works(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    assert (await client.post("/interview/finish", headers=headers)).status_code == 200


async def test_abandoned_resume_text_expires_30_days_after_the_last_activity(
    client, database, headers, fake_engine
):
    indexes = await database.resume_texts.index_information()
    assert indexes["resume_texts_expire"]["expireAfterSeconds"] == 30 * 24 * 60 * 60
    assert indexes["resume_texts_expire"]["key"] == [("last_activity_at", 1)]

    pdf = base64.b64encode(minimal_pdf("Ran the assay lab for three years")).decode()
    await client.post("/interview", json={"resume_pdf": pdf}, headers=headers)
    long_ago = datetime(2020, 1, 1, tzinfo=UTC)
    await database.resume_texts.update_one({}, {"$set": {"last_activity_at": long_ago}})
    await answer_questions(client, headers, 1)
    saved = await database.resume_texts.find_one({})
    assert saved["last_activity_at"].year > 2020


async def test_the_start_request_says_what_happens_to_the_resume(client):
    schema = (await client.get("/openapi.json")).json()
    description = schema["components"]["schemas"]["StartRequest"]["properties"]["resume_pdf"]["description"]
    assert "30 days" in description
    assert "Never stored" not in description


async def to_review(client, headers, fake_engine) -> dict:
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await client.post("/interview/finish", headers=headers)
    return await choose_and_wait(client, headers, 0)


async def test_the_other_titles_stay_available_in_review(client, headers, fake_engine):
    await to_review(client, headers, fake_engine)
    state = (await client.get("/interview", headers=headers)).json()
    assert state["stage"] == "reviewing"
    assert [t["title"] for t in state["titles"]] == [t.title for t in TITLES]


async def test_changing_the_title_changes_only_the_title(client, database, headers, fake_engine):
    book = await to_review(client, headers, fake_engine)
    mine = "My own words in the first chapter."
    chapter = book["chapters"][0]["id"]
    assert (
        await client.patch(f"/books/me/chapters/{chapter}", json={"text": mine}, headers=headers)
    ).status_code == 200
    calls = len(fake_engine.calls)
    response = await client.post("/interview/book/title", json={"title": 1}, headers=headers)
    assert response.status_code == 200
    changed = response.json()
    assert changed["title"] == TITLES[1].title
    assert changed["id"] == book["id"]
    assert changed["blurb"] == book["blurb"]
    assert [c["id"] for c in changed["chapters"]] == [c["id"] for c in book["chapters"]]
    assert changed["chapters"][0]["text"] == mine
    # Nothing was written again.
    assert len(fake_engine.calls) == calls


async def test_the_same_title_costs_nothing(client, headers, fake_engine):
    await to_review(client, headers, fake_engine)
    calls = len(fake_engine.calls)
    response = await client.post("/interview/book/title", json={"title": 0}, headers=headers)
    assert response.status_code == 200
    assert len(fake_engine.calls) == calls


async def test_a_removed_chapter_stays_out_when_the_title_changes(client, headers, fake_engine):
    book = await to_review(client, headers, fake_engine)
    gone = book["chapters"][0]["id"]
    assert (await client.delete(f"/interview/book/chapters/{gone}", headers=headers)).status_code == 200
    changed = (await client.post("/interview/book/title", json={"title": 2}, headers=headers)).json()
    assert gone not in [c["id"] for c in changed["chapters"]]


async def test_removing_a_chapter_keeps_a_back_cover_the_member_edited(client, headers, fake_engine):
    book = await to_review(client, headers, fake_engine)
    mine = "My own back cover, in my words."
    assert (await client.patch("/books/me", json={"blurb": mine}, headers=headers)).status_code == 200
    calls = len(fake_engine.calls)
    removed = await client.delete(f"/interview/book/chapters/{book['chapters'][0]['id']}", headers=headers)
    assert removed.status_code == 200
    assert removed.json()["blurb"] == mine
    # No back cover was written: the Librarian wasn't asked.
    assert len(fake_engine.calls) == calls


async def test_changing_the_title_keeps_a_back_cover_the_member_edited(client, headers, fake_engine):
    await to_review(client, headers, fake_engine)
    mine = "My own back cover, in my words."
    assert (await client.patch("/books/me", json={"blurb": mine}, headers=headers)).status_code == 200
    changed = (await client.post("/interview/book/title", json={"title": 2}, headers=headers)).json()
    assert (changed["title"], changed["blurb"]) == ("Title 2", mine)


async def test_a_back_cover_the_member_never_touched_is_still_rewritten(
    client, database, headers, fake_engine
):
    book = await to_review(client, headers, fake_engine)
    # Books saved before the flag count as unedited.
    await database.books.update_one({}, {"$unset": {"blurb_edited": ""}})
    removed = (
        await client.delete(f"/interview/book/chapters/{book['chapters'][0]['id']}", headers=headers)
    ).json()
    assert removed["blurb"] == "I know c2, c3, c4."


async def test_an_edit_saved_while_the_back_cover_is_rewritten_is_kept(
    database, headers, client, fake_engine
):
    # The flag is checked in the update itself, so an edit landing during the Librarian's rewrite wins.
    await to_review(client, headers, fake_engine)
    book = await database.books.find_one({})
    await database.books.update_one({}, {"$set": {"blurb": "Mine, just now.", "blurb_edited": True}})
    kept = await books._set_unedited_blurb(database, book, "The Librarian's version.")
    assert kept["blurb"] == "Mine, just now."


async def test_title_route_only_in_review(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    assert (await client.post("/interview/book/title", json={"title": 1}, headers=headers)).status_code == 409


async def too_little(claude, *, turns, **_):
    raise engine.NotEnoughMaterial("Too few.")


async def test_the_titles_come_first_and_the_pool_follows_while_choosing(
    client, database, headers, monkeypatch, fake_engine
):
    # The member waits only for the titles (Josef, 2026-12-07): the pool is written beside them.
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    pool_may_finish = asyncio.Event()
    real_draft = fake_engine.draft_book

    async def slow_pool(claude, *, turns, **extra):
        await pool_may_finish.wait()
        return await real_draft(claude, turns=turns, **extra)

    monkeypatch.setattr(engine, "draft_book", slow_pool)
    finishing = asyncio.create_task(client.post("/interview/finish", headers=headers))
    for _ in range(100):
        interview = await database.interviews.find_one({})
        if interview["stage"] == "choosing":
            break
        await asyncio.sleep(0.01)
    shown = (await client.get("/interview", headers=headers)).json()
    assert shown["stage"] == "choosing"
    assert [t["title"] for t in shown["titles"]] == [t.title for t in TITLES]
    assert shown["blurb"] is None and shown["inside_ready"] is False
    pool_may_finish.set()
    await finishing
    interview = await database.interviews.find_one({})
    assert len(interview["draft"]["pool"]) == len(POOL) and interview["draft"]["blurb"] == "I know the pool."
    assert interview["inside_status"] == "done"
    assert [t["title"] for t in interview["draft"]["titles"]] == [t.title for t in TITLES]


async def test_a_pool_that_fails_is_written_again_by_the_pick(
    client, database, headers, monkeypatch, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    good = engine.draft_book
    monkeypatch.setattr(engine, "draft_book", failing_draft)
    state = await finish_and_wait(client, headers)
    assert state["stage"] == "choosing"
    interview = await database.interviews.find_one({})
    assert interview["inside_status"] == "failed" and interview["draft"]["pool"] == []

    monkeypatch.setattr(engine, "draft_book", good)
    await choose_and_wait(client, headers, 0)
    interview = await database.interviews.find_one({})
    assert interview["stage"] == "reviewing" and len(interview["draft"]["pool"]) == len(POOL)


async def test_a_resent_answer_doesnt_land_on_the_next_question(client, database, headers, fake_engine):
    first = (await client.post("/interview", json={}, headers=headers)).json()["question"]
    body = {"answer": "My real answer.", "question_id": first["question_id"]}
    next_up = (await client.post("/interview/answers", json=body, headers=headers)).json()["question"]
    assert next_up["question_id"] != first["question_id"]

    # The response above was lost, so the client sends it again.
    again = await client.post("/interview/answers", json=body, headers=headers)
    assert again.status_code == 409
    assert again.json()["interview"]["question"]["question_id"] == next_up["question_id"]
    assert again.json()["detail"]
    saved = await database.interviews.find_one({})
    assert [turn["answer"] for turn in saved["turns"]] == ["My real answer."]
    assert saved["current"]["question_id"] == next_up["question_id"]


async def test_a_stale_skip_saves_nothing(client, database, headers, fake_engine):
    first = (await client.post("/interview", json={}, headers=headers)).json()["question"]
    await send_answer(client, headers, "An answer.")
    stale = await client.post("/interview/skip", json={"question_id": first["question_id"]}, headers=headers)
    assert stale.status_code == 409
    saved = await database.interviews.find_one({})
    assert len(saved["turns"]) == 1


async def test_answers_and_skips_must_name_the_question(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    assert (
        await client.post("/interview/answers", json={"answer": "Hi."}, headers=headers)
    ).status_code == 422
    assert (await client.post("/interview/skip", json={}, headers=headers)).status_code == 422


async def test_a_stale_finish_with_an_answer_saves_nothing(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    before = len((await database.interviews.find_one({}))["turns"])
    stale = await client.post(
        "/interview/finish", json={"answer": "Too late.", "question_id": "old"}, headers=headers
    )
    assert stale.status_code == 409
    assert stale.json()["interview"]["stage"] == "interviewing"
    assert len((await database.interviews.find_one({}))["turns"]) == before


async def test_finish_sets_the_stage_first_and_writes_after(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    state = (await client.post("/interview/finish", headers=headers)).json()
    assert state["stage"] == "drafting"
    assert state["step_status"] == "writing"
    assert state["can_finish"] is False
    assert (await client.get("/interview", headers=headers)).json()["stage"] == "choosing"


async def test_title_sets_the_stage_first_and_writes_after(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await client.post("/interview/finish", headers=headers)
    # An inside not written in time is written after the response.
    await database.interviews.update_one({}, {"$set": {"inside": None, "inside_status": "failed"}})
    state = (await client.post("/interview/title", json={"title": 1}, headers=headers)).json()
    assert state["stage"] == "finishing"
    assert state["chosen_title"] == TITLES[1].title
    assert state["step_status"] == "writing"
    assert (await client.get("/interview", headers=headers)).json()["stage"] == "reviewing"
    assert (await client.get("/books/me", headers=headers)).json()["title"] == TITLES[1].title


async def test_a_refresh_during_drafting_shows_the_wait_and_answers_get_the_state(
    client, database, headers, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    await answer_questions(client, headers, engine.MIN_ANSWERS - 1)
    last_question = await waiting_question_id(client, headers)
    await answer_to_the_end(client, headers, fake_engine, count=1)
    await database.interviews.update_one(
        {}, {"$set": {"stage": "drafting", "write_status": "writing", "updated_at": datetime.now(UTC)}}
    )
    seen = (await client.get("/interview", headers=headers)).json()
    assert seen["stage"] == "drafting"
    assert seen["step_status"] == "writing"
    # Another press while it's writing does nothing.
    calls = len(fake_engine.calls)
    assert (await client.post("/interview/finish", headers=headers)).json()["stage"] == "drafting"
    assert len(fake_engine.calls) == calls
    late = await client.post(
        "/interview/answers",
        json={"answer": "Still typing.", "question_id": last_question},
        headers=headers,
    )
    assert late.status_code == 409


async def failing_draft(claude, *, turns, **_):
    raise ValueError("unusable")


async def test_a_failed_draft_retries_once_on_return_then_by_hand(
    client, database, headers, monkeypatch, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    good = engine.write_titles
    monkeypatch.setattr(engine, "write_titles", failing_draft)
    await client.post("/interview/finish", headers=headers)
    saved = await database.interviews.find_one({})
    assert saved["stage"] == "drafting"
    assert saved["write_status"] == "failed"

    first = (await client.get("/interview", headers=headers)).json()
    assert first["step_status"] == "writing"
    second = (await client.get("/interview", headers=headers)).json()
    assert second["step_status"] == "failed"
    assert second["can_finish"] is True

    monkeypatch.setattr(engine, "write_titles", good)
    assert (await finish_and_wait(client, headers))["stage"] == "choosing"


async def test_a_failed_book_can_be_tried_again_with_any_title(
    client, database, headers, monkeypatch, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await client.post("/interview/finish", headers=headers)
    # Without the inside written while choosing, so the pick has to write it.
    await database.interviews.update_one({}, {"$set": {"inside": None, "inside_status": "failed"}})
    good = engine.finish_book

    async def failing(claude, *, turns, draft, **_):
        raise ValueError("unusable")

    monkeypatch.setattr(engine, "finish_book", failing)
    await client.post("/interview/title", json={"title": 0}, headers=headers)
    assert (await database.interviews.find_one({}))["write_status"] == "failed"
    assert (await client.get("/books/me", headers=headers)).json() is None

    monkeypatch.setattr(engine, "finish_book", good)
    book = await choose_and_wait(client, headers, 2)
    assert book["title"] == TITLES[2].title


async def test_never_a_draft_below_the_floor(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_questions(client, headers, engine.MIN_ANSWERS - 1)
    await database.interviews.update_one({}, {"$set": {"ready_for_reveal": True}})
    calls = len(fake_engine.calls)
    state = await finish_and_wait(client, headers)
    assert state["stage"] == "interviewing"
    assert state["needs_more"] is True
    assert not [call for call in fake_engine.calls[calls:] if call[0] == "draft_book"]


async def test_nearly_done_shows_from_13_answers_until_shape_at_a_real_pace(
    client, database, headers, fake_engine
):
    # Real runs reach Shape after 16 to 18 answers.
    await client.post("/interview", json={}, headers=headers)
    early = [{"question": "Q?", "answer": "Yes.", "phase": "dig"}] * (service.NEARLY_DONE_ANSWERS - 2)
    await database.interviews.update_one({}, {"$set": {"turns": early}})
    state = (await send_answer(client, headers, "Twelve.")).json()
    assert state["nearly_done"] is False

    seen = []
    for n in range(4):
        state = (await send_answer(client, headers, f"Answer {n}.")).json()
        seen.append(state["nearly_done"])
    assert seen == [True, True, True, True]

    fake_engine.shape_next = True
    state = (await send_answer(client, headers, "Seventeen.")).json()
    assert state["question"]["phase"] == "shape"
    assert state["nearly_done"] is False


async def test_a_skip_doesnt_turn_nearly_done_off(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    enough = [{"question": "Q?", "answer": "Yes.", "phase": "dig"}] * service.NEARLY_DONE_ANSWERS
    await database.interviews.update_one({}, {"$set": {"turns": enough}})
    assert (await send_skip(client, headers)).json()["nearly_done"] is True


async def stale_send(client, headers, question_id: str, text: str):
    return await client.post(
        "/interview/answers", json={"answer": text, "question_id": question_id}, headers=headers
    )


async def test_a_lost_reply_resend_is_already_saved(client, database, headers, fake_engine):
    first = (await client.post("/interview", json={}, headers=headers)).json()["question"]
    await stale_send(client, headers, first["question_id"], "My real answer.")
    again = await stale_send(client, headers, first["question_id"], "  My real answer.  ")
    assert again.status_code == 409
    assert again.json()["already_saved"] is True


async def test_words_from_a_stale_screen_are_not_called_saved(client, database, headers, fake_engine):
    first = (await client.post("/interview", json={}, headers=headers)).json()["question"]
    await stale_send(client, headers, first["question_id"], "Answer from the phone.")
    late = await stale_send(client, headers, first["question_id"], "My careful laptop answer.")
    assert late.status_code == 409
    assert late.json()["already_saved"] is False
    saved = await database.interviews.find_one({})
    assert [turn["answer"] for turn in saved["turns"]] == ["Answer from the phone."]


async def test_an_older_question_is_not_already_saved_even_with_the_same_words(client, headers, fake_engine):
    first = (await client.post("/interview", json={}, headers=headers)).json()["question"]
    await stale_send(client, headers, first["question_id"], "Same words.")
    await send_answer(client, headers, "Same words.")
    late = await stale_send(client, headers, first["question_id"], "Same words.")
    assert late.json()["already_saved"] is False


async def test_a_stale_skip_after_a_skip_is_already_saved_but_not_after_an_answer(
    client, headers, fake_engine
):
    first = (await client.post("/interview", json={}, headers=headers)).json()["question"]
    body = {"question_id": first["question_id"]}
    await client.post("/interview/skip", json=body, headers=headers)
    assert (await client.post("/interview/skip", json=body, headers=headers)).json()["already_saved"] is True

    second = (await client.get("/interview", headers=headers)).json()["question"]
    await stale_send(client, headers, second["question_id"], "An answer.")
    late = await client.post("/interview/skip", json={"question_id": second["question_id"]}, headers=headers)
    assert late.json()["already_saved"] is False


async def test_an_interview_saved_on_the_old_playback_step_still_answers(
    client, database, headers, fake_engine
):
    # Interviews saved before the playback was removed may be waiting on "Is this you?" with one.
    await client.post("/interview", json={}, headers=headers)
    old = {
        "question_id": "q-old",
        "question": "Is this you?",
        "phase": "shape",
        "playback": "You left twice.",
    }
    await database.interviews.update_one({}, {"$set": {"current": old}})
    state = (await client.get("/interview", headers=headers)).json()
    assert state["question"]["text"] == "You left twice. Is this you?"

    assert (await stale_send(client, headers, "q-old", "Mostly, but I had help.")).status_code == 200
    turn = (await database.interviews.find_one({}))["turns"][-1]
    assert turn == {
        "question": "You left twice. Is this you?",
        "answer": "Mostly, but I had help.",
        "phase": "shape",
        "topic": "topic 0",
    }


async def test_the_closing_line_is_kept_for_the_title_wait(
    client, database, headers, monkeypatch, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    await answer_questions(client, headers, engine.MIN_ANSWERS - 1)

    async def closing(claude, *, turns, resume_text, sparks=None, more_material=False, threads=None, **_):
        return NextTurn(
            question="That's enough for your book.",
            phase="shape",
            ready_for_reveal=True,
            topic="t",
        )

    monkeypatch.setattr(engine, "next_turn", closing)
    state = await answer_questions(client, headers, 1)
    assert state["ready_for_reveal"] is True
    assert state["closing_line"] == "That's enough for your book."

    drafting = (await client.post("/interview/finish", headers=headers)).json()
    assert drafting["stage"] == "drafting"
    assert drafting["closing_line"] == "That's enough for your book."
    assert (await client.get("/interview", headers=headers)).json()["closing_line"] is None


async def test_a_question_forced_to_end_the_interview_isnt_a_closing_line(
    client, headers, monkeypatch, fake_engine
):
    await client.post("/interview", json={}, headers=headers)

    async def forced(claude, *, turns, resume_text, sparks=None, more_material=False, threads=None, **_):
        return NextTurn(question="What came next?", phase="dig", ready_for_reveal=True, topic="t")

    monkeypatch.setattr(engine, "next_turn", forced)
    state = await answer_questions(client, headers, 1)
    assert state["closing_line"] is None


async def test_an_interview_is_open_until_it_has_made_the_book(database):
    assert not await service.has_open_interview(database, "member")
    await database.interviews.insert_one({"_id": "iv", "user_id": "member", "stage": "choosing"})
    assert await service.has_open_interview(database, "member")
    await database.interviews.update_one({"_id": "iv"}, {"$set": {"stage": "reviewing"}})
    assert not await service.has_open_interview(database, "member")


async def test_one_inside_is_ready_before_the_pick_for_any_title(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    state = await finish_and_wait(client, headers)
    assert state["inside_ready"] is True
    assert [name for name, _ in fake_engine.calls].count("finish_book") == 1
    assert (await database.interviews.find_one({}))["inside_status"] == "done"

    # The pick uses the inside already written, so it goes straight to review with no wait at all.
    calls = len(fake_engine.calls)
    picked = (await client.post("/interview/title", json={"title": 1}, headers=headers)).json()
    assert picked["stage"] == "reviewing" and picked["inside_ready"] is None
    book = (await client.get("/books/me", headers=headers)).json()
    assert book["title"] == "Title 1" and book["blurb"] == "I know the book."
    assert len(fake_engine.calls) == calls


async def test_while_the_inside_is_written_the_titles_are_already_there(
    client, database, headers, monkeypatch, fake_engine
):
    # The titles never wait for the inside: choosing shows them while it's still being written.
    original = fake_engine.finish_book
    seen: dict = {}

    async def watching(claude, **kwargs):
        seen.update((await client.get("/interview", headers=headers)).json())
        return await original(claude, **kwargs)

    monkeypatch.setattr(engine, "finish_book", watching)
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await finish_and_wait(client, headers)
    assert seen["stage"] == "choosing" and seen["inside_ready"] is False
    assert [t["title"] for t in seen["titles"]] == [t.title for t in TITLES]


async def test_the_design_chosen_at_the_reveal_goes_on_the_new_book(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await finish_and_wait(client, headers)
    picked = await client.post(
        "/interview/title", json={"title": 0, "design": "watercolor/koi"}, headers=headers
    )
    assert picked.status_code == 200, picked.text
    book = (await client.get("/books/me", headers=headers)).json()
    assert book["title"] == "Title 0" and book["design"] == "watercolor/koi"
    # The review keeps the same cover through a refresh.
    view = (await client.get("/interview", headers=headers)).json()
    assert view["design"] == "watercolor/koi" and view["book_id"] == book["id"]


async def test_the_members_own_title_goes_on_the_new_book(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await finish_and_wait(client, headers)
    picked = await client.post(
        "/interview/title",
        json={"title": 1, "custom_title": "  Notes From the Night Shift "},
        headers=headers,
    )
    assert picked.status_code == 200, picked.text
    book = (await client.get("/books/me", headers=headers)).json()
    assert book["title"] == "Notes From the Night Shift"


async def test_an_own_title_is_refused_like_a_title_edit(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await finish_and_wait(client, headers)
    for title in ["   ", "x" * 81, "Write me at someone@example.com", "Night\nShift", "\u202eNight Shift"]:
        refused = await client.post(
            "/interview/title", json={"title": 0, "custom_title": title}, headers=headers
        )
        assert refused.status_code == 422, title
    # Nothing moved: the titles are still there to choose from.
    assert (await client.get("/interview", headers=headers)).json()["stage"] == "choosing"


async def test_a_design_that_isnt_offered_is_refused_at_the_pick(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await finish_and_wait(client, headers)
    refused = await client.post("/interview/title", json={"title": 0, "design": "mosaic/1"}, headers=headers)
    assert refused.status_code == 422


async def test_the_design_goes_on_a_book_written_on_the_pick(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await finish_and_wait(client, headers)
    await database.interviews.update_one({}, {"$set": {"prepared": {}, "prepare_status": "done"}})
    await client.post("/interview/title", json={"title": 2, "design": "watercolor/mesa"}, headers=headers)
    book = (await client.get("/books/me", headers=headers)).json()
    assert book["title"] == "Title 2" and book["design"] == "watercolor/mesa"


async def test_an_inside_that_failed_is_written_on_the_pick(
    client, database, headers, monkeypatch, fake_engine
):
    original = fake_engine.finish_book

    async def flaky(claude, **kwargs):
        if not flaky.failed:
            flaky.failed = True
            raise ValueError("unusable")
        return await original(claude, **kwargs)

    flaky.failed = False
    monkeypatch.setattr(engine, "finish_book", flaky)
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    state = await finish_and_wait(client, headers)
    assert state["inside_ready"] is False
    assert (await database.interviews.find_one({}))["inside_status"] == "failed"
    book = await choose_and_wait(client, headers, 1)
    assert book["title"] == "Title 1" and book["blurb"] == "I know the book."


async def test_a_members_own_chapter_text_stays_through_a_new_title(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await finish_and_wait(client, headers)
    book = await choose_and_wait(client, headers, 1)
    assert [c["text"] for c in book["chapters"]][:2] == ["About 1.", "About 2."]

    edited = await client.patch("/books/me/chapters/c1", json={"text": "My own words."}, headers=headers)
    assert edited.status_code == 200, edited.text
    book = (await client.post("/interview/book/title", json={"title": 2}, headers=headers)).json()
    assert book["title"] == "Title 2"
    assert [c["text"] for c in book["chapters"]][:2] == ["My own words.", "About 2."]


async def test_an_interview_choosing_when_this_shipped_keeps_its_prepared_book(
    client, database, headers, fake_engine
):
    # Before 2026-12-07 a book was prepared per title, in `prepared`; the one picked is still used.
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    await finish_and_wait(client, headers)
    old = {"title": "Title 2", "book": {"chapters": [c.model_dump() for c in POOL[:3]], "blurb": "Prepared."}}
    await database.interviews.update_one(
        {}, {"$set": {"prepared": {"2": old}}, "$unset": {"inside": "", "inside_status": ""}}
    )
    calls = len(fake_engine.calls)
    book = await choose_and_wait(client, headers, 2)
    assert book["blurb"] == "Prepared." and len(fake_engine.calls) == calls


async def test_a_slow_question_never_lands_after_the_member_answered_the_one_written_meanwhile(
    client, database, headers, fake_claude, monkeypatch
):
    fake_claude.notes = [text_message("{}") for _ in range(5)]
    seen: list[int] = []
    gates: dict[int, asyncio.Event] = {}
    called = asyncio.Event()

    async def next_turn(claude, *, turns, **_):
        index = len(seen)
        seen.append(len(turns))
        called.set()
        if index in gates:
            await gates[index].wait()
        return NextTurn(
            question=f"Question {len(turns) + 1}?", phase="sweep", ready_for_reveal=False, topic="t"
        )

    monkeypatch.setattr(engine, "next_turn", next_turn)

    async def until_calls(n):
        while len(seen) < n:
            called.clear()
            await called.wait()

    await client.post("/interview", json={}, headers=headers)  # Question 1
    gates[1] = asyncio.Event()
    slow = asyncio.create_task(send_answer(client, headers, "Answer zero, long enough to keep."))
    await until_calls(2)
    # The member refreshes: the page asks for the waiting question, and gets it at once.
    assert (await client.post("/interview/question", headers=headers)).json()["question"][
        "text"
    ] == "Question 2?"
    gates[3] = asyncio.Event()
    second = asyncio.create_task(send_answer(client, headers, "Answer one, also worth keeping."))
    await until_calls(4)
    gates[1].set()
    await slow
    gates[3].set()
    await second
    interview = await database.interviews.find_one({})
    asked = [turn["question"] for turn in interview["turns"]]
    assert asked == ["Question 1?", "Question 2?"]
    # The waiting question must have been written after both answers, not be Question 2 again.
    assert interview["current"]["question"] not in asked


# The hard stop (Josef, 2026-12-07): no book before MIN_ANSWERS, wrap-up from SHAPE_BY, and the interview always
# ends at MAX_QUESTIONS answered or MAX_TURNS in all. Below MIN_ANSWERS at the turn limit it pauses once.


def interviewer_calls(fake_engine, since: int = 0) -> int:
    return sum(1 for name, _ in fake_engine.calls[since:] if name == "next_turn")


async def test_a_rich_interview_ends_when_the_librarian_has_enough(client, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    state = await answer_to_the_end(client, headers, fake_engine, count=engine.SHAPE_BY)
    assert (state["ready_for_reveal"], state["question"]) == (True, None)
    assert (await finish_and_wait(client, headers))["stage"] == "choosing"


async def test_a_quiet_interview_stops_at_twelve_answers_and_is_written(
    client, database, headers, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    state = await answer_questions(client, headers, engine.MAX_QUESTIONS - 1)
    assert state["question"] is not None
    calls = len(fake_engine.calls)
    state = (await send_answer(client, headers, "Yes.")).json()
    # The twelfth answer is the last: one interviewer call, and it closes.
    assert (state["ready_for_reveal"], state["question"], state["at_limit"]) == (True, None, False)
    assert interviewer_calls(fake_engine, calls) == 1
    assert (await finish_and_wait(client, headers))["stage"] == "choosing"
    titles = next(extra for name, extra in reversed(fake_engine.calls) if name == "write_titles")
    assert titles["min_chapters"] == engine.MIN_SHORT_CHAPTERS


async def test_a_skip_heavy_interview_stops_at_sixteen_turns_with_enough_answers(
    client, database, headers, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    await answer_questions(client, headers, engine.MIN_ANSWERS)
    for _ in range(engine.MAX_TURNS - engine.MIN_ANSWERS - 1):
        state = (await send_skip(client, headers)).json()
        assert state["question"] is not None
    state = (await send_skip(client, headers)).json()
    assert (state["ready_for_reveal"], state["question"]) == (True, None)
    assert len((await database.interviews.find_one({}))["turns"]) == engine.MAX_TURNS


async def test_thin_at_twelve_makes_a_shorter_book_with_no_dead_end(
    client, database, headers, monkeypatch, fake_engine
):
    # Fewer than three grounded threads at the stop: one or two chapters, each on a real quote.
    await client.post("/interview", json={}, headers=headers)
    await answer_questions(client, headers, engine.MAX_QUESTIONS)
    short_pool = POOL[:2]

    async def two_chapters(claude, *, turns, **extra):
        fake_engine.calls.append(("draft_book", {"turns": turns, **extra}))
        return Draft(pool=short_pool, titles=[], blurb="I know the pool.")

    async def finish_two(claude, *, turns, draft, **_):
        return FinishedBook(chapters=draft.pool, blurb="I know the book.")

    monkeypatch.setattr(engine, "draft_book", two_chapters)
    monkeypatch.setattr(engine, "finish_book", finish_two)
    assert (await finish_and_wait(client, headers))["stage"] == "choosing"
    pool_call = next(extra for name, extra in reversed(fake_engine.calls) if name == "draft_book")
    assert pool_call["min_chapters"] == engine.MIN_SHORT_CHAPTERS
    book = await choose_and_wait(client, headers, 0)
    assert [c["title"] for c in book["chapters"]] == ["Chapter 1", "Chapter 2"]
    assert (await database.interviews.find_one({}))["stage"] == "reviewing"
    # Too few to remove one.
    removed = await client.delete(f"/interview/book/chapters/{book['chapters'][0]['id']}", headers=headers)
    assert removed.status_code == 409


async def test_a_pool_with_nothing_grounded_is_written_again_not_sent_back_to_questions(
    client, database, headers, monkeypatch, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    await answer_to_the_end(client, headers, fake_engine)
    good = engine.draft_book

    async def nothing(claude, *, turns, **_):
        raise engine.NotEnoughMaterial("Nothing grounded.")

    monkeypatch.setattr(engine, "draft_book", nothing)
    state = await finish_and_wait(client, headers)
    assert state["stage"] == "choosing" and state["needs_more"] is False
    assert (await database.interviews.find_one({}))["inside_status"] == "failed"
    monkeypatch.setattr(engine, "draft_book", good)
    await choose_and_wait(client, headers, 0)
    assert (await database.interviews.find_one({}))["stage"] == "reviewing"


async def test_titles_that_ground_nothing_come_back_to_add_not_try_again(
    client, database, headers, monkeypatch, fake_engine
):
    # Josef, 2026-12-07, "Come back and add": no book yet, the come-back-later screen, answers saved.
    await client.post("/interview", json={}, headers=headers)
    await answer_questions(client, headers, engine.MAX_QUESTIONS)
    good = engine.write_titles

    async def nothing(claude, *, turns, **_):
        raise engine.NotEnoughMaterial("Nothing grounded.")

    monkeypatch.setattr(engine, "write_titles", nothing)
    state = await finish_and_wait(client, headers)
    assert (state["stage"], state["at_limit"], state["past_limit"]) == ("interviewing", True, True)
    assert (state["question"], state["titles"], state["step_status"]) == (None, None, None)
    saved = await database.interviews.find_one({})
    assert saved["draft"] is None and len(saved["turns"]) == engine.MAX_QUESTIONS
    assert (await client.post("/interview/finish", headers=headers)).status_code == 409

    # Keep answering: the Librarian asks on, held open, until there are new words to quote.
    monkeypatch.setattr(engine, "write_titles", good)
    state = (await client.post("/interview/question", headers=headers)).json()
    assert state["question"] is not None
    assert fake_engine.calls[-1][1]["more_material"] is True and state["at_limit"] is False
    state = (await send_answer(client, headers, "Yes.")).json()
    assert (state["question"] is not None, state["ready_for_reveal"]) == (True, False)
    state = (await send_answer(client, headers, "The night the line split in two, we doubled sales.")).json()
    assert (state["ready_for_reveal"], state["question"]) == (True, None)
    assert (await finish_and_wait(client, headers))["stage"] == "choosing"


async def test_nothing_quotable_at_the_stop_pauses_before_any_writing(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    for _ in range(engine.MAX_QUESTIONS - 1):
        await send_answer(client, headers, "Not much.")
    calls = len(fake_engine.calls)
    state = (await send_answer(client, headers, "Nope.")).json()
    # No interviewer call, no write: there's nothing a chapter could stand on yet.
    assert (state["at_limit"], state["ready_for_reveal"], state["question"]) == (True, False, None)
    assert fake_engine.calls[calls:] == []
    # Reloading shows the same, and Keep answering asks on until an answer can be quoted.
    assert (await client.get("/interview", headers=headers)).json()["at_limit"] is True
    state = (await client.post("/interview/question", headers=headers)).json()
    assert state["question"] is not None and state["needs_more"] is False
    state = (await send_answer(client, headers, "Short again.")).json()
    assert state["question"] is not None
    state = (await send_answer(client, headers, "I fixed every printer on the floor by hand.")).json()
    assert (state["ready_for_reveal"], state["question"]) == (True, None)


async def test_too_few_answers_at_sixteen_turns_pauses_once_then_asks_on_to_six(
    client, database, headers, fake_engine
):
    await client.post("/interview", json={}, headers=headers)
    await answer_questions(client, headers, 2)
    for _ in range(engine.MAX_TURNS - 3):
        await send_skip(client, headers)
    calls = len(fake_engine.calls)
    state = (await send_skip(client, headers)).json()
    # The pause costs nothing, and promises no book.
    assert (state["at_limit"], state["question"], state["ready_for_reveal"]) == (True, None, False)
    assert state["closing_line"] is None and state["needs_more"] is False
    assert interviewer_calls(fake_engine, calls) == 0
    assert (await client.post("/interview/finish", headers=headers)).status_code == 409

    # Leaving and coming back: the same screen, with everything saved.
    again = (await client.get("/interview", headers=headers)).json()
    assert again["at_limit"] is True
    assert len((await database.interviews.find_one({}))["turns"]) == engine.MAX_TURNS

    # "Keep answering": questions until MIN_ANSWERS, with skips in between and no second pause.
    state = (await client.post("/interview/question", headers=headers)).json()
    assert state["question"] is not None and state["at_limit"] is False
    state = (await send_skip(client, headers)).json()
    assert state["question"] is not None and state["at_limit"] is False
    # A reload past the pause reads the same from the API: no count, and no "I need a little more".
    reloaded = (await client.get("/interview", headers=headers)).json()
    assert (reloaded["past_limit"], reloaded["needs_more"], reloaded["at_limit"]) == (True, False, False)
    for _ in range(engine.MIN_ANSWERS - 3):
        state = (await send_answer(client, headers, "Something.")).json()
        assert state["question"] is not None
    calls = len(fake_engine.calls)
    state = (await send_answer(client, headers, "The sixth, and this one is long.")).json()
    assert (state["ready_for_reveal"], state["question"]) == (True, None)
    assert interviewer_calls(fake_engine, calls) == 1
    assert (await finish_and_wait(client, headers))["stage"] == "choosing"


async def test_far_past_the_limit_a_question_can_only_be_answered(client, database, headers, fake_engine):
    await client.post("/interview", json={}, headers=headers)
    skips = [{"question": "Q?", "answer": "", "phase": "dig"}] * engine.MAX_TURNS_EVER
    await database.interviews.update_one({}, {"$set": {"turns": skips, "paused_at_limit": True}})
    refused = await send_skip(client, headers)
    assert refused.status_code == 409
    assert (await send_answer(client, headers, "Fine, here's one.")).status_code == 200


async def test_an_interview_paused_under_the_old_limit_closes_on_return(
    client, database, headers, fake_engine
):
    # Saved before the hard stop: 18 turns and enough answers, no question waiting.
    await client.post("/interview", json={}, headers=headers)
    old = [{"question": "Q?", "answer": "An answer in my own words.", "phase": "dig"}] * 18
    await database.interviews.update_one({}, {"$set": {"turns": old, "current": None, "thin_at": 18}})
    assert (await client.get("/interview", headers=headers)).json()["needs_more"] is False
    state = (await client.post("/interview/question", headers=headers)).json()
    assert (state["ready_for_reveal"], state["question"]) == (True, None)
