"""Fixed searches against the sample books (trove/books/samples.py), each with the chapters that answer it.

`kind` says what the search is like:
- "need": a member describes what they want help with, in their own words.
- "vague": a feeling more than a question, the way a member might start a conversation. Several chapters
  are fair answers, so `expect` is wider.
- "keyword": a topic word or two, as typed in a search box.
- "name": an author's name, whole or in part.
- "variant": a spelling a literal match misses: a typo, a joined or split word, another word form.
- "near": nothing in the samples is about it, but a book on a genuinely adjacent topic is. The word match finds
  nothing; the Librarian should offer that book as near, and its heading should say so (Josef, 2026-12-07).
- "none": nothing in the samples answers it, so the right answer is no result.

`plenty` marks a topic several books are about: its picks must all be exact, never padded with near ones.

`expect` lists (book title, chapter title) pairs; any one of them is a hit. A name search expects the book,
with chapter None. `also` lists chapters that are a fair answer too, but not the best one.

The Librarian should ask its one question on a vague need and answer a clear one, without asking. `ask`
marks a clear need where asking is fair too ("may"). It should say nothing fits on a "none" case. Names are
scored on the word match that answers as the member types, since the Librarian doesn't see names; a name to the
Librarian is answered in code with only the books by that name.
"""

from .vague import CASES as VAGUE

