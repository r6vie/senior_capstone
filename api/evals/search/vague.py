"""Vague life-stage needs: the searches a member types when they don't yet know what they're looking for.

Josef, 2026-12-08: "don't accept any low quality gaps". A member who types one of these must get a genuinely useful
book, chosen honestly, not nothing. Each case is must-pass and `first` on every shelf: the Librarian's pick (after
its one question, answered with the first choice, when it asks) must be one of the expected chapters.

`expect` names chapters from the 20 sample books, which are on every shelf, and from the alumni fixture, which
the sample shelf doesn't have; a title not on the shelf simply never matches. Each listed chapter is one whose
author lived that situation, by its own text: chosen by reading the chapters, not by what they might suggest.
"""

# Leaving one path for another after school.
_AFTER_SCHOOL = [
    ("From Pre-Med to Product", "Telling my parents"),
    ("Translating for My Parents", "Getting into public health from the side door"),
    ("The Accidental Data Scientist", "Physics trains you for messy data"),
    ("Weather Is a Business", "Coding your way into meteorology"),
    ("Not Going to Medical School", "Telling my parents no"),
    ("Not Going to Medical School", "Teaching myself data science"),
    ("The Paperwork That Keeps Patients Safe", "Falling into regulatory affairs"),
    ("The Chemistry of Paint", "Industry instead of a postdoc"),
    ("Case Interviews and Honey Jars", "Breaking into consulting from Case"),
    ("From the Army to the Hospital Basement", "ROTC and a commission"),
    ("The Insole That Taught Me Engineering", "Leaving premed in my second year"),
    # Added after reading the picks a run made: a choice right after a PhD, and the first months after a degree.
    ("Hydrogen, Slowly", "Choosing a national lab over a startup"),
    ("Opening My Own Practice", "Dental school was the easy part"),
]
# Changing course once working.
_CHANGING_COURSE = [
    ("Teaching Kids Who Hate Math", "Leaving teaching, and coming back"),
    ("From Pre-Med to Product", "Telling my parents"),
    ("Translating for My Parents", "Getting into public health from the side door"),
    ("The Quiet Founder", "Starting again"),
    ("Leaving a Good Job for a Bad Idea", "Six good years at Progressive"),
    ("From Big Tech to a High School Classroom", "Why I left to teach"),
    ("From the Army to the Hospital Basement", "Leaving the Army for hospital operations"),
    ("Counting What Matters", "Running the books for a food bank"),
    ("Managing People You Have Never Met", "Why I went back for an MBA"),
    ("Physics, Probability and Rock Walls", "Physics to quantitative trading"),
    ("Not Going to Medical School", "Teaching myself data science"),
    # Changing fields mid-degree, against what the family expected.
    ("The Insole That Taught Me Engineering", "Leaving premed in my second year"),
]
# Thinking of leaving a job: changing course, the busy season that decided it, and a filler mentor's associate who
# wanted to quit.
_LEAVING = [
    *_CHANGING_COURSE,
    ("Counting What Matters", "Busy season at EY"),
    ("Corporate Lawyer", "Mentoring the Associate Who Wanted to Quit"),
]
_GRAD_SCHOOL = [
    ("Translating for My Parents", "Getting into public health from the side door"),
    ("Lab Notebooks and Late Buses", "Failing experiments on schedule"),
    ("Lab Notebooks and Late Buses", "The cold email that worked"),
    ("The Accidental Data Scientist", "Physics trains you for messy data"),
    ("Hydrogen, Slowly", "Choosing a national lab over a startup"),
    ("The Chemistry of Paint", "Industry instead of a postdoc"),
    ("Lassi Between Lab Shifts", "Electrodes, hydrogen and a stubborn PhD"),
    ("Robots in the Operating Room", "A robotics PhD that started with a toy arm"),
    ("The Chemistry of Paint", "Defending a thesis in a second language"),
    # Medical school is graduate school too: applying, or deciding not to.
    ("Residency, Rounds and the Long Middle", "Applying to medical school twice"),
    ("Not Going to Medical School", "Telling my parents no"),
    ("From Pre-Med to Product", "Telling my parents"),
    ("Managing People You Have Never Met", "Why I went back for an MBA"),
    ("The Paperwork That Keeps Patients Safe", "Falling into regulatory affairs"),
]
_FIRST_JOB = [
    ("The Accidental Data Scientist", "Physics trains you for messy data"),
    ("The Accidental Data Scientist", "Asking the dumb question"),
    ("Weather Is a Business", "Coding your way into meteorology"),
    ("Supply Chains Are People", "The spreadsheet that ran a factory"),
    ("Coaching the Bench", "The players who don't start"),
    ("Arguing for a Living", "Losing and going back the next day"),
    ("Opening My Own Practice", "Dental school was the easy part"),
    ("Case Interviews and Honey Jars", "What the first year of consulting is really like"),
    ("Counting What Matters", "Busy season at EY"),
    ("Residency, Rounds and the Long Middle", "The intern year"),
    ("Leaving a Good Job for a Bad Idea", "Six good years at Progressive"),
    # The first month at a new company, unsure what they had to offer.
    ("From Pre-Med to Product", "Clinical knowledge is a skill"),
    # A filler book on the large shelf (filler.py): a first year in a new job, nervous.
    ("Airline Pilot", "The Right Seat"),
]
# The shelf has little on this: building a community where you are is the nearest a sample book comes.
_NEW_CITY = [
    ("Growing Food in the City", "Community before customers"),
    ("Streets Are for People", "Growing up in São Paulo traffic"),
    ("From Big Tech to a High School Classroom", "Cricket in a parking lot"),
    ("Leaving a Good Job for a Bad Idea", "Pickup soccer on Sundays"),
    ("The Chemistry of Paint", "Defending a thesis in a second language"),
    ("Physics, Probability and Rock Walls", "A year in Kyoto"),
    # Filler books: friends made through a dance class, and a community found abroad through a theatre group.
    ("Chemistry Teacher, Shaker Heights High School", "Counting Beats on Saturday Night"),
    ("ESL Teacher Abroad", "Lines and Lights"),
]
_STUCK = [
    ("Teaching Kids Who Hate Math", "Leaving teaching, and coming back"),
    ("Leaving a Good Job for a Bad Idea", "Six good years at Progressive"),
    ("From Big Tech to a High School Classroom", "Why I left to teach"),
    ("Concerts in Empty Rooms", "Practicing less, better"),
    ("Lab Notebooks and Late Buses", "Failing experiments on schedule"),
    ("The Quiet Founder", "Starting again"),
    ("Translating for My Parents", "Getting into public health from the side door"),
    ("From Pre-Med to Product", "Telling my parents"),
    ("Not Going to Medical School", "Teaching myself data science"),
]
_MED_SCHOOL = [
    ("From Pre-Med to Product", "Telling my parents"),
    ("From Pre-Med to Product", "Clinical knowledge is a skill"),
    ("Not Going to Medical School", "Telling my parents no"),
    ("The Insole That Taught Me Engineering", "Leaving premed in my second year"),
    ("Residency, Rounds and the Long Middle", "Applying to medical school twice"),
    ("Translating for My Parents", "Getting into public health from the side door"),
]


