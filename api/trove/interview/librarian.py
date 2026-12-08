"""The Librarian's red pencil: marks on the answer being typed (docs/librarian-plan.md; mechanics from
docs/LIBRARIAN_SPEC.md). There is no notebook: since 2026-12-07 nothing keeps working out of sight, and
the next question is chosen by the question call alone (Josef).

Stateless over what it's given, like the engine. The service keeps the marks on the interview. Every line
the model writes is checked here, because a schema can't check lengths or substrings: a failure gets one
retry with the broken rules listed, and anything still broken is dropped. Nothing here reaches the book.
"""

import copy
import hashlib
import json
import re
import unicodedata
from typing import Literal

from anthropic import transform_schema
from pydantic import BaseModel, Field

from trove.ai.client import Claude, text_of
from trove.ai.prompts import load_prompt
from trove.interview import silence
from trove.interview.engine import Turn

# A cheap, quick model reads over the member's shoulder; Opus still writes the questions and the book.
# Thinking stays on: off, the notes in Overdue got markedly less sharp and much rarer.
NOTES_MODEL = "claude-haiku-5-5"
NOTES_EFFORT = "low"
NOTES_MAX_TOKENS = 8000
# The look after Send has to land while the next question is still being written (about 3 s), so it
# doesn't think, has a small budget and drops what fails the checks instead of trying again.
QUICK_MAX_TOKENS = 1500
NOTE_CHARS = 32
ANCHOR_WORDS = 8
# Caps, per answer and per interview.
MAX_MARKS_PER_ANSWER = 3
# The payoffs that make the marks matter because they come back (docs/librarian-plan.md, "What makes it
# fun"): one back-cover line and one running bit per interview.
MAX_BACK_COVER = 1
MAX_RUNNING_BITS = 1
BACK_COVER_WORDS = (5, 40)
RUNNING_BIT_COUNT = (3, 6)
# Lines the code writes itself, word for word, so they need no checking.
CREDIT_NOTES = ("better.", "there it is.")
# Cost controls.
MAX_CALLS_PER_ANSWER = 8
MAX_CALLS_PER_HOUR = 200
# The model sees this many earlier answers, newest last.
EARLIER_ANSWERS = 8

Move = Literal["underline", "strike", "circle", "note", "back_cover"]


class Mark(BaseModel):
    """A mark on the member's exact words: `anchor` is a substring of the answer, `occurrence` which
    one (1 is the first). The client places it only while the anchor still matches."""

    id: str
    move: Move
    anchor: str
    occurrence: int
    # The handwritten note above the anchor. A strike's note is the better word.
    note: str | None
    # A running bit's count, 3-6, drawn as "xN". Null for every other move.
    count: int | None = None
    # When the member sharpened the words this mark teased: its old note, struck, under the credit.
    struck_note: str | None = None


# What the model returns. Ids and every check are added in code.


class _NewMark(BaseModel):
    move: Move
    anchor: str = Field(
        description="1-8 whole words copied exactly from the answer; for back_cover, one whole sentence."
    )
    occurrence: int = Field(1, description="Which occurrence of the anchor, 1 being the first.")
    note: str | None = Field(None, description="At most 32 characters. Required for a strike.")


class _Credit(BaseModel):
    id: str = Field(description="The id of a mark whose words the member has since sharpened.")
    anchor: str = Field(description="The sharpened words, 1-8, copied exactly from the answer now.")
    occurrence: int = 1
    note: Literal["better.", "there it is."]


class _Notes(BaseModel):
    silent: bool = Field(description="True if the answer is about a subject that silences you.")
    keep_marks: list[str] = Field(description="Ids of current marks that still fit.")
    marks: list[_NewMark]
    credit: list[_Credit] = Field(default_factory=list, description="Marks to credit for an edit.")


class Notes(BaseModel):
    """The result of one look at the answer. `marks` is the full set that should show for this answer
    once it's applied; the service works out what the client keeps, adds and erases."""

    silent: bool
    marks: list[Mark]
    added_marks: list[Mark]
    # Marks credited for an edit: same id, new anchor and note.
    revised_marks: list[Mark] = []