CASES: list[dict] = [
    # What members say they need.
    {
        "query": "I want to start a company",
        "kind": "need",
        "ask": "may",
        "expect": [
            ("The Quiet Founder", "Starting again"),
            ("The Quiet Founder", "Pitching without performing"),
        ],
        "also": [("The Quiet Founder", "Hiring your first five")],
    },
    {
        "query": "how do I get a professor to let me into their research lab",
        "kind": "need",
        "expect": [("Lab Notebooks and Late Buses", "The cold email that worked")],
    },
    {
        "query": "my parents want me to be a doctor but I don't want to go to med school",
        "kind": "need",
        "expect": [("From Pre-Med to Product", "Telling my parents")],
    },
    {
        "query": "I get really nervous before I perform or present",
        "kind": "need",
        "expect": [("Concerts in Empty Rooms", "Stage fright never left")],
        "also": [("Lab Notebooks and Late Buses", "Presenting to people smarter than you")],
    },
    {
        "query": "my experiments keep failing and I'm behind schedule",
        "kind": "need",
        "expect": [("Lab Notebooks and Late Buses", "Failing experiments on schedule")],
    },
    {
        "query": "I need to pitch to investors and I'm an introvert",
        "kind": "need",
        "expect": [("The Quiet Founder", "Pitching without performing")],
    },
    {
        "query": "working in the family business with my dad",
        "kind": "need",
        "expect": [("Small Town, Big Contracts", "Working for your father")],
    },
    {
        "query": "how to write a grant application that gets funded",
        "kind": "need",
        "expect": [("Money for Nonprofits", "Writing for the reviewer")],
        "also": [("The Second Language Classroom", "Building a program on no budget")],
    },
    {
        "query": "I can't sleep since I started working night shifts",
        "kind": "need",
        "expect": [("The Night Shift Knows", "Learning to sleep in daylight")],
    },
    {
        "query": "getting into health tech without a computer science degree",
        "kind": "need",
        "expect": [
            ("From Pre-Med to Product", "Clinical knowledge is a skill"),
            ("From Pre-Med to Product", "Learning just enough SQL"),
        ],
    },
    {
        "query": "my team wants to rewrite our old codebase from scratch",
        "kind": "need",
        "expect": [("Shipping Code Nobody Notices", "Saying no to a rewrite")],
    },
    {
        "query": "being on call is burning me out",
        "kind": "need",
        "expect": [("Shipping Code Nobody Notices", "On-call without burning out")],
    },
    {
        "query": "how do I get engineers to actually build my designs",
        "kind": "need",
        "expect": [("Designing for the Back Office", "Convincing engineers")],
        "also": [("Designing for the Back Office", "Saving ten seconds, ten thousand times")],
    },
    {
        "query": "I lost a case and have to face the next client tomorrow",
        "kind": "need",
        "expect": [("Arguing for a Living", "Losing and going back the next day")],
    },
    {
        "query": "my startup is running out of money, should I shut it down",
        "kind": "need",
        "expect": [("The Quiet Founder", "Shutting down well")],
    },
    {
        "query": "students who have given up on math",
        "kind": "need",
        "expect": [
            ("Teaching Kids Who Hate Math", "The first week decides the year"),
            ("Teaching Kids Who Hate Math", "Wrong answers are data"),
        ],
    },
    {
        "query": "leaving a stable job to go back to something I care about",
        "kind": "need",
        "expect": [("Teaching Kids Who Hate Math", "Leaving teaching, and coming back")],
        "also": [("From Pre-Med to Product", "Telling my parents")],
    },
    {
        "query": "convincing a developer to keep an old building instead of tearing it down",
        "kind": "need",
        "expect": [("Fixing Old Buildings", "Selling preservation to developers")],
    },
    {
        "query": "nobody uses the model I built",
        "kind": "need",
        "expect": [("The Accidental Data Scientist", "The model nobody used")],
    },
    {
        "query": "making money as a musician",
        "kind": "need",
        "expect": [("Concerts in Empty Rooms", "The gig economy before it had a name")],
    },
    {
        "query": "running an emergency drill people actually take seriously",
        "kind": "need",
        "expect": [("Running Toward the Fire", "Drills people take seriously")],
    },
    # Vaguer, conversational needs.
    {
        "query": "I'm a junior and I feel behind",
        "kind": "vague",
        "expect": [
            ("Lab Notebooks and Late Buses", "Failing experiments on schedule"),
            ("Lab Notebooks and Late Buses", "The cold email that worked"),
            ("Translating for My Parents", "Getting into public health from the side door"),
            ("The Accidental Data Scientist", "Asking the dumb question"),
            ("From Pre-Med to Product", "Telling my parents"),
        ],
    },
    {
        "query": "I don't really know what I want to do after graduation",
        "kind": "vague",
        "expect": [
            ("From Pre-Med to Product", "Telling my parents"),
            ("Translating for My Parents", "Getting into public health from the side door"),
            ("Teaching Kids Who Hate Math", "Leaving teaching, and coming back"),
            ("The Accidental Data Scientist", "Physics trains you for messy data"),
            ("Weather Is a Business", "Coding your way into meteorology"),
        ],
    },
    {
        "query": "everyone in my lab seems smarter than me",
        "kind": "vague",
        # It says where (a lab), so answering is fair too.
        "ask": "may",
        "expect": [
            ("Lab Notebooks and Late Buses", "Presenting to people smarter than you"),
            ("The Accidental Data Scientist", "Asking the dumb question"),
        ],
    },
    {
        "query": "I'm scared I picked the wrong major",
        "kind": "vague",
        "expect": [
            ("From Pre-Med to Product", "Telling my parents"),
            ("The Accidental Data Scientist", "Physics trains you for messy data"),
            ("Weather Is a Business", "Coding your way into meteorology"),
            ("Translating for My Parents", "Getting into public health from the side door"),
        ],
    },
    {
        "query": "how do I get people to take me seriously when I'm the youngest in the room",
        "kind": "vague",
        "expect": [
            ("Arguing for a Living", "Clients who don't trust you"),
            ("Designing for the Back Office", "Convincing engineers"),
            ("Lab Notebooks and Late Buses", "Presenting to people smarter than you"),
            ("The Accidental Data Scientist", "Asking the dumb question"),
            ("From Pre-Med to Product", "Clinical knowledge is a skill"),
        ],
    },
    {
        "query": "I feel like I'm not good enough to be here",
        "kind": "vague",
        "expect": [
            ("Lab Notebooks and Late Buses", "Presenting to people smarter than you"),
            ("Concerts in Empty Rooms", "Stage fright never left"),
            ("The Accidental Data Scientist", "Asking the dumb question"),
            ("Coaching the Bench", "The players who don't start"),
        ],
    },
    {
        "query": "I'm tired all the time and not sure it's worth it",
        "kind": "vague",
        "expect": [
            ("Shipping Code Nobody Notices", "On-call without burning out"),
            ("The Night Shift Knows", "Learning to sleep in daylight"),
            ("Teaching Kids Who Hate Math", "Leaving teaching, and coming back"),
        ],
    },
    # Keywords.
    {"query": "SQL", "kind": "keyword", "expect": [("From Pre-Med to Product", "Learning just enough SQL")]},
    {
        "query": "urban farming",
        "kind": "keyword",
        "expect": [
            ("Growing Food in the City", "Starting on a vacant lot"),
            ("Growing Food in the City", "Lettuce pays, tomatoes don't"),
            ("Growing Food in the City", "Community before customers"),
        ],
    },
    {
        "query": "fundraising donors",
        "kind": "keyword",
        "expect": [("Money for Nonprofits", "Donors want a story, not a chart")],
    },
    # Names.
    {"query": "Kofi", "kind": "name", "expect": [("From Pre-Med to Product", None)]},
    {"query": "Hannah Brennan", "kind": "name", "expect": [("Arguing for a Living", None)]},
    # A typo in a name finds the close spelling, and no book on a topic.
    {"query": "Hanah Brenan", "kind": "name", "expect": [("Arguing for a Living", None)]},
    # A topic several books are about: no padding.
    {
        "query": "teaching",
        "kind": "keyword",
        "ask": "may",
        "plenty": True,
        "expect": [("Teaching Kids Who Hate Math", None), ("The Second Language Classroom", None)],
    },
    # Nothing is about these, but a book next door is.
    {"query": "hurricanes", "kind": "near", "expect": [("Weather Is a Business", None)]},
    {"query": "climate change", "kind": "near", "expect": [("Weather Is a Business", None)]},
    # Spellings a literal match misses.
    {
        "query": "premed",
        "kind": "variant",
        # A bare topic word may get the one question.
        "ask": "may",
        "expect": [("From Pre-Med to Product", None)],
    },
    {
        "query": "entrepeneur",
        "kind": "variant",
        # A bare topic word may get the one question.
        "ask": "may",
        "expect": [
            ("The Quiet Founder", "Starting again"),
            ("The Quiet Founder", "Pitching without performing"),
        ],
    },
    {
        "query": "forecasting weather",
        "kind": "variant",
        "expect": [
            ("Weather Is a Business", "Who pays for a forecast"),
            ("Weather Is a Business", "Being wrong in public"),
        ],
    },
    {
        "query": "suppliers shortages",
        "kind": "variant",
        "expect": [("Supply Chains Are People", "Calling suppliers before you need them")],
    },
    # Nothing in the samples answers these.
    {"query": "deep sea diving certification", "kind": "none", "expect": []},
    {"query": "help me with my tax return", "kind": "none", "expect": []},
    {"query": "baking sourdough bread", "kind": "none", "expect": []},
]

# Vague life-stage needs, must-pass on every shelf (vague.py).
CASES += VAGUE
