"""When the Librarian stops without asking the model: an answer that signals a crisis (suicide, self-harm, abuse)
gets no marks and no notebook entries.

Everything else, grief, illness, family, faith, heartbreak, identity or legal trouble included, is the model's
judgment (Josef, 2026-12-08): the regex list misfired on ordinary answers ("fees came out", "the chemo dose
sheet"), and the Librarian is told to use its judgment about what's painful or private. The client runs its own
copy of this list so it can go quiet before any call; keep the two the same.
"""

import re

# Phrases that look like a silent subject and aren't. Blanked out before matching.
HARMLESS = [
    r"oh my god",
    r"death metal",
    r"bored to death",
    r"scared to death",
    r"to death",
    r"dying to",
    r"killing me",
    r"killing it",
    r"killed it",
    r"chronically online",
    r"dead serious",
    r"dead end",
    r"deadline",
    r"dead tired",
    r"drop[- ]dead",
    r"heart of the",
    r"broke(n)? the (build|record|story|news)",
    r"came out (of|on|in|to be|with|fine|well|better|worse|great|late|early|ahead|okay|ok|right)",
    r"transition(ed|ing)? (to|from|into|between)",
]

# Each names a crisis that makes an answer silent.
SUBJECTS = {
    "suicide or self-harm": r"\b(suicid\w*|kill(ed|ing)? (myself|himself|herself|themselves)|end(ing)? my life"
    r"|wanted to die|want to die|self[- ]harm\w*|cutting myself|hurt(ing)? myself)\b",
    "abuse": r"\b(sexual abuse|sexually abused|raped|rape|molest\w*|abused me|being abused|abuse at home"
    r"|domestic violence)\b",
}

_HARMLESS = re.compile("|".join(f"(?:{p})" for p in HARMLESS), re.IGNORECASE)
_SUBJECTS = {name: re.compile(pattern, re.IGNORECASE) for name, pattern in SUBJECTS.items()}
_APOSTROPHES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"'})


def subject_of(text: str) -> str | None:
    """The silent subject an answer is about, or None."""
    cleaned = _HARMLESS.sub(" ", text.translate(_APOSTROPHES))
    return next((name for name, pattern in _SUBJECTS.items() if pattern.search(cleaned)), None)


def is_silent(text: str) -> bool:
    return subject_of(text) is not None


# How a silent answer appears in any later Librarian prompt: never its words.
MASKED = "(personal; not shown)"
