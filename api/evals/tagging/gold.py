"""The gold catalogue: every sample chapter tagged by hand, each tag with the sentence that shows it.

One line per chapter: C(book, chapter, moment=..., world=..., takeaway=..., stage=..., ok=..., specifics=...).
- A tag written "burnout@1" is required, and sentence 1 is its evidence. The model must find it (recall).
- `ok` lists tags that are fair too ("facet:tag"). The model may give them without losing precision, but
  needn't. A tag that is neither required nor ok counts against precision.
- `specifics` must each be found word for word in the chapter; the model should find most of them.
- `check` marks a call a human should look at before these numbers are trusted.

Needs are free text and aren't scored against gold; the eval checks their evidence and prints them to read.
Widened once, after the first full run, where rereading the chapter showed the model's call was fair and the
gold set had missed it (each a second, close tag): 5.4, 8.1, 13.3 moments, 11.2, 17.2 failure-and-recovery,
13.2 fixing-a-broken-system, 16.3 getting-buy-in (taking it to the board), 18.2 and 19.2 decision-story,
and stage first-years-working on 9.2 and 10.2 ("my first month at the company", "my first week at the office"). Nothing required was removed.

Sentence numbers follow `trove.discovery.tagging.sentences` (Night Shift ch2 and ch3 keep "a.m." whole).
"""

from dataclasses import dataclass, field

BOOKS = [
    "The Night Shift Knows",
    "Shipping Code Nobody Notices",
    "Lab Notebooks and Late Buses",
    "Small Town, Big Contracts",
    "Translating for My Parents",
    "The Quiet Founder",
    "Teaching Kids Who Hate Math",
    "Concerts in Empty Rooms",
    "Supply Chains Are People",
    "From Pre-Med to Product",
    "Arguing for a Living",
    "Weather Is a Business",
    "The Second Language Classroom",
    "Designing for the Back Office",
    "Running Toward the Fire",
    "Coaching the Bench",
    "Money for Nonprofits",
    "The Accidental Data Scientist",
    "Growing Food in the City",
    "Fixing Old Buildings",
]


@dataclass
class Gold:
    book: int
    chapter: int
    required: dict[str, dict[str, list[int]]]
    ok: dict[str, set[str]]
    specifics: list[str]
    check: str = ""
    extra: dict = field(default_factory=dict)

    def allowed(self, facet: str) -> set[str]:
        return set(self.required[facet]) | self.ok.get(facet, set())


def _parse(spec: str) -> dict[str, list[int]]:
    tags = {}
    for item in spec.split():
        tag, _, numbers = item.partition("@")
        tags[tag] = [int(n) for n in numbers.split(",")] if numbers else []
    return tags


def C(book, chapter, *, moment, world, takeaway, stage="", ok="", specifics=(), check=""):
    allowed: dict[str, set[str]] = {}
    for item in ok.split():
        facet, _, tag = item.partition(":")
        allowed.setdefault(facet, set()).add(tag)
    return Gold(
        book=book,
        chapter=chapter,
        required={
            "moment": _parse(moment),
            "world": _parse(world),
            "takeaway": _parse(takeaway),
            "stage": _parse(stage),
        },
        ok=allowed,
        specifics=list(specifics),
        check=check,
    )