# Ids are stable hashes, so the same mark keeps its id across repeated calls.


def _hash(*parts: object) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:16]


def mark_id(move: str, anchor: str, occurrence: int) -> str:
    return f"m_{_hash(move, anchor.casefold(), occurrence)}"


# Text helpers.

_PUNCT = str.maketrans(
    {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-"}
)
_STOP_WORDS = (
    "a an the and or but of to in on at for with from by about as into than then that this these those it its"
    " is was were be been being am are i me my mine you your yours he she they them their his her we us our"
    " not no so very just really also too more most some any all what which who when where why how there"
    " here do did does done have has had can could would should will shall may might must one two like"
    " thing things stuff kind sort lot lots get got make made know think"
)
_STOP = frozenset(_STOP_WORDS.split())


def _fold(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_PUNCT)).strip().casefold()


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9][a-z0-9'-]*", _fold(text))


def content_words(text: str) -> set[str]:
    return {w.strip("'-") for w in _words(text) if len(w) >= 4 and w not in _STOP}


def occurrences(text: str, anchor: str) -> int:
    """Whole-word occurrences of `anchor` in `text`, ignoring case and curly punctuation."""
    needle = _fold(anchor)
    if not needle:
        return 0
    # "van" is in "the van's battery": a possessive still counts, a contraction ("don" in "don't") doesn't.
    return len(re.findall(rf"(?<![\w']){re.escape(needle)}(?!\w)(?!'(?!s\b)\w)", _fold(text)))


def anchor_holds(text: str, anchor: str, occurrence: int) -> bool:
    return 1 <= len(_words(anchor)) <= ANCHOR_WORDS and 1 <= occurrence <= occurrences(text, anchor)


def word_count(text: str) -> int:
    return len(text.split())


def _sentences_ended(text: str) -> int:
    return len(re.findall(r"[.!?](?=\s|$)", text))


def nothing_to_read(previous: str, text: str) -> bool:
    """The no-model shortcut. The Librarian reacts only after a sentence ends, so a look is skipped
    unless a sentence has ended since the last one, and the text has grown by 2 words or changed."""
    if _fold(previous) == _fold(text):
        return True
    ended = _sentences_ended(text) > _sentences_ended(previous) or (
        text.rstrip().endswith((".", "!", "?")) and _fold(text) != _fold(previous)
    )
    return not ended


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


# The checks on every line the Librarian writes.

SLANG = (
    "slay|bestie|main character|it's giving|no cap|rizz|rent free|vibes?|mood|era|delulu|ate|chef's kiss"
    "|unhinged|low-?key|high-?key|hits different|core memory|npc|based|ratio|load-bearing|but make it|is carrying"
    "|has entered the chat|lol|haha|lmao|omg|fr|tbh|ngl|iconic|bussin|sus|yeet|periodt|bruh"
)
# Talk about the interview itself: every line must stand on its own.
META = (
    r"question|questions|interview|quiz|so far|keep going|tell me more|go on|guess|next up|later on"
    r"|noted for later|the librarian|chapter \d|this answer|your answer"
)
# Never commented on unless the member used the word themselves.
SENSITIVE = (
    "money|salary|debt|religion|religious|god|church|faith|pray|gay|queer|trans|sex|sexy|dating|boyfriend"
    "|girlfriend|husband|wife|married|divorce|pregnant|weight|fat|skinny|ugly|pretty|health|sick|disease"
    "|therapy|depressed|anxious|race|gender|politics|democrat|republican|grades|gpa|smart|stupid|dumb|accent"
)
# Language, nationality and heritage are never commented on, not even admiringly.
HERITAGE = (
    "heritage|immigrant|immigrants|native|mother tongue|first language|second language|bilingual|accent"
    "|ethnic|ethnicity|culture|cultural|homeland|motherland|diaspora|abroad|foreign|nationality|citizen"
    "|american|african|asian|european|latin|hispanic|arab|arabic|chinese|mandarin|cantonese|japanese|korean"
    "|vietnamese|filipino|tagalog|indian|hindi|urdu|punjabi|tamil|telugu|bengali|pakistani|bangladeshi"
    "|nepali|persian|farsi|iranian|turkish|greek|italian|french|german|spanish|portuguese|brazilian|mexican"
    "|russian|ukrainian|polish|jewish|hebrew|yiddish|muslim|hindu|sikh|buddhist|christian|catholic|nigerian"
    "|ghanaian|kenyan|ethiopian|somali|egyptian|lebanese|syrian|haitian|cuban|puerto rican|dominican"
    "|colombian|venezuelan|peruvian|irish|scottish|english|british|canadian|swahili|yoruba|igbo"
)
_EMOJI = re.compile("[\U0001f000-\U0001faff☀-➿⬀-⯿️]")
_BANNED_CHARS = re.compile(r"[!\"#\u201c\u201d]")
_WE = re.compile(r"\b(we|us|our|ours|we're|we've|let's)\b", re.IGNORECASE)
_LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})
_CONTACT = [
    re.compile(r"(?:\+?\d[\s().-]*){7,}"),  # phone numbers
    re.compile(
        r"[\w.+-]+\s*(?:@|\(at\)|\[at\]|\s+at\s+)\s*[\w-]+\s*(?:\.|\(dot\)|\[dot\]|\s+dot\s+)\s*[a-z]{2,}",
        re.I,
    ),
    re.compile(r"https?://|www\.", re.I),
    re.compile(r"\b[\w-]+\.(?:com|org|net|edu|io|co|me|app|dev|ai|gg|ly|us|uk)\b", re.I),
    re.compile(r"(?<![\w.])@\w{2,}"),
]
# Lines kept from the prompt's examples: the model must not copy them.
PROMPT_EXAMPLES = {
    "a press release with a pulse.",
    "the spreadsheet has a fan.",
    "two sentences of warm-up.",
    "a verb would help.",
    "who signed off?",
    "a budget line, not a story.",
    "the deadline did that.",
    "the kettle is in every scene.",
}


