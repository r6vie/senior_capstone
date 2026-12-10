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
            ("The Quiet Founder", "Starting a second company after a failure"),
            ("The Quiet Founder", "Pitching investors as an introvert"),
        ],
        "also": [("The Quiet Founder", "Hiring my first team at a startup")],
    },
    {
        "query": "how do I get a professor to let me into their research lab",
        "kind": "need",
        "expect": [
            ("Lab Notebooks and Late Buses", "Getting into a research lab by cold emailing a professor")
        ],
    },
    {
        "query": "my parents want me to be a doctor but I don't want to go to med school",
        "kind": "need",
        "expect": [("From Pre-Med to Product", "Telling my parents I wasn't going to medical school")],
    },
    {
        "query": "I get really nervous before I perform or present",
        "kind": "need",
        "expect": [("Concerts in Empty Rooms", "Performing with stage fright that never went away")],
        "also": [("Lab Notebooks and Late Buses", "Presenting my first research poster")],
    },
    {
        "query": "my experiments keep failing and I'm behind schedule",
        "kind": "need",
        "expect": [("Lab Notebooks and Late Buses", "Planning research around experiments that fail")],
    },
    {
        "query": "I need to pitch to investors and I'm an introvert",
        "kind": "need",
        "expect": [("The Quiet Founder", "Pitching investors as an introvert")],
    },
    {
        "query": "working in the family business with my dad",
        "kind": "need",
        "expect": [("Small Town, Big Contracts", "Working with my father in the family business")],
    },
    {
        "query": "how to write a grant application that gets funded",
        "kind": "need",
        "expect": [("Money for Nonprofits", "Writing grants after reading them for a foundation")],
        "also": [("The Second Language Classroom", "Building an adult English program with no budget")],
    },
    {
        "query": "I can't sleep since I started working night shifts",
        "kind": "need",
        "expect": [("The Night Shift Knows", "Adjusting to sleeping by day on night shift")],
    },
    {
        "query": "getting into health tech without a computer science degree",
        "kind": "need",
        "expect": [
            ("From Pre-Med to Product", "Using clinical experience in health software"),
            ("From Pre-Med to Product", "Teaching myself just enough SQL to answer my own questions"),
        ],
    },
    {
        "query": "my team wants to rewrite our old codebase from scratch",
        "kind": "need",
        "expect": [("Shipping Code Nobody Notices", "Replacing a legacy system piece by piece")],
    },
    {
        "query": "being on call is burning me out",
        "kind": "need",
        "expect": [("Shipping Code Nobody Notices", "Fixing an on-call rotation that was wearing me out")],
    },
    {
        "query": "how do I get engineers to actually build my designs",
        "kind": "need",
        "expect": [("Designing for the Back Office", "Getting engineers to prioritize design work")],
        "also": [("Designing for the Back Office", "Making the case for small UX fixes with math")],
    },
    {
        "query": "I lost a case and have to face the next client tomorrow",
        "kind": "need",
        "expect": [("Arguing for a Living", "Recovering from a lost case as a young attorney")],
    },
    {
        "query": "my startup is running out of money, should I shut it down",
        "kind": "need",
        "expect": [("The Quiet Founder", "Shutting down my first company")],
    },
    {
        "query": "students who have given up on math",
        "kind": "need",
        "expect": [
            ("Teaching Kids Who Hate Math", "Setting up a middle-school math class on day one"),
            ("Teaching Kids Who Hate Math", "Teaching math from students' mistakes"),
        ],
    },
    {
        "query": "leaving a stable job to go back to something I care about",
        "kind": "need",
        "expect": [("Teaching Kids Who Hate Math", "Leaving teaching for tech, and going back")],
        "also": [("From Pre-Med to Product", "Telling my parents I wasn't going to medical school")],
    },
    {
        "query": "convincing a developer to keep an old building instead of tearing it down",
        "kind": "need",
        "expect": [("Fixing Old Buildings", "Persuading developers to preserve, not demolish")],
    },
    {
        "query": "nobody uses the model I built",
        "kind": "need",
        "expect": [("The Accidental Data Scientist", "Building a model nobody used, then fixing it")],
    },
    {
        "query": "making money as a musician",
        "kind": "need",
        "expect": [("Concerts in Empty Rooms", "Making a living as a freelance musician and teacher")],
    },
    {
        "query": "running an emergency drill people actually take seriously",
        "kind": "need",
        "expect": [("Running Toward the Fire", "Redesigning campus fire drills so people pay attention")],
    },
    # Vaguer, conversational needs.
    {
        "query": "I'm a junior and I feel behind",
        "kind": "vague",
        "expect": [
            ("Lab Notebooks and Late Buses", "Planning research around experiments that fail"),
            ("Lab Notebooks and Late Buses", "Getting into a research lab by cold emailing a professor"),
            ("Translating for My Parents", "Entering public health through a clinic front desk"),
            ("The Accidental Data Scientist", "Asking the question everyone else nodded through"),
            ("From Pre-Med to Product", "Telling my parents I wasn't going to medical school"),
        ],
    },
    {
        "query": "I don't really know what I want to do after graduation",
        "kind": "vague",
        "expect": [
            ("From Pre-Med to Product", "Telling my parents I wasn't going to medical school"),
            ("Translating for My Parents", "Entering public health through a clinic front desk"),
            ("Teaching Kids Who Hate Math", "Leaving teaching for tech, and going back"),
            ("The Accidental Data Scientist", "Using a physics degree to audit messy data"),
            ("Weather Is a Business", "Going from atmospheric science to data pipelines"),
        ],
    },
    {
        "query": "everyone in my lab seems smarter than me",
        "kind": "vague",
        # It says where (a lab), so answering is fair too.
        "ask": "may",
        "expect": [
            ("Lab Notebooks and Late Buses", "Presenting my first research poster"),
            ("The Accidental Data Scientist", "Asking the question everyone else nodded through"),
        ],
    },
    {
        "query": "I'm scared I picked the wrong major",
        "kind": "vague",
        "expect": [
            ("From Pre-Med to Product", "Telling my parents I wasn't going to medical school"),
            ("The Accidental Data Scientist", "Using a physics degree to audit messy data"),
            ("Weather Is a Business", "Going from atmospheric science to data pipelines"),
            ("Translating for My Parents", "Entering public health through a clinic front desk"),
        ],
    },
    {
        "query": "how do I get people to take me seriously when I'm the youngest in the room",
        "kind": "vague",
        "expect": [
            ("Arguing for a Living", "Earning trust from public defender clients"),
            ("Designing for the Back Office", "Getting engineers to prioritize design work"),
            ("Lab Notebooks and Late Buses", "Presenting my first research poster"),
            ("The Accidental Data Scientist", "Asking the question everyone else nodded through"),
            ("From Pre-Med to Product", "Using clinical experience in health software"),
        ],
    },
    {
        "query": "I feel like I'm not good enough to be here",
        "kind": "vague",
        "expect": [
            ("Lab Notebooks and Late Buses", "Presenting my first research poster"),
            ("Concerts in Empty Rooms", "Performing with stage fright that never went away"),
            ("The Accidental Data Scientist", "Asking the question everyone else nodded through"),
            ("Coaching the Bench", "Developing bench players as an assistant coach"),
        ],
    },
    {
        "query": "I'm tired all the time and not sure it's worth it",
        "kind": "vague",
        "expect": [
            ("Shipping Code Nobody Notices", "Fixing an on-call rotation that was wearing me out"),
            ("The Night Shift Knows", "Adjusting to sleeping by day on night shift"),
            ("Teaching Kids Who Hate Math", "Leaving teaching for tech, and going back"),
        ],
    },
    # Keywords.
    {
        "query": "SQL",
        "kind": "keyword",
        "expect": [("From Pre-Med to Product", "Teaching myself just enough SQL to answer my own questions")],
    },
    {
        "query": "urban farming",
        "kind": "keyword",
        "expect": [
            ("Growing Food in the City", "Turning a lead-contaminated vacant lot into a farm"),
            ("Growing Food in the City", "Choosing crops by what sells, not what people like"),
            ("Growing Food in the City", "Opening an urban farm to its neighbors"),
        ],
    },
    {
        "query": "fundraising donors",
        "kind": "keyword",
        "expect": [("Money for Nonprofits", "Raising money with stories instead of reports")],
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
            ("The Quiet Founder", "Starting a second company after a failure"),
            ("The Quiet Founder", "Pitching investors as an introvert"),
        ],
    },
    {
        "query": "forecasting weather",
        "kind": "variant",
        "expect": [
            ("Weather Is a Business", "Selling forecasts to unexpected customers"),
            ("Weather Is a Business", "Communicating forecast probabilities to the public"),
        ],
    },
    {
        "query": "suppliers shortages",
        "kind": "variant",
        "expect": [("Supply Chains Are People", "Building supplier relationships before a shortage")],
    },
    # Nothing in the samples answers these.
    {"query": "deep sea diving certification", "kind": "none", "expect": []},
    {"query": "help me with my tax return", "kind": "none", "expect": []},
    {"query": "baking sourdough bread", "kind": "none", "expect": []},
]

# Vague life-stage needs, must-pass on every shelf (vague.py).
CASES += VAGUE
