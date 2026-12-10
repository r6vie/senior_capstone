"""Stand-ins for outside services, so tests never call Claude or send email."""

from anthropic.types.beta import BetaMessage, BetaTextBlock, BetaUsage

from trove.ai.client import Claude, ClaudeRefused, calling
from trove.ai.prompts import prompt_name


def text_message(text: str, stop_reason: str = "end_turn") -> BetaMessage:
    """A Messages API response containing one text block."""
    return BetaMessage(
        id="msg_test",
        type="message",
        role="assistant",
        model="claude-opus-5-5",
        content=[BetaTextBlock(type="text", text=text)],
        stop_reason=stop_reason,
        stop_sequence=None,
        usage=BetaUsage(input_tokens=1, output_tokens=1),
    )


# A product call that thinks must leave room to answer after the thinking: Opus thinks unless told not to, and at
# 600 or 900 tokens the thinking could use the whole budget and cut the JSON off (the start note, the card draft
# and the recommendation, 2026-12-07).
MIN_TOKENS_WHEN_THINKING = 2000


def check_room_to_answer(params: dict) -> None:
    thinking = (params.get("thinking") or {"type": "adaptive"})["type"]
    if (
        params.get("system")
        and thinking != "disabled"
        and params.get("max_tokens", 0) < MIN_TOKENS_WHEN_THINKING
    ):
        raise AssertionError(
            f"max_tokens={params.get('max_tokens')} with thinking {thinking}: the reply may be cut off. "
            f"Give it at least {MIN_TOKENS_WHEN_THINKING} or turn thinking off."
        )


EMPTY_FACTS = '{"organizations": [], "fields": [], "schools": [], "city": null, "stage": null}'
EMPTY_FIT = '{"lines": [], "topics": []}'


class FakeClaude(Claude):
    """Returns scripted responses in order and records every request it was sent."""

    def __init__(
        self,
        responses: list[BetaMessage] | None = None,
        model: str = "claude-opus-5-5",
        notes: list[BetaMessage] | None = None,
        facts: list[BetaMessage] | None = None,
        fits: list[BetaMessage] | None = None,
    ):
        self.model = model
        self.responses = list(responses or [])
        # When set, the Librarian's notes calls take their replies from here instead, so the look it
        # makes on every sent answer can't take a reply queued for the next question.
        self.notes = notes
        self.requests: list[dict] = []
        # Hidden search facts are read beside the interview's own steps (interview/facts.py). Their replies come from
        # here, an empty card by default, and their requests are kept apart, so they never take or shift another
        # step's reply.
        self.facts = facts
        self.fact_requests: list[dict] = []
        # The same for a book's contents lines and topics (books/lines.py): nothing set by default.
        self.fits = fits
        self.fit_requests: list[dict] = []

    async def create(self, **params) -> BetaMessage:
        """The next scripted reply. A queued exception (an SDK error, BudgetExceeded) is raised instead, through
        the same `calling` guard as the real client, so it is classified and held back the same way."""
        check_room_to_answer(params)
        if prompt_name(params.get("system")) == "interview/facts":
            self.fact_requests.append(self.request(params))
            return self.facts.pop(0) if self.facts else text_message(EMPTY_FACTS)
        if prompt_name(params.get("system")) == "books/fit":
            self.fit_requests.append(self.request(params))
            return self.fits.pop(0) if self.fits else text_message(EMPTY_FIT)
        with calling():
            queue = self.responses
            self.requests.append(self.request(params))
            if self.notes is not None and prompt_name(params.get("system")) == "interview/notes":
                queue = self.notes
            if not queue:
                raise AssertionError("FakeClaude ran out of scripted responses.")
            response = queue.pop(0)
            if isinstance(response, BaseException):
                raise response
        if response.stop_reason == "refusal":
            raise ClaudeRefused()
        return response

    async def stream(self, **params):
        """`create`'s scripted reply, in one piece. Never the real client's stream."""
        response = await self.create(**params)
        yield "".join(block.text for block in response.content if block.type == "text")


async def waiting_question_id(client, headers) -> str:
    # Null before the interview starts.
    state = (await client.get("/interview", headers=headers)).json() or {}
    question = state.get("question")
    return question["question_id"] if question else "no-question-waiting"


async def send_answer(client, headers, text: str):
    """Answer the waiting question, as a client looking at it would."""
    question_id = await waiting_question_id(client, headers)
    return await client.post(
        "/interview/answers", json={"answer": text, "question_id": question_id}, headers=headers
    )


async def send_skip(client, headers):
    question_id = await waiting_question_id(client, headers)
    return await client.post("/interview/skip", json={"question_id": question_id}, headers=headers)


async def finish_and_wait(client, headers, **body) -> dict:
    """End the interview or round. The writing runs after the response, so read where it got to."""
    response = await client.post("/interview/finish", headers=headers, **({"json": body} if body else {}))
    assert response.status_code == 200, response.text
    return (await client.get("/interview", headers=headers)).json()


async def choose_and_wait(client, headers, title: int) -> dict:
    """Choose a title. The book is written after the response, so read it."""
    response = await client.post("/interview/title", json={"title": title}, headers=headers)
    assert response.status_code == 200, response.text
    return (await client.get("/books/me", headers=headers)).json()
