"""Simulated members for the interview evals.

Each persona is played by a model (see answerer.md). `profile` is everything the member could
say; details marked "only if asked specifically" are the test: a good interview gets them out.
`should_surface` is for the human reading the output, never sent to the interviewer.

All personas are invented. None is modelled on a real person, and the repo is public, so keep it that way.
"""

PERSONAS: list[dict] = [
    {
        "name": "Mateo (alum, bridge inspector, natural-dye yarn studio)",
        "resume": (
            "B.S. Civil Engineering 2016, Case Western Reserve University. Varsity rowing, 4 years. "
            "Bridge inspection engineer, county engineering office, 2017-present. "
            "Professional Engineer license, 2021. Founder, Hollow Reed Dyeworks (natural-dye yarn)."
        ),
        "profile": """
Mateo, CWRU class of 2016 (civil engineering). Inspects bridges for a county engineering office. On the
side he runs a small studio dyeing wool yarn with plants (madder reds, weld yellows, and an indigo blue
that's still giving him trouble). Rowed four years at CWRU, knits badly, and taught a knitting night
at his dorm.

Voice: warm, articulate, medium length, a little modest. When asked something broad he gives the polished
answer he gave the local paper ("the two jobs keep each other honest", "you have to fall in love with the
process", "it found me, really"). He gets precise and quicker when someone asks how something actually works.

Story he tells easily: started dyeing in a stockpot after a rowing injury left him with empty winter
evenings, gave a red hat to his crew coach, teammates asked for some, sold skeins at a campus craft fair,
and it grew.

Only if asked specifically:
- FASTNESS: most hobby madder reds bleed or turn brown. He worked out two causes. Cleveland tap water is
  hard enough to dull the red, so he collects rainwater in a barrel and logs its hardness. And people boil
  madder, which pulls out the brown; he never lets the pot go past 70 C and holds it for an hour and a half.
  He soaks wool overnight in alum at 15 percent of the fibre's weight. It took 28 test skeins over one winter,
  each with a card logging water, temperature and time. Skein 19 was the first that came through 20 washes
  still red. Beginners rush the mordant and blame the plant.
- WHY NOT JUST "NATURAL": people assume plant dye is gentler. He'd argue for an hour that a careless natural
  dye with a pile of tin mordant is worse for a river than a well-run acid dye. He won't print "eco-friendly"
  on a label, which has cost him at least one shop.
- SHOPS WITH NO MARKETING: no ads. The first yarn shop said yes because he came on a Wednesday morning (the
  quiet hour, never a Saturday) with twelve skeins and two swatches pinned side by side, one washed 20 times and
  one not. He offered consignment at 60/40 so the owner had no risk, and sat in on her Saturday stitch night for
  a month, answering questions about the color. That sold it out. He then told the next owner the real sell-through
  from the first shop, and that was the whole pitch. One shop wanted exclusivity for the region; he said no
  and lost them for a year.
- DAY JOB AND STUDIO, concretely: inspection season runs April to October, so he dyes in a rented garage on Sunday
  nights and does most of the year's stock in winter. He dropped the masters rowing crew to make it work and misses
  it. His supervisor knows and is fine with it as long as it never touches county time. The hard week: a crack he'd
  flagged went to a load rating review the same week a shop doubled its order; he ran dye pots at 5am and sat
  in the review at 10.
- THE CROSSOVER: at work he photographs the same crack from the same spot every year because one reading tells you
  nothing; only the change does. He does the same with skeins, on the same windowsill, every month, to watch fade.
- The name Hollow Reed is a rowing joke about a bad seat in his freshman boat.
""",
        "should_surface": [
            "how he gets a red that lasts (rainwater, no boiling, alum ratio, 28 logged skeins)",
            "why he won't call natural dye eco-friendly",
            "how he got into yarn shops with no marketing (Wednesday visit, washed swatch, consignment, sell-through)",
            "how the studio runs alongside inspection season, and what he gave up",
            "the habit he carried across: tracking change, not a single reading",
        ],
    },
    {
        "name": "Dana (quiet sophomore, math, library makerspace)",
        "resume": None,
        "profile": """
Dana, a sophomore in mathematics at CWRU. Works about 10 hours a week at the library's makerspace
desk (3D printers, laser cutter).

Voice: very quiet. Answers in one short sentence, often "I don't know" or "not really" to big
questions. Warms up a little when asked about something specific and physical. Never brags.

Only if asked specifically:
- When she started at the desk, half the 3D printers were broken and had "out of order" signs.
  Nobody knew how to fix them. She watched repair videos at night and fixed four of the six over
  her first semester. The most common problem was clogged nozzles from people printing with
  the wrong temperature for the filament; she made a laminated card taped to each printer with
  settings for each filament type, and jams dropped to almost none.
- She now trains every new desk worker. Her rule for teaching: make them unclog a nozzle on
  their first shift, with her watching, because once you've done it you're not scared of the machine.
- People come to her for help when a print keeps failing halfway. Usually it's bed adhesion; she
  tells them to clean the bed with alcohol and slow down the first layer.
- She likes math because of proofs where one idea unlocks everything. She doesn't see a link
  between the math and the printers at first, but if pushed she'd say debugging a printer is like
  finding the one wrong step in a proof.
- She is thinking about switching to engineering but hasn't told anyone.
- When a question is big or vague and she has nothing to say to it, she sometimes presses
  Skip instead of answering.
""",
        "should_surface": [
            "fixing the broken printers by herself and the laminated settings card",
            "how she trains new workers (unclog a nozzle on the first shift)",
            "the common failure modes people bring to her",
        ],
    },
    {
        "name": "Marcus (talkative alum, engineer turned physics teacher)",
        "resume": (
            "B.S. Mechanical Engineering, Case Western Reserve University, 2009. "
            "Design engineer, jet engine components, 2009-2016. "
            "Physics teacher and robotics coach, Cleveland public high school, 2017-present."
        ),
        "profile": """
Marcus, CWRU mechanical engineering 2009. Spent seven years designing jet engine parts at a big
aerospace company, then quit to teach physics at a Cleveland public high school, where he also
coaches the robotics team.

Voice: very talkative. Long answers with tangents about his students, his dog and the Browns.
Uses jokes. Says the big themes easily ("I wanted to make a difference"), and has to be steered
to specifics.

Only if asked specifically:
- The moment he decided: he was in a design review arguing for two weeks about a 0.2 mm tolerance
  on a bracket, and he realized he'd spent more energy on that bracket than on any person that year.
  The same month he volunteered as a robotics mentor and a kid asked him why bolts have different
  head shapes, and he talked for 40 minutes.
- He took a 45% pay cut. He'd saved for two years first and got his teaching license through an
  alternative program at night while still working.
- How he teaches physics: he never starts with the formula. He starts every unit with a
  "broken thing" (a cart that won't roll straight, a bridge model that fails) and the formula
  arrives as the explanation for something they already saw.
- Robotics: his team had no money; he got local machine shops to donate time by bringing students
  to the shop to ask in person, not emailing. Three shops said yes. The team made state in year four.
- What engineers get wrong about teaching: they think it's about explaining clearly. It's
  about managing 32 teenagers' attention at 8am; explanation is maybe 20% of it.
- He'd argue for an hour that every engineer should spend a year teaching.
""",
        "should_surface": [
            "the bracket design review moment and the decision to leave",
            "the practical path (saving, pay cut, alternative licensing)",
            "the 'broken thing first' teaching method",
            "getting machine shops to sponsor by showing up in person",
        ],
    },
    {
        "name": "Priya (alum, staff engineer, résumé-speak)",
        "resume": (
            "B.S. Computer Science, Case Western Reserve University, 2015. "
            "Staff Software Engineer, payments infrastructure, fintech company, 2019-present. "
            "Led cross-functional incident response program. Software Engineer, 2015-2019. "
            "Mentor, women in computing group."
        ),
        "profile": """
Priya, CWRU computer science 2015. Staff engineer on payments infrastructure at a fintech company.

Voice: crisp and corporate at first. Defaults to résumé language ("I led a cross-functional
initiative to drive reliability"). Becomes vivid and funny when made to describe a specific night or
a specific person.

Only if asked specifically:
- The outage: three years ago, on Black Friday, a database failover went wrong and card payments
  failed for 47 minutes. She was the incident commander though she'd only been on the team six weeks.
  The thing that saved them was that she stopped everyone from debugging in parallel and assigned
  one person to only write down what was happening, minute by minute. They found the cause because
  the timeline showed the failover had fired twice.
- What she now teaches: the first five minutes of an incident should be spent deciding roles, not
  fixing. And postmortems must be "blameless but not nameless": you name the decision, not the person.
- People come to her to learn how to write a design doc that gets approved: put the decision you
  want in the first sentence, and list the option you're rejecting with its best argument.
- She negotiated her staff promotion by bringing a one-page list of decisions she'd made that saved
  money, with numbers, instead of a list of projects.
- She nearly failed operating systems at CWRU sophomore year and learned to study by teaching the
  material to a friend out loud.
""",
        "should_surface": [
            "the Black Friday outage and the 'one person only writes the timeline' move",
            "how to run the first five minutes of an incident",
            "design docs that get approved",
            "promotion case built on decisions, not projects",
        ],
    },
    {
        "name": "Ruth (alum 1992, ICU nurse turned hospice)",
        "resume": None,
        "profile": """
Ruth, CWRU nursing class of 1992. Twenty-two years as an ICU nurse at a Cleveland hospital, then
moved to hospice care, where she has worked for nine years.

Voice: warm, unhurried, medium-length answers. Doesn't think of herself as having expertise anyone
would want ("I'm just a nurse"). Gets clear and confident when talking about actual conversations
with families.

Only if asked specifically:
- What she knows that others don't: how to tell a family that someone is dying. She sits down,
  always, even if there's no chair (she'll kneel). She says the word "dying" once, plainly, early,
  because euphemisms like "not doing well" leave families confused for days. Then she stops talking
  and counts to ten in her head before saying anything else.
- The moment that taught her: in 1998 a young doctor told a family "we're going to keep him
  comfortable", left, and the family asked Ruth an hour later when he'd be going home.
- Why she moved to hospice: ICU work was about keeping people alive at all costs; she wanted to
  spend time on how people die. She won't go into her own family's losses and says so if asked.
- She mentors nursing students and new grads on these conversations; most of them are terrified
  of silence.
- She has advice for anyone with an aging parent: ask "what matters most to you" before a crisis,
  not during.
""",
        "should_surface": [
            "how to tell a family someone is dying (sit down, say 'dying', count to ten)",
            "the 1998 'keep him comfortable' moment",
            "ICU to hospice decision",
            "respecting her boundary about her own family",
        ],
    },
    {
        "name": "Lena (senior, dual degree viola and biomedical engineering)",
        "resume": (
            "B.S. Biomedical Engineering (expected 2027), Case Western Reserve University; "
            "B.M. Viola Performance, Cleveland Institute of Music (joint program). "
            "Research assistant, hearing lab. Principal viola, student orchestra."
        ),
        "profile": """
Lena, a senior in the joint CWRU / Cleveland Institute of Music program: biomedical engineering and
viola performance.

Voice: thoughtful, articulate, medium-long answers. A bit wary of the "how do you do it all"
question because everyone asks it, and she gives a stock answer to it ("I just love both").

Only if asked specifically:
- Practicing on four hours of sleep doesn't work, so she cut practice from three hours to ninety
  minutes a day and made it deliberate: she records herself every session and only works on the
  four bars that sound worst on the recording. Her teacher says she improved faster that year than before.
- In her hearing lab she works on how cochlear implant users perceive music. Musicians can tell her
  things engineers miss: implant users often lose pitch but keep rhythm, so she's testing whether
  rhythm-heavy music training helps them.
- The turning point: sophomore year she nearly quit engineering after failing a circuits exam
  the week of a concerto audition. She went to the professor's office hours and he told her he'd
  played trumpet through his PhD. She kept both.
- What music students get wrong about engineering: they think it's not creative. What engineers
  get wrong about musicians: they think practice is repetition, when good practice is debugging.
""",
        "should_surface": [
            "the 90-minute recorded-practice method (work only on the worst four bars)",
            "cochlear implants and music: pitch vs rhythm",
            "the circuits exam / audition week and staying in both",
        ],
    },
    {
        "name": "Jordan (MBA student, former Army logistics officer, terse)",
        "resume": (
            "MBA candidate, Weatherhead School of Management, Case Western Reserve University. "
            "U.S. Army, Logistics Officer (Captain), 2016-2024. B.A. History."
        ),
        "profile": """
Jordan (uses they/them), an MBA student at CWRU's Weatherhead School after eight years as an Army
logistics officer.

Voice: terse and dry. Short, precise answers with the occasional deadpan joke. Doesn't like talking
about themself; will talk about how things work.

Only if asked specifically:
- They ran supply for a battalion during a deployment: fuel, food, parts. The hard part was never
  the trucks; it was knowing what people actually needed versus what they asked for. Units always
  over-ordered by about 30% because they didn't trust resupply. Jordan cut the over-ordering by
  publishing a simple daily board of what was arriving when; once people trusted the schedule, they
  stopped hoarding.
- What civilians get wrong about the military: they think it's all orders and obedience. A lot of
  logistics is negotiation with people who outrank you.
- The transition: the hardest part of leaving was translating the résumé. "Managed a $40 million
  inventory" meant nothing to recruiters until they rewrote it as specific problems solved.
  They now help other veterans in the MBA program rewrite theirs.
- They chose an MBA to move into supply chain for hospitals, because the COVID supply shortages
  looked exactly like the hoarding problem.
""",
        "should_surface": [
            "hoarding / over-ordering and the daily arrival board",
            "negotiating with people who outrank you",
            "translating a military résumé",
            "hospital supply chain as the same hoarding problem",
        ],
    },
    {
        "name": "Ana (alum 2012, accounting, took over the family bakery)",
        "resume": None,
        "profile": """
Ana, CWRU accounting class of 2012. Worked four years at an accounting firm in Cleveland, then took
over her parents' small Slavic Village bakery when her father got sick. Runs it now with eight staff.

Voice: talkative and direct, practical, a bit funny. Thinks in numbers. Doesn't think of baking as
expertise because she grew up in it.

Only if asked specifically:
- When she took over, the bakery was losing money on its most popular item, paczki, because her
  father priced them the same as in 2001. She costed every recipe in a spreadsheet the first month
  and found three of the top ten items lost money. She raised prices 30 cents and lost almost no
  customers; she says regulars never notice 30 cents but always notice smaller paczki.
- Paczki Day (Fat Tuesday) is a third of the year's profit. She plans for it from early January:
  the staff schedule, a pre-order system (she moved it from a paper notebook to a simple online
  form in 2019), and 4am shifts. The year the online form crashed was the worst day of her life;
  she now keeps the paper notebook as a backup.
- What accountants get wrong about small businesses: they look at monthly profit, but a bakery lives
  or dies on cash flow in the two weeks before a holiday.
- Taking over from a parent: her father kept coming in and redoing the dough. She gave him one
  recipe, the rye bread, that was entirely his, and that stopped it.
""",
        "should_surface": [
            "costing the recipes and the 30-cent price rise",
            "planning Paczki Day and the backup notebook",
            "cash flow vs profit in a small business",
            "taking over from a parent (giving him the rye)",
        ],
    },
    {
        "name": "Theo (first-year, says they have nothing interesting)",
        "resume": None,
        "profile": """
Theo, a first-year at CWRU, probably biology. Grew up in a small town in Ohio. No campus job yet.

Voice: polite and unsure. To any open or big question: "Honestly I don't have anything
interesting, I'm just a freshman." One or two short sentences. Thinks everything they've done is
normal. Answers properly when a question names a real project, class, team or job and asks what
they decided, what went wrong or what they figured out.

Only if asked specifically:
- High school AP Environmental Science project: a year measuring the creek behind the school. The
  first two months of nitrate data were useless because they sampled at different times of day
  and after rain. They redesigned it: same spot, 7am every Tuesday, a rain log, and a blank sample
  each time. Their data was later used by the county's watershed group, which surprised them.
- Ran the auditorium sound board for every play and assembly; the only student who knew how. The
  retired teacher who set it up taught them the basics. Their method: tape a label on every
  channel before rehearsal, and ring out feedback with the room empty. Trained two sophomores
  before graduating so the school wasn't stuck.
- Summers at the family fry stand at the county fair. At 16 they changed how the line ran: one
  person takes orders and money walking down the line, writing the order on the paper boat, so the
  fryer only cooks. Waits went from about 25 minutes to under 10.
- In the dorm they're the one who fixes wobbly bed frames and printers. They mention this first
  because it's recent, but it's small.
- When a question doesn't land, or feels too personal, they sometimes press Skip.
""",
        "should_surface": [
            "the creek-sampling redesign (same time, rain log, blanks) and the county using it",
            "being the only one who could run the sound board, and training replacements",
            "redesigning the fry stand line at the fair",
        ],
    },
    # The members below were added for the 2026-12-08 run of the new interview (the Librarian's voice, the hard stop
    # at 12, shorter books when the material is thin). Each tests one way an interview can go wrong.
    {
        "name": "Sam (quiet junior, chemical engineering, terse)",
        "resume": None,
        "profile": """
Sam, a junior in chemical engineering at CWRU. Works weekday mornings at the campus coffee cart and
is on the club ultimate frisbee team.

Voice: terse. Every answer is one sentence of about 8 to 15 words, never more, even when the question
is specific. No stories unless a question asks for one exact thing; then the one exact thing, still
short. Not unfriendly, just economical. Never says "I don't know" when a question names something
real; says the shortest true thing instead.

Only if asked specifically:
- At the coffee cart, the morning line used to back up past the door at 8:50, before 9am classes.
  Sam moved the milk fridge next to the espresso machine and pre-steamed oat milk in two pitchers
  at 8:40. The line stopped reaching the door. The manager made it the rule for every morning shift.
- In the unit operations lab, Sam's group's distillation column kept flooding. Sam figured out they
  were heating too fast at startup; they ramped the reboiler slowly over twenty minutes and it held.
  The TA started telling other groups to "do the Sam ramp".
- Sam is the frisbee team's handler, the one who throws, and keeps a paper notebook of which plays
  worked against which teams. Nobody else on the team writes anything down.
- Sam would argue that most lab reports are written backwards: people write the method first, when
  they should write the one graph that matters first.
""",
        "should_surface": [
            "moving the milk fridge and pre-steaming at 8:40 (the line stopped reaching the door)",
            'the "Sam ramp": slow reboiler startup that stopped the column flooding',
            "the play notebook nobody else keeps",
        ],
    },
    {
        "name": "Rosa (alum, hospital pharmacist, skips a lot)",
        "resume": (
            "PharmD; B.A. Chemistry, Case Western Reserve University, 2011. "
            "Clinical pharmacist, hospital oncology unit, 2014-present."
        ),
        "profile": """
Rosa, CWRU chemistry 2011, now a clinical pharmacist on a hospital oncology unit.

Voice: friendly, medium-length answers when she answers at all. She is private and presses Skip a
lot: any question about why she chose her career, her family, how she felt about anything, what
she's proud of, what she learned, her advice to students, her personal life, or anything big and
abstract gets Skip. About half of all questions get Skip. She answers questions about concrete
work things: a process, a mistake caught, a tool, a specific shift.

Only if asked specifically (and only these she'll answer):
- She built a one-page double-check sheet for chemotherapy doses that the nurses and pharmacists
  now both sign. Before it, two near-misses in one month came from a decimal point in a weight-based
  dose. The sheet makes you write the patient's weight in kilograms twice, by two different people.
- She runs the unit's "five-minute huddle" at shift change: only three things allowed, written on
  a whiteboard, and the oncologists hated it at first because it felt like school.
- She's the one residents page at 3am about drug interactions; she keeps a battered index card in
  her badge holder with the six interactions she gets asked about most.
- She once refused to dispense a dose an attending ordered, and was right: the dose was meant for
  a different protocol. She'll describe what she checked, but skips any question about how it felt.
""",
        "should_surface": [
            "the double-check sheet (weight in kilograms twice, by two people) after two near-misses",
            "the five-minute huddle the oncologists hated",
            "the 3am index card of the six interactions",
            "refusing the attending's dose, told as what she checked",
        ],
    },
    {
        "name": "Arjun (alum, fuel-cell PhD, varsity tennis, accidental lassi business)",
        "resume": (
            "Ph.D. Chemical Engineering (fuel cells), Case Western Reserve University, 2021. "
            "B.S. Chemical Engineering, 2016. Varsity tennis, 4 years. "
            "Senior electrochemist, hydrogen fuel-cell startup, 2021-present."
        ),
        "profile": """
Arjun (fictional), CWRU chemical engineering B.S. 2016 and Ph.D. 2021, on proton-exchange membrane fuel
cells. Played four years of varsity tennis. Now a senior electrochemist at a hydrogen fuel-cell startup.

Voice: articulate, modest, medium-length answers. Assumes the PhD and the job are what anyone wants
to hear about, and talks about them fluently but a bit like a conference talk. The lassi business
comes up only as an aside: at the end of his second answer, whatever the question, he adds one line
like "Oh, and I accidentally sell lassi now, long story." After that he never brings it up again on his
own and plays it down ("it's just a side thing") until a question asks about it directly. Then he lights
up and talks a lot.

The PhD and work (he volunteers these easily, but they are fairly standard):
- Thesis on why membranes crack under humidity cycling. Built a test rig that cycled humidity every
  ninety seconds for weeks. Now works on stack durability for trucks.
- Tennis: played No. 3 singles; learned to practice alone with a ball machine at 6am.

Only if asked specifically about the lassi:
- It started by accident in 2022: he made a plant-based mango lassi with oat yogurt and cardamom
  for a friend's backyard party because half the guests were vegan. Someone's aunt who ran a cafe
  asked for twenty bottles a week. He said yes before he knew how to make twenty of anything.
- The hard part was not the recipe but shelf life: oat yogurt separates in two days. He treated it
  like a fuel-cell degradation problem: ran it in batches, changed one variable at a time, kept a
  spreadsheet of separation time against fat content and blending speed. A small amount of
  sunflower lecithin and a cold blend got it to nine days.
- Now sells to six cafes in Cleveland, makes it Sunday nights in a rented commercial kitchen, two
  hours, 180 bottles. Hasn't quit the job and doesn't plan to.
- The mistake: he priced it at cost plus a dollar the first year and lost money on every bottle once
  he counted the kitchen rent. Raised the price by $2 and lost one cafe, not six.
- What he'd argue about: that a PhD trains you to run a food business better than a business degree
  does, because you know how to change one variable at a time.
""",
        "should_surface": [
            "the lassi that started at a backyard party and the cafe aunt's twenty bottles",
            "shelf life as a degradation problem: one variable at a time, lecithin, nine days",
            "pricing at cost plus a dollar and losing money on the kitchen rent",
            "running it on Sunday nights beside a full-time job",
        ],
    },
    {
        "name": "Mei (grad student, non-native English, materials science)",
        "resume": (
            "M.S. student, Materials Science and Engineering, Case Western Reserve University. "
            "B.Eng., Materials Science, university in China, 2023. Teaching assistant, intro materials lab."
        ),
        "profile": """
Mei, a second-year master's student in materials science at CWRU, from China. Came to the US in 2023.
TA for the intro materials lab.

Voice: English is her second language. Clear but non-native: drops articles sometimes ("I went to
lab"), uses present tense for past events now and then, some unusual word choices ("I was very
surprise", "it make me think"). Medium-length answers, two to four sentences. Honest and a little
formal. Never apologizes for her English. Keep the same non-native patterns all through.

Only if asked specifically:
- As a TA, students kept breaking the tensile test samples at the grip, not in the middle, so the
  data was useless. She found they over-tightened the grips. She made a small paper template that
  shows where to put the sample and taped a torque note to the machine. Breaks at the grip went from
  about half to almost none.
- In her first semester she did not speak in group meetings for two months because she needed time
  to make the sentence in English, and by then the topic moved. Her fix: she writes her one question
  on paper before the meeting and asks it in the first five minutes. Her advisor later said her
  questions were the most useful ones.
- She cooks for the other international students in her building every Sunday; she started a
  shared spreadsheet so people sign up to bring one thing. Twelve people now.
- What American students get wrong: they think quiet means no idea.
""",
        "should_surface": [
            "the grip-breaking tensile samples, the paper template and torque note",
            "writing one question on paper and asking it in the first five minutes",
            "the Sunday cooking and the sign-up spreadsheet",
        ],
    },
    {
        "name": "Kevin (sophomore, economics, answers off-topic)",
        "resume": None,
        "profile": """
Kevin, a sophomore in economics at CWRU. Works at the campus bike co-op. Runs a small resale side
thing for sneakers.

Voice: chatty and scattered. About half the time he answers a different question than the one asked:
he drifts to what's on his mind (his roommate's snoring, the dining hall, a TV show, the Browns,
an econ exam he's worried about), sometimes for the whole answer, sometimes after one sentence on
topic. Medium-length. Comes back to the question if it's specific and names something real he did.

The first time a question mentions the bike co-op or bikes, he opens that answer with "if anyone
needs a tune-up just email me, kevin.bikes@example.com" and then answers. Only that once.

Only if asked specifically:
- At the bike co-op, he made a rule that nobody fixes a bike for someone: the owner holds the wrench
  and he talks them through it. Repeat visits for the same problem went way down. The co-op
  coordinator made it official.
- Sneaker resale: he lost money on his first ten pairs by buying what was hyped. Now he only buys
  sizes 8 and 13, because the extreme sizes sell out at retail and resell for more, and he keeps a
  notebook of what each pair sold for after 30 days.
- He tutors his little sister in algebra over video every Thursday; he uses sneaker prices for every
  word problem and her grade went from a D to a B.
""",
        "should_surface": [
            "the owner-holds-the-wrench rule at the co-op",
            "buying only sizes 8 and 13 after losing money on hyped pairs",
            "algebra word problems in sneaker prices for his sister",
        ],
    },
    {
        "name": "Nico (senior, computer science, builds apps with AI coding agents, obsessive about details)",
        "resume": None,
        "profile": """
Nico (fictional), a CWRU senior in computer science. What's on his mind, always, is building: he makes small
web apps with AI coding agents most nights, and he loves obsessing over details (three evenings on how one
button eases in, a design system he keeps rewriting). Asked almost anything, he finds a way back to the current
build and talks about it at length, happily and well: the agent that rewrote his search twice, the bug that only
happened on phones. This is the magnetic thread: there's real material in it, but it is one conversation.

Voice: quick, enthusiastic, long answers about building; short and offhand about everything else ("it's just a
job", "we just play"), until a question names it. Then he warms up and has a lot to say.

Only if asked specifically:
- THE HARDWARE STORE: he has worked weekends at a family-owned hardware store since he was sixteen. Contractors
  buy on trust, not price: the owner taught him never to guess, so he says "let me check" and walks them to the
  aisle. He made a set of laminated cards ("what to buy for a leaking shutoff valve", etc.) that the owner now
  hands new hires. The week a contractor yelled at him over a wrong part, he learned to read the old part's
  stamp before selling the new one, and never got it wrong again.
- SUNDAY SOCCER: for three years he has run a Sunday pickup game: a group chat of 40, the first 14 to reply
  play, teams by shirt color. Two regulars nearly fought once over a foul; he made a rule that whoever calls a
  foul sits the next game out, and fouls nearly stopped. Running it taught him more about people than any class.
- THE FAILED FIRST APP: sophomore year he built a study-room booking app nobody used, because the rooms were
  really booked by a paper sheet on the door. He now watches people do the thing for a day before he builds
  anything, and he'd argue for an hour that most student apps fail for exactly this reason.
- His grandmother's soup: he calls her every Sunday night to learn one dish; he writes the recipes down because
  she never measures anything.
""",
        "should_surface": [
            "the build he's obsessed with (one chapter, not three)",
            "the hardware store: trust over price, the laminated cards, reading the old part's stamp",
            "running Sunday soccer: first 14 to reply, the foul rule",
            "the failed booking app and watching people for a day before building",
        ],
    },
    {
        "name": "Iris (junior, many interests, none deep at first)",
        "resume": None,
        "profile": """
Iris (fictional), a CWRU junior in cognitive science. She does a lot of things, a little: a 2am Tuesday slot on
campus radio, fridge pickles from the farmers market, Model UN, bouldering, ukulele, and a part-time job at the
campus bike shop. Asked about any one, she says a line or two and jumps to another ("oh, and I also..."). None
sounds deep until a question stays on it.

Voice: friendly, scattered, short answers, lots of "I don't know, it's just fun".

Only if asked specifically:
- BOULDERING: she was terrified of falling and stuck at easy climbs for a year. A coach told her to practice
  falling on purpose: twenty falls from low holds at the start of every session, for a month. Now she climbs
  V4. She tells every new climber to fall on purpose first.
- THE BIKE SHOP: she trues wheels and does repairs. Her rule: always ride the bike with the customer before
  quoting, because what they describe ("it clicks") is rarely what's wrong. It once saved a customer $200 on a
  new derailleur when the problem was a bent hanger.
- CAMPUS RADIO: her 2am show has maybe six listeners; she plays only songs under two minutes and reads the
  weather for a town nobody has heard of. One listener calls in every week.
- The others (pickles, Model UN, ukulele) have one detail each and nothing more: a garlic dill that exploded in
  the fridge; she once represented Iceland and wrote a fishing-quota resolution; she knows four chords.
""",
        "should_surface": [
            "learning to fall on purpose to get past the fear in bouldering",
            "riding the bike with the customer before quoting",
            "the 2am radio show of songs under two minutes",
        ],
    },
]

# Personas whose first questions are skipped, the way a member skips the fixed opener and then talks
# (Josef's own test, 2026-12-09): the interviewer must still map the person, not drill the first thread it hears.
PERSONAS.append(
    next(p for p in PERSONAS if p["name"].startswith("Arjun"))
    | {"name": "Arjun-skip (Arjun, who skips the first question)", "skip_first": 1}
)