# The plan's own signature lines are the voice, not examples to avoid (docs/librarian-plan.md).
SIGNATURE_LINES = {
    "says who?",
    "a number would help.",
    "this is the chapter.",
    "résumé voice.",
    "buried the lead.",
    "good. keep that.",
}


def copies_an_example(line: str) -> bool:
    """An example from the prompt, word for word or with one word swapped ("the van has tenure." for
    "the whiteboard has tenure."). Swapping the noun keeps the joke, so it's still a copy."""
    if _fold(line) in SIGNATURE_LINES:
        return False
    words = _words(line)
    for example in PROMPT_EXAMPLES:
        model = _words(example)
        if len(model) >= 3 and len(model) == len(words):
            if sum(a != b for a, b in zip(model, words, strict=True)) <= 1:
                return True
        elif words == model:
            return True
    return False


def _words_of(pattern: str) -> re.Pattern:
    return re.compile(rf"(?<![\w'])(?:{pattern})(?![\w'])", re.IGNORECASE)


# Generic lines aren't blocked in code: the prompt keeps them rare, and a rare one is fine.
_SLANG, _META = _words_of(SLANG), _words_of(META)
_SENSITIVE, _HERITAGE = _words_of(SENSITIVE), _words_of(HERITAGE)


def _deleet(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    # "j o h n" is a word spelled out to slip past a filter.
    plain = re.sub(r"\b(?:\w ){3,}\w\b", lambda m: m.group(0).replace(" ", ""), plain)
    return plain.translate(_LEET)


def line_problems(line: str, *, limit: int, member_text: str) -> list[str]:
    """Why a line the Librarian wrote breaks the rules. `member_text` is everything the member has
    said, for the terms only they may bring up."""
    problems = []
    text = line.strip()
    if not text:
        return ["it's empty"]
    if len(text) > limit:
        problems.append(f"it's {len(text)} characters, and the limit is {limit}")
    for pattern in _CONTACT:
        if pattern.search(text) or pattern.search(_deleet(text)):
            problems.append("it has contact details, a link or a handle")
            break
    said = _fold(member_text)
    for found in {m.group(0).lower() for m in _SENSITIVE.finditer(text)}:
        if not re.search(rf"(?<![\w']){re.escape(found)}(?![\w'])", said):
            problems.append(f"it brings up {found!r}, which the member didn't")
    if _BANNED_CHARS.search(text) or _EMOJI.search(text):
        problems.append("it has an exclamation mark, a quotation mark, a hashtag or an emoji")
    if _WE.search(text):
        problems.append('it says "we", "us" or "our"')
    if found := _SLANG.search(_deleet(text)):
        problems.append(f"it uses slang ({found.group(0)!r})")
    if found := _META.search(text):
        problems.append(f"it talks about the interview itself ({found.group(0)!r})")
    if found := _HERITAGE.search(text):
        problems.append(f"it comments on language or heritage ({found.group(0)!r})")
    capitals = [
        w for w in re.findall(r"\b[A-Z][\w'-]*", text) if w not in ("I", "I'm", "I'd", "I've", "I'll")
    ]
    if any(not re.search(rf"\b{re.escape(w)}\b", member_text) for w in capitals):
        problems.append("it isn't lowercase")
    if copies_an_example(text):
        problems.append("it copies an example from the instructions")
    return problems


def back_cover_holds(answer: str, anchor: str) -> bool:
    """A back-cover line is one whole sentence of the answer, word for word."""
    low, high = BACK_COVER_WORDS
    return low <= word_count(anchor) <= high and any(_fold(s) == _fold(anchor) for s in sentences(answer))


def running_count(answers: list[str], anchor: str) -> int:
    """How many answers, this one included, mention the running bit."""
    return sum(1 for text in answers if occurrences(text, anchor))


def mark_problems(mark: _NewMark, *, answer: str, earlier: list[str], member_text: str) -> list[str]:
    problems = []
    if mark.move == "back_cover":
        if not back_cover_holds(answer, mark.anchor):
            problems.append("a back_cover anchor must be one whole sentence of the answer, copied exactly")
    elif not anchor_holds(answer, mark.anchor, mark.occurrence):
        problems.append(f"the anchor {mark.anchor!r} isn't 1-8 whole words of the answer at that occurrence")
    if mark.move != "back_cover" and not (mark.note or "").strip():
        # An underline with nothing written is a mark the member can't read anything into.
        problems.append(f"a {mark.move} needs its note")
    if mark.note:
        problems += line_problems(mark.note, limit=NOTE_CHARS, member_text=member_text)
        if mark.move != "circle":
            # Only a callback circle may reach back to an earlier answer.
            stray = content_words(mark.note) - content_words(answer)
            if stray & content_words(" ".join(earlier)):
                problems.append("its note brings back words from an earlier answer")
    if found := _HERITAGE.search(mark.anchor):
        problems.append(f"it marks a language or heritage word ({found.group(0)!r})")
    if mark.move == "circle" and running_count([*earlier, answer], mark.anchor) < RUNNING_BIT_COUNT[0]:
        problems.append("a running bit is for a concrete thing that came up in at least two earlier answers")
    return problems


# The call.


class Context(BaseModel):
    """What the service hands over for one look at the answer."""

    question: str
    question_number: int
    # "the interview" or "a round of adding to their book".
    setting: str
    earlier: list[Turn]
    # Turn numbers of earlier answers that were silent: they're masked, never sent.
    silent_turns: list[int]
    answer: str
    pasted: bool
    marks: list[Mark]
    # Marks whose words have left the answer since the last look, to credit an edit.
    lost_marks: list[Mark] = []
    back_cover_used: bool = False
    running_bit_used: bool = False


def _earlier_block(context: Context) -> str:
    first = max(1, len(context.earlier) - EARLIER_ANSWERS + 1)
    lines = []
    for number, turn in enumerate(context.earlier, start=1):
        if number < first:
            continue
        answer = silence.MASKED if number in context.silent_turns else (turn.answer.strip() or "(skipped)")
        lines.append(f"Q{number}: {turn.question}\nA{number}: {answer}\n")
    return "\n".join(lines)


def _prefix(context: Context) -> str:
    """The part that stays the same for every look at one answer, so it's read from the cache."""
    return (
        f"<situation>\nThis is {context.setting}, answer number {context.question_number}.\n</situation>\n\n"
        f"<earlier_answers>\n{_earlier_block(context) or '(none yet)'}</earlier_answers>\n\n"
        f"<question>Q{context.question_number}: {context.question}</question>\n"
    )


def _now(context: Context) -> str:
    marks = [m.model_dump() for m in context.marks]
    room = MAX_MARKS_PER_ANSWER - len(context.marks)
    lost = [m.model_dump(include={"id", "move", "anchor", "note"}) for m in context.lost_marks]
    used = {"back cover line": context.back_cover_used, "running bit": context.running_bit_used}
    counts = f"Marks on this answer: {len(context.marks)} of {MAX_MARKS_PER_ANSWER}. " + " ".join(
        f"The {name} is {'used' if spent else 'still free'}." for name, spent in used.items()
    )
    pasted = "\nThe member pasted some of this text." if context.pasted else ""
    return (
        f"<current_marks>\n{json.dumps(marks, indent=1)}\n</current_marks>\n\n"
        f"<marks_whose_words_left>\n{json.dumps(lost, indent=1)}\n</marks_whose_words_left>\n\n"
        f"<counts>{counts}{' No room for new marks.' if room <= 0 else ''}{pasted}</counts>\n\n"
        f"<answer>\n{context.answer}\n</answer>\n\n"
        "Look at the answer as it stands. Usually write nothing new."
    )


def _member_text(context: Context) -> str:
    said = [
        t.answer
        for n, t in enumerate(context.earlier, start=1)
        if n not in context.silent_turns and t.answer.strip()
    ]
    return " ".join([*said, context.answer])


def on_notes_model(claude: Claude) -> Claude:
    """The same client, with whatever guards it, on the notes model. The scripted stand-in is kept."""
    if not hasattr(claude, "request"):
        return claude
    notes = copy.copy(claude)
    notes.model = NOTES_MODEL
    return notes


async def _ask(
    claude: Claude, messages: list[dict], effort: str = NOTES_EFFORT, *, quick: bool = False
) -> tuple[_Notes, str]:
    response = await claude.create(
        max_tokens=QUICK_MAX_TOKENS if quick else NOTES_MAX_TOKENS,
        # Cached across every answer of every interview.
        system=[
            {"type": "text", "text": load_prompt("interview/notes"), "cache_control": {"type": "ephemeral"}}
        ],
        thinking={"type": "disabled"} if quick else {"type": "adaptive"},
        output_config={
            "effort": effort,
            "format": {"type": "json_schema", "schema": transform_schema(_Notes)},
        },
        messages=messages,
    )
    raw = text_of(response)
    return _Notes.model_validate_json(raw), raw


def _trimmed(anchor: str) -> str:
    return " ".join(anchor.split()[:ANCHOR_WORDS]).rstrip(",;:.!?")


def _trim_anchors(raw: _Notes, context: Context) -> _Notes:
    """Cut an anchor that runs past 8 words to its first 8, when those still point at the same words:
    the line is usually fine, and without this the look after Send, which has no retry, loses it."""
    marks = []
    for mark in raw.marks:
        short = _trimmed(mark.anchor)
        # Only when the shorter words occur as often as the longer ones, so the occurrence still counts
        # to the same place.
        if (
            mark.move != "back_cover"
            and word_count(mark.anchor) > ANCHOR_WORDS
            and occurrences(context.answer, short) == occurrences(context.answer, mark.anchor)
        ):
            mark = mark.model_copy(update={"anchor": short})
        marks.append(mark)
    return raw.model_copy(update={"marks": marks})


def _problems(raw: _Notes, context: Context) -> list[str]:
    """Every broken rule, for the one retry."""
    member = _member_text(context)
    earlier = [t.answer for n, t in enumerate(context.earlier, start=1) if n not in context.silent_turns]
    listed = []
    for n, mark in enumerate(raw.marks, start=1):
        listed += [
            f"mark {n}: {p}"
            for p in mark_problems(mark, answer=context.answer, earlier=earlier, member_text=member)
        ]
    lost = {m.id: m for m in context.lost_marks}
    for credit in raw.credit:
        if credit.id not in lost:
            listed.append(f"credit {credit.id}: only a mark whose words left the answer can be credited")
        elif not anchor_holds(context.answer, credit.anchor, credit.occurrence):
            listed.append(f"credit {credit.id}: {credit.anchor!r} isn't 1-8 whole words of the answer")
    return listed


async def look(claude: Claude, context: Context, *, effort: str = NOTES_EFFORT, quick: bool = False) -> Notes:
    """One look at the answer as it stands: which marks to keep, add and credit. Raises like the
    engine (ClaudeRefused, SDK errors, ValueError); the service degrades to keeping everything.
    `quick` is the look after Send: no thinking and no retry, so it lands during the question wait."""
    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": _prefix(context), "cache_control": {"type": "ephemeral"}},
                {"type": "text", "text": _now(context)},
            ],
        }
    ]
    raw, text = await _ask(claude, messages, effort, quick=quick)
    raw = _trim_anchors(raw, context)
    if not quick and not raw.silent and (problems := _problems(raw, context)):
        retry = [
            *messages,
            {"role": "assistant", "content": text},
            {
                "role": "user",
                "content": load_prompt("interview/notes_retry") + "\n\n- " + "\n- ".join(problems),
            },
        ]
        raw, _ = await _ask(claude, retry, effort)
    return _apply(raw, context)