GOLD = [
    # The Night Shift Knows
    C(
        0,
        1,
        moment="fixing-a-broken-system@5",
        world="healthcare@2",
        takeaway="how-to@5",
        ok="takeaway:insider-view stage:first-years-working moment:first-job moment:handling-a-crisis",
        specifics=["near miss"],
    ),
    C(
        0,
        2,
        moment="learning-the-unwritten-rules@2,3,4",
        world="healthcare@1",
        takeaway="insider-view@2",
        ok="takeaway:how-to moment:first-job",
        specifics=["bed board", "charge nurse"],
    ),
    C(
        0,
        3,
        moment="burnout@1",
        world="healthcare@1",
        takeaway="how-to@3",
        ok="takeaway:recovery takeaway:a-skill moment:failure-and-recovery",
    ),
    # Shipping Code Nobody Notices
    C(
        1,
        1,
        moment="handling-a-crisis@1",
        world="software@3",
        takeaway="a-skill@3",
        ok="takeaway:how-to takeaway:insider-view takeaway:perspective moment:learning-a-skill",
        specifics=["dashboards", "config file"],
    ),
    C(
        1,
        2,
        moment="saying-no@2",
        world="software@1",
        takeaway="how-to@3",
        ok="moment:getting-buy-in moment:conflict-at-work moment:fixing-a-broken-system takeaway:decision-story",
        specifics=["billing service", "tests"],
    ),
    C(
        1,
        3,
        moment="burnout@1",
        world="software@3",
        takeaway="how-to@3",
        ok="moment:getting-buy-in moment:fixing-a-broken-system takeaway:recovery stage:first-years-working",
        specifics=["alerts"],
    ),
    # Lab Notebooks and Late Buses
    C(
        2,
        1,
        moment="getting-into-research@5",
        world="research-lab@5",
        takeaway="how-to@3",
        stage="early-college@1",
        ok="moment:first-job-search moment:finding-a-mentor world:science takeaway:decision-story",
        specifics=["cold email"],
    ),
    C(
        2,
        2,
        moment="being-behind@1",
        world="research-lab@1",
        takeaway="how-to@3",
        ok="moment:getting-into-research moment:finding-a-mentor moment:failure-and-recovery world:science "
        "stage:early-college",
    ),
    C(
        2,
        3,
        moment="nerves-and-pressure@2 imposter-feelings@1",
        world="research-lab@1",
        takeaway="how-to@4",
        ok="takeaway:recovery takeaway:perspective world:science moment:getting-into-research",
        specifics=["poster session"],
    ),
    # Small Town, Big Contracts
    C(
        3,
        1,
        moment="rejection@4",
        world="construction-and-buildings@1",
        takeaway="insider-view@2",
        ok="moment:family-responsibilities moment:first-job moment:money-decisions moment:learning-the-unwritten-rules "
        "world:business takeaway:how-to",
        specifics=["addendum", "bonding"],
        check="Is this chapter about a rejection, or about learning how public bids work?",
    ),
    C(
        3,
        2,
        moment="family-responsibilities@1 conflict-at-work@1",
        world="construction-and-buildings@1",
        takeaway="how-to@3",
        ok="world:business takeaway:decision-story moment:saying-no",
    ),
    C(
        3,
        3,
        moment="first-job@2",
        world="construction-and-buildings@2",
        takeaway="how-to@5",
        ok="moment:learning-what-people-need moment:learning-the-unwritten-rules moment:earning-trust world:engineering "
        "takeaway:perspective takeaway:insider-view stage:first-years-working",
        specifics=["framing foreman"],
    ),
    # Translating for My Parents
    C(
        4,
        1,
        moment="family-responsibilities@1 language-and-belonging@1",
        world="healthcare@1",
        takeaway="insider-view@4",
        ok="takeaway:perspective stage:before-college moment:first-in-family",
        check="Stage before-college rests on the title's 'twelve'; the chapter itself may not say when.",
    ),
    C(
        4,
        2,
        moment="fixing-a-broken-system@4",
        world="policy-and-government@4",
        takeaway="insider-view@4",
        ok="moment:learning-what-people-need moment:first-job-search moment:family-responsibilities "
        "takeaway:perspective",
        specifics=["benefits renewal", "policy internship"],
    ),
    C(
        4,
        3,
        moment="first-job-search@2,4",
        world="healthcare@2",
        takeaway="perspective@1",
        ok="moment:switching-fields moment:applying-to-grad-school moment:finding-a-mentor moment:choosing-a-major "
        "takeaway:how-to takeaway:decision-story world:policy-and-government",
        specifics=["public health", "master's degree"],
    ),
    # The Quiet Founder
    C(
        5,
        1,
        moment="getting-buy-in@1",
        world="startups@1",
        takeaway="how-to@3",
        ok="moment:nerves-and-pressure moment:starting-something world:business",
    ),
    C(
        5,
        2,
        moment="leading-a-team@1,3",
        world="startups@1",
        takeaway="how-to@3",
        ok="world:business takeaway:decision-story moment:conflict-at-work",
    ),
    C(
        5,
        3,
        moment="failure-and-recovery@1",
        world="startups@1",
        takeaway="decision-story@2",
        ok="moment:money-decisions moment:leading-a-team takeaway:recovery takeaway:how-to world:business",
    ),
    C(
        5,
        4,
        moment="starting-something@1",
        world="startups@1",
        takeaway="how-to@2",
        ok="moment:learning-what-people-need moment:coming-back moment:failure-and-recovery takeaway:recovery takeaway:perspective world:business",
    ),
    # Teaching Kids Who Hate Math
    C(
        6,
        1,
        moment="teaching-and-explaining@1",
        world="education@1",
        takeaway="how-to@1,3",
        ok="moment:learning-what-people-need takeaway:perspective",
        specifics=["syllabus", "puzzle"],
    ),
    C(
        6,
        2,
        moment="teaching-and-explaining@3",
        world="education@1",
        takeaway="how-to@3",
        ok="moment:learning-what-people-need takeaway:perspective",
        specifics=["fraction"],
    ),
    C(
        6,
        3,
        moment="coming-back@5 leaving-a-path@1",
        world="education@5",
        takeaway="decision-story@5",
        ok="moment:burnout moment:choosing-between-offers moment:switching-fields world:software world:business "
        "takeaway:perspective",
        specifics=["algebra", "tech job"],
    ),
    # Concerts in Empty Rooms
    C(
        7,
        1,
        moment="learning-a-skill@4",
        world="arts-and-music@1",
        takeaway="how-to@4",
        ok="moment:finding-a-mentor moment:nerves-and-pressure takeaway:a-skill",
        specifics=["practice room", "audition"],
    ),
    C(
        7,
        2,
        moment="nerves-and-pressure@1",
        world="arts-and-music@1",
        takeaway="perspective@6",
        ok="takeaway:recovery takeaway:how-to",
        specifics=["recital"],
    ),
    C(
        7,
        3,
        moment="money-decisions@4",
        world="arts-and-music@1",
        takeaway="insider-view@1",
        ok="moment:saying-no moment:negotiating takeaway:how-to takeaway:decision-story",
        specifics=["weddings", "church services", "spreadsheet"],
    ),
    # Supply Chains Are People
    C(
        8,
        1,
        moment="handling-a-crisis@2 fixing-a-broken-system@5",
        world="manufacturing-and-supply-chain@1",
        takeaway="how-to@5",
        ok="moment:first-job takeaway:insider-view takeaway:perspective",
        specifics=["spreadsheet", "shared drive"],
    ),
    C(
        8,
        2,
        moment="earning-trust@2,4",
        world="manufacturing-and-supply-chain@1",
        takeaway="how-to@2",
        ok="moment:handling-a-crisis moment:negotiating takeaway:insider-view",
        specifics=["shortage", "allocation"],
    ),
    C(
        8,
        3,
        moment="fixing-a-broken-system@4",
        world="manufacturing-and-supply-chain@1",
        takeaway="perspective@4",
        ok="moment:learning-the-unwritten-rules moment:learning-what-people-need takeaway:insider-view world:data",
        specifics=["demand forecast"],
        check="Is this fixing a system, or learning that the forecast was never the real plan?",
    ),
    # From Pre-Med to Product
    C(
        9,
        1,
        moment="leaving-a-path@1 telling-family@1",
        world="medicine@1",
        takeaway="decision-story@1",
        ok="moment:switching-fields moment:choosing-a-major world:healthcare stage:late-college",
        specifics=["medical school", "health software company"],
        check="Stage late-college: the chapter implies it but does not say a year.",
    ),
    C(
        9,
        2,
        moment="switching-fields@4",
        world="healthcare@1",
        takeaway="perspective@4",
        ok="stage:first-years-working moment:first-job moment:learning-what-people-need world:software world:design takeaway:insider-view",
    ),
    C(
        9,
        3,
        moment="learning-a-skill@2",
        world="data@2",
        takeaway="a-skill@2",
        ok="world:healthcare world:software takeaway:how-to moment:switching-fields",
        specifics=["SQL", "free tutorial"],
    ),
    # Arguing for a Living
    C(
        10,
        1,
        moment="getting-buy-in@1",
        world="law@1",
        takeaway="how-to@1",
        ok="moment:learning-a-skill moment:negotiating takeaway:a-skill",
        specifics=["brief", "prosecutor"],
        check="Persuading a judge: getting-buy-in, or is this really learning a skill?",
    ),
    C(
        10,
        2,
        moment="earning-trust@1,3",
        world="law@1",
        takeaway="how-to@3",
        ok="stage:first-years-working moment:first-job moment:learning-the-unwritten-rules takeaway:insider-view",
    ),
    C(
        10,
        3,
        moment="failure-and-recovery@1",
        world="law@1",
        takeaway="recovery@3,5",
        ok="takeaway:how-to stage:first-years-working moment:nerves-and-pressure",
        specifics=["courtroom"],
    ),
    # Weather Is a Business
    C(
        11,
        1,
        moment="learning-what-people-need@4",
        world="science@1",
        takeaway="insider-view@2",
        ok="moment:first-job world:business takeaway:how-to",
    ),
    C(
        11,
        2,
        moment="teaching-and-explaining@4",
        world="science@1",
        takeaway="how-to@4",
        ok="moment:failure-and-recovery takeaway:perspective moment:learning-what-people-need world:business",
    ),
    C(
        11,
        3,
        moment="first-job@2 learning-a-skill@3",
        world="science@1",
        takeaway="insider-view@4",
        stage="first-years-working@2",
        ok="moment:switching-fields world:data world:software takeaway:a-skill takeaway:how-to",
        specifics=["atmospheric science", "satellite images", "data pipeline"],
    ),
    # The Second Language Classroom
    C(
        12,
        1,
        moment="moving-countries@2 teaching-and-explaining@4",
        world="education@1",
        takeaway="how-to@4",
        ok="moment:language-and-belonging moment:learning-what-people-need world:medicine world:healthcare "
        "takeaway:perspective",
        specifics=["surgical technician"],
    ),
    C(
        12,
        2,
        moment="teaching-and-explaining@1,6 learning-what-people-need@2,3",
        world="education@1",
        takeaway="how-to@4",
        ok="stage:first-years-working moment:language-and-belonging",
        specifics=["verb tenses"],
    ),
    C(
        12,
        3,
        moment="starting-something@1 building-community@3",
        world="nonprofit@2",
        takeaway="how-to@3",
        ok="moment:rejection moment:getting-buy-in world:education",
        specifics=["grant", "church basement", "volunteers"],
    ),
    # Designing for the Back Office
    C(
        13,
        1,
        moment="learning-what-people-need@1",
        world="design@1",
        takeaway="how-to@1",
        ok="takeaway:insider-view world:software",
        specifics=["insurance office"],
    ),
    C(
        13,
        2,
        moment="getting-buy-in@3",
        world="design@5",
        takeaway="how-to@2,4",
        ok="moment:fixing-a-broken-system world:software moment:learning-what-people-need",
    ),
    C(
        13,
        3,
        moment="getting-buy-in@2,4",
        world="design@1",
        takeaway="how-to@5",
        ok="moment:learning-what-people-need world:software moment:teaching-and-explaining",
        specifics=["design documents"],
    ),
    # Running Toward the Fire
    C(
        14,
        1,
        moment="fixing-a-broken-system@2",
        world="public-safety@1",
        takeaway="how-to@2",
        ok="moment:handling-a-crisis world:campus-life takeaway:insider-view",
        specifics=["tabletop exercise", "phone tree"],
    ),
    C(
        14,
        2,
        moment="fixing-a-broken-system@2",
        world="public-safety@1",
        takeaway="how-to@2",
        ok="moment:teaching-and-explaining world:campus-life",
        specifics=["fire drill"],
    ),
    C(
        14,
        3,
        moment="handling-a-crisis@1",
        world="public-safety@1",
        takeaway="how-to@5",
        ok="takeaway:insider-view world:campus-life moment:nerves-and-pressure",
        specifics=["gas leak", "residence hall"],
    ),
    # Coaching the Bench
    C(
        15,
        1,
        moment="leading-a-team@3",
        world="sports@1",
        takeaway="how-to@3",
        ok="stage:first-years-working moment:first-job moment:earning-trust",
        specifics=["practice squad"],
    ),
    C(
        15,
        2,
        moment="earning-trust@2",
        world="sports@1",
        takeaway="perspective@7",
        ok="moment:saying-no moment:leading-a-team moment:conflict-at-work takeaway:how-to",
    ),
    C(
        15,
        3,
        moment="learning-a-skill@3",
        world="sports@1",
        takeaway="how-to@3",
        ok="moment:failure-and-recovery moment:getting-buy-in takeaway:a-skill",
        specifics=["footage", "donor"],
        check="The moment here is loose: learning a skill, or recovering from a bad season?",
    ),
    # Money for Nonprofits
    C(
        16,
        1,
        moment="getting-buy-in@4",
        world="nonprofit@1",
        takeaway="how-to@4",
        ok="moment:learning-what-people-need moment:rejection",
        specifics=["grant applications", "foundation"],
    ),
    C(
        16,
        2,
        moment="getting-buy-in@2,3",
        world="nonprofit@1",
        takeaway="how-to@2",
        ok="takeaway:perspective moment:teaching-and-explaining",
        specifics=["annual report", "donors"],
    ),
    C(
        16,
        3,
        moment="saying-no@4",
        world="nonprofit@1",
        takeaway="decision-story@3,4",
        ok="moment:getting-buy-in moment:money-decisions moment:conflict-at-work takeaway:how-to",
        specifics=["board", "quarterly reports"],
    ),
    # The Accidental Data Scientist
    C(
        17,
        1,
        moment="first-job@1 switching-fields@1",
        world="data@1",
        takeaway="perspective@5",
        stage="first-years-working@1",
        ok="world:science takeaway:a-skill moment:learning-a-skill",
        specifics=["sales dataset"],
    ),
    C(
        17,
        2,
        moment="learning-what-people-need@3,4",
        world="data@1",
        takeaway="perspective@3",
        ok="moment:failure-and-recovery takeaway:how-to world:business",
    ),
    C(
        17,
        3,
        moment="imposter-feelings@1",
        world="data@1",
        takeaway="how-to@4",
        stage="first-years-working@1",
        ok="world:business takeaway:perspective",
        check="World data is inferred from the book; this chapter barely names its field.",
    ),
    # Growing Food in the City
    C(
        18,
        1,
        moment="starting-something@1",
        world="food-and-farming@3",
        takeaway="how-to@1",
        ok="moment:building-community moment:learning-a-skill takeaway:insider-view world:environment",
        specifics=["soil sample", "lead", "raised beds"],
    ),
    C(
        18,
        2,
        moment="money-decisions@4,5 learning-what-people-need@5",
        world="food-and-farming@1",
        takeaway="perspective@5",
        ok="takeaway:decision-story takeaway:how-to takeaway:insider-view",
        specifics=["tomatoes", "salad greens", "lettuce"],
    ),
    C(
        18,
        3,
        moment="building-community@5",
        world="food-and-farming@1",
        takeaway="perspective@6",
        ok="moment:earning-trust takeaway:how-to",
        specifics=["fence", "bench", "gate"],
    ),
    # Fixing Old Buildings
    C(
        19,
        1,
        moment="learning-a-skill@3",
        world="construction-and-buildings@1",
        takeaway="a-skill@3",
        ok="takeaway:how-to takeaway:insider-view world:arts-and-music",
        specifics=["wallpaper", "plaster", "magnifier"],
        check="The moment is thin: reading a building is a skill, but is it a moment?",
    ),
    C(
        19,
        2,
        moment="negotiating@3",
        world="construction-and-buildings@1",
        takeaway="how-to@3",
        ok="takeaway:decision-story takeaway:perspective moment:getting-buy-in moment:conflict-at-work world:public-safety",
        specifics=["fire inspector", "sprinkler line", "fire-rated door"],
    ),
    C(
        19,
        3,
        moment="getting-buy-in@1,2",
        world="construction-and-buildings@1",
        takeaway="how-to@2",
        ok="moment:money-decisions world:business world:policy-and-government",
        specifics=["tax credits", "warehouse", "cornices"],
    ),
]