def _vague(query: str, expect: list) -> dict:
    return {"query": query, "kind": "vague", "ask": "may", "must": True, "first": True, "expect": expect}


CASES: list[dict] = [
    _vague("what I want to do after graduation", _AFTER_SCHOOL + _CHANGING_COURSE),
    _vague("I'm graduating soon and have no plan", _AFTER_SCHOOL + _CHANGING_COURSE),
    _vague("I'm lost about my career", _CHANGING_COURSE + _AFTER_SCHOOL),
    _vague("should I switch careers", _CHANGING_COURSE),
    _vague("thinking about leaving my job", _LEAVING),
    _vague("should I do grad school", _GRAD_SCHOOL),
    _vague("is a PhD worth it", _GRAD_SCHOOL),
    _vague("starting my first job and nervous", _FIRST_JOB),
    _vague("how do I make friends in a new city", _NEW_CITY),
    _vague("I just moved and don't know anyone", _NEW_CITY),
    _vague("I feel stuck", _STUCK),
    _vague("I don't know if I should go to med school", _MED_SCHOOL),
    _vague("my parents want me to be a doctor", _MED_SCHOOL),
    _vague(
        "I hate my major", [*_AFTER_SCHOOL, ("Sound You Do Not Notice", "A double major nobody recommended")]
    ),
]