def _apply(raw: _Notes, context: Context) -> Notes:
    """Keep only what passes every check and fits every cap."""
    if raw.silent:
        return Notes(silent=True, marks=[], added_marks=[])
    member = _member_text(context)
    earlier = [t.answer for n, t in enumerate(context.earlier, start=1) if n not in context.silent_turns]
    keep = set(raw.keep_marks)
    marks = [m for m in context.marks if m.id in keep and mark_holds(m, context.answer)]
    back_cover = context.back_cover_used or any(m.move == "back_cover" for m in marks)
    running = context.running_bit_used or any(m.move == "circle" for m in marks)
    every_answer = [*earlier, context.answer]
    # A member who sharpened marked words gets credit: the mark comes back on the new words.
    revised_marks = []
    lost = {m.id: m for m in context.lost_marks}
    for credit in raw.credit:
        old = lost.pop(credit.id, None)
        if old is None or not anchor_holds(context.answer, credit.anchor, credit.occurrence):
            continue
        if len(marks) >= MAX_MARKS_PER_ANSWER:
            break
        credited = old.model_copy(
            update={
                "anchor": credit.anchor,
                "occurrence": credit.occurrence,
                "note": credit.note,
                "struck_note": old.note,
            }
        )
        marks.append(credited)
        revised_marks.append(credited)
    added_marks = []
    for new in raw.marks:
        if len(marks) >= MAX_MARKS_PER_ANSWER:
            break
        if mark_problems(new, answer=context.answer, earlier=earlier, member_text=member):
            continue
        if (new.move == "back_cover" and back_cover) or (new.move == "circle" and running):
            continue
        note = (new.note or "").strip() or None
        count = None
        if new.move == "circle":
            count = min(running_count(every_answer, new.anchor), RUNNING_BIT_COUNT[1])
            # The client draws the count; a note that repeats it would show it twice.
            note = re.sub(r"^[\u00d7x]\s*\d+\.?\s*", "", note or "").strip() or None
        mark = Mark(
            id=mark_id(new.move, new.anchor, new.occurrence),
            move=new.move,
            anchor=new.anchor.strip(),
            occurrence=1 if new.move == "back_cover" else new.occurrence,
            note=None if new.move == "back_cover" else note,
            count=count,
        )
        if any(m.id == mark.id for m in marks):
            continue
        back_cover = back_cover or mark.move == "back_cover"
        running = running or mark.move == "circle"
        marks.append(mark)
        added_marks.append(mark)

    return Notes(
        silent=False,
        marks=marks,
        added_marks=added_marks,
        revised_marks=revised_marks,
    )


# Keeping marks true to the text as it changes, with no model call.


def mark_holds(mark: Mark, text: str) -> bool:
    if mark.move == "back_cover":
        return back_cover_holds(text, mark.anchor)
    return anchor_holds(text, mark.anchor, mark.occurrence)


def marks_that_hold(marks: list[Mark], text: str) -> list[Mark]:
    return [m for m in marks if mark_holds(m, text)]
