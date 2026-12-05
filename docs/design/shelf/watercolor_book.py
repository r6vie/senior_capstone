"""Covers: Watercolor page: one book screen per abstract watercolour cover, set to the right of its cover, built
exactly like the strata book screens (final_book_more.py): the book opened on its title page with that cover's page
art (art/watercolor/pages.py) and the book's dark ink. The text sits on the page's paper, so the ink is always the
dark one, never the cream a dark cover top takes. Sample books only: the titles and names match the cover boards.

python3 watercolor_book.py <root> mesa_title=<blob> hills_title=<blob> lake_title=<blob> winter_title=<blob>
  city_title=<blob> blossom_title=<blob> autumn_title=<blob> beach_title=<blob> lighthouse_title=<blob>
-> <root>/project/WCBook{Mesa,Hills,Lake,Winter,City,Blossom,Autumn,Beach,Lighthouse}.dc.html"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv, _args = sys.argv[:2], sys.argv
import final_book_more as fb                       # reuse its template slicing; it writes nothing without blobs
sys.argv = _args
import re

ROOT, IDS = sys.argv[1], dict(a.split("=") for a in sys.argv[2:])
P = f"{ROOT}/project"

BOOKS = [
    dict(key="mesa", file="WCBookMesa", label="Watercolor · desert butte at dusk", title="The High Desert",
         author="Lucia Navarro", ink="#3a2c3a",
         blurb="Four years as a backcountry ranger in canyon country. How a remote district is really run, what heat "
               "and distance do to every plan, and what a slow, enormous landscape taught me about my own work.",
         ch=[("Distance is the first rule", "Every patrol, rescue and day off starts from how far everything is."),
             ("Plan for the day that goes wrong", "The checklist she wishes she'd carried in her first summer."),
             ("Talking to visitors", "How to say no kindly, and when a warning actually lands."),
             ("Learning to stay", "Why she kept signing on for one more season.")]),
    dict(key="hills", file="WCBookHills", label="Watercolor · patchwork hills", title="Slow Harvest",
         author="Tomas Rinaldi", ink="#4a4a2e",
         blurb="I took over my grandfather's vineyard with an engineering degree and no idea how to farm. What the "
               "old growers knew that my models didn't, pricing honestly, and building a business on a slow crop.",
         ch=[("The first harvest, mostly wrong", "What he measured, what he missed, and the frost nobody forecast."),
             ("Listening to the old growers", "Why the neighbours' rules of thumb kept beating his spreadsheets."),
             ("Selling to people, not distributors", "How the farm table outgrew the wholesale contract."),
             ("Patience as a strategy", "Planting vines he won't harvest for five years.")]),
    dict(key="lake", file="WCBookLake", label="Watercolor · alpine lake", title="Above the Tree Line",
         author="Ingrid Solberg", ink="#23415a",
         blurb="Six summers running a mountain hut above a glacier lake. How a tiny team keeps a remote place going, "
               "what weather does to every plan, and why guests listen to the mountain before they listen to you.",
         ch=[("Opening the hut", "Digging out, hauling in, and the first week before anyone arrives."),
             ("Weather decides", "Reading the sky, and the calls she made to turn people back."),
             ("Four people, sixty guests", "Running a kitchen, a rescue radio and a schedule at altitude."),
             ("Closing for winter", "What gets left ready, and what she takes home each year.")]),
    dict(key="winter", file="WCBookWinter", label="Watercolor · winter dusk", title="First Snow",
         author="Hannah Lindqvist", ink="#3e2b45",
         blurb="Three winters teaching in a small northern town. How to plan when the weather cancels the plan, "
               "teaching kids who know the snow better than you do, and what a long dark season does for a community.",
         ch=[("Arriving before the snow", "The first month, the first storm, and the boots she should have bought."),
             ("Snow days", "Lessons that work when half the class can't make it in."),
             ("The town in the dark", "How the long nights brought people together, not apart."),
             ("The spring she left", "Handing over a classroom, and what she still carries from it.")]),
    # the second set (Josef, 2026-11-23: "do the book screens for blossom, city and autumn"; art/watercolor/pages2.py)
    dict(key="city", file="WCBookCity", label="Watercolor · city at night on the river", title="After Hours",
         author="Marcus Bell", ink="#2c2d52",
         blurb="Five years running the overnight desk at a city newsroom. What happens between midnight and the "
               "morning edition, how to make a call with half the facts, and keeping a team awake and kind.",
         ch=[("The handover at midnight", "What the day desk leaves behind, and the three questions he always asks."),
             ("Deciding with half the facts", "When to publish, when to wait, and how to say which you chose."),
             ("A small team at 3 a.m.", "Keeping four tired people sharp, honest and on speaking terms."),
             ("Going back to days", "What the night taught him that daylight work forgot.")]),
    dict(key="blossom", file="WCBookBlossom", label="Watercolor · blossom tree by a pond", title="Second Spring",
         author="Aiko Tanaka", ink="#5a3048",
         blurb="I left a career in finance at forty to train as a landscape gardener. What starting over really "
               "costs, learning from people half my age, and building a small practice one garden at a time.",
         ch=[("The year I quit", "The numbers she ran, the ones she ignored, and the conversation at home."),
             ("Apprentice again", "Taking instruction at forty, and what experience is still worth."),
             ("The first paying garden", "Pricing, a nervous client, and the plan that changed halfway."),
             ("Growing slowly on purpose", "Why she still turns down more work than she takes.")]),
    dict(key="autumn", file="WCBookAutumn", label="Watercolor · autumn river with a bridge", title="The Long Way Home",
         author="Emmett Clarke", ink="#5a3420",
         blurb="After ten years in cities I moved back to the small town I grew up in to run the family hardware "
               "store. What changed, what didn't, and how a shop on a quiet street keeps a community going.",
         ch=[("Coming back", "Why he said yes, and the first month of being someone's son again."),
             ("The store as a crossroads", "How a hardware counter became where the town talks."),
             ("Competing with the big box", "What a small shop can do that a warehouse can't."),
             ("Staying", "Planning for the next ten years in a place that changes slowly.")]),
    dict(key="beach", file="WCBookBeach", label="Watercolor · beach at sunset", title="Off the Clock",
         author="Leilani Cruz", ink="#5a2f2a",
         blurb="I burned out at a startup and spent a year running a small surf school instead. What rest actually "
               "takes, teaching beginners to wait for the right wave, and how I came back to work differently.",
         ch=[("The week I stopped", "The signs she ignored, and the conversation that finally made her leave."),
             ("Running a surf school", "Bookings, weather, insurance and a team of four, on very little money."),
             ("Waiting for the wave", "What teaching beginners taught her about pace and patience."),
             ("Going back", "The rules she set for her next job, and the ones she has kept.")]),
    dict(key="lighthouse", file="WCBookLighthouse", label="Watercolor · lighthouse by day with the harbor boats",
         title="Keeping the Light", author="Maren Holt", ink="#2c3e5c",
         blurb="Eight years restoring and running a lighthouse museum on a small island. Raising money for an old "
               "building, keeping volunteers for years, and telling a place's story to people who come by boat.",
         ch=[("Inheriting a ruin", "The survey, the leaking lantern, and the first grant she almost missed."),
             ("Volunteers who stay", "How a crew of retirees and students kept coming back every summer."),
             ("The ferry schedule decides", "Planning everything around the boats and the weather."),
             ("Telling the story", "What visitors remember, and what she cut from the tour.")]),
    # the third set (Josef, 2026-12-05: "get to work on the first one that doesn't have a book screen ... go through
    # 5 book screens"; art/watercolor/pages3.py)
    dict(key="prairie", file="WCBookPrairie", label="Watercolor · a storm building over the prairie farm",
         title="Weather the Season", author="Caleb Hart", ink="#33364a",
         blurb="I took over my family's wheat farm the year of the worst drought in a generation. What it takes to "
               "plan around weather you can't control, borrow against a harvest, and keep a small farm going.",
         ch=[("The first dry spring", "The forecasts he trusted, the ones he didn't, and the field he let go."),
             ("Money and the harvest", "Loans, crop insurance and the bank meeting he still remembers."),
             ("Neighbours in a bad year", "Shared equipment, shared work, and asking for help out loud."),
             ("Planting anyway", "Why he kept sowing, and what changed on the farm after.")]),
    dict(key="umbrellas", file="WCBookUmbrellas", label="Watercolor · a rainy square seen from above",
         title="Under One Roof", author="Owen Gallagher", ink="#1f2a3a",
         blurb="Seven years running a co-working space in an old market hall. How to turn strangers into a "
               "community, keep the rent paid, and make a shared space feel like everyone's on a wet Monday.",
         ch=[("Signing the lease", "The building, the numbers, and the first twelve members."),
             ("House rules", "The few rules that mattered, and the many he dropped."),
             ("When members clash", "Noise, kitchens, money: settling it without losing anyone."),
             ("A room that runs itself", "Handing the place to the people who use it.")]),
    dict(key="cranes", file="WCBookCranes", label="Watercolor · paper cranes over a folded valley",
         title="A Thousand Folds", author="Hana Mori", ink="#4a2e22",
         blurb="Twelve years designing packaging, one fold at a time. How a flat sheet becomes a box people keep, "
               "prototyping with paper before software, and the patience a thousand small revisions take.",
         ch=[("Start with a sheet", "Why every project still begins with paper and a ruler."),
             ("Prototype in an afternoon", "Fast, ugly models, and showing them before they're ready."),
             ("The client's first no", "Reading what a rejection is really about."),
             ("Small changes, many times", "How the thousandth revision is the one that ships.")]),
    dict(key="bloom", file="WCBookBloom", label="Watercolor · a peony bed from above",
         title="Coming into Bloom", author="Hana Sato", ink="#3a2a33",
         blurb="I was the quiet one in every meeting until I started a small flower farm on weekends. Finding a "
               "voice, selling at markets, and how growing something slowly changed how I lead at work.",
         ch=[("The quiet years", "Meetings, notes she never sent, and the review that named it."),
             ("A quarter acre", "The first beds, the first frost, and a borrowed truck."),
             ("Talking at the market", "Selling peonies to strangers turned out to be practice."),
             ("Leading like a gardener", "What she brought back to the office on Monday.")]),
    dict(key="tulip", file="WCBookTulip", label="Watercolor · tulip fields in spring",
         title="Late Bloomer", author="Ravi Menon", ink="#3a2a33",
         blurb="I went back to university at thirty-eight to study engineering, alongside students half my age. "
               "What it's like to start over late, learn hard maths again, and land a first job at forty-two.",
         ch=[("The decision", "The job he left, the savings he counted, and his kids' reaction."),
             ("Back in a lecture hall", "Calculus again, study groups, and asking for help first."),
             ("The internship", "Being the oldest intern, and what that turned out to be worth."),
             ("Starting at forty-two", "What a late start gives you that an early one doesn't.")]),
    dict(key="rain", file="WCBookRain", label="Watercolor · lights through a rainy window at the blue hour",
         title="Waiting It Out", author="Clara Jensen", ink="#2a2d4a",
         blurb="Eighteen months between jobs after a layoff, in a city I'd just moved to. How to keep a routine, "
               "money and your nerve through a long search, and what the wait taught me about the work I wanted.",
         ch=[("The Friday call", "The layoff, the first week, and the spreadsheet she started."),
             ("A shape for the days", "Mornings, a library desk, and one coffee out a week."),
             ("Two hundred applications", "What changed when she stopped applying and started asking."),
             ("The offer", "Saying yes, and what she'd tell someone at month six.")]),
    dict(key="flock", file="WCBookFlock", label="Watercolor · a loose flock of starlings lifting off the wires at dusk",
         title="Changing Course", author="Priya Raman", ink="#2c2a44",
         blurb="I left a law career after nine years to become a product designer. Switching fields mid-career, "
               "building a portfolio from nothing, and which old skills turned out to carry over.",
         ch=[("The case that did it", "The moment she noticed she liked the forms more than the law."),
             ("Learning in public", "Night classes, first critiques, and a portfolio of three projects."),
             ("What carried over", "Arguing a case, reading a room, writing for a tired reader."),
             ("The first design job", "A pay cut, a junior title, and why it was worth it.")]),
    dict(key="thread", file="WCBookThread", label="Watercolor · hand-dyed skeins drying in a dyer's workshop",
         title="Pulling the Thread", author="Ana Lucía Ortega", ink="#2a3350",
         blurb="Ten years as an investigative journalist. How one small detail in a public record turns into a "
               "story, keeping sources safe, and knowing when to keep pulling and when to stop.",
         ch=[("A line in a budget", "The number that didn't add up, and the first phone call."),
             ("Sources", "Earning trust, protecting it, and the source she nearly lost."),
             ("Checking everything twice", "The fact-check that saved the story."),
             ("When to stop", "Stories she dropped, and how she knew.")]),
    # screen 20 taken over from the animations session and smoothed to match its cover (Josef, 2026-12-05);
    # same book as its "ripplewc" entry, only water, no shore
    dict(key="ripplewc", file="WCBookRipple", label="Watercolor, story · a still pond, three stones' rings, smooth like its cover",
         title="Small Stones", author="Grace Okafor", ink="#1f3348",
         blurb="Four years as a teaching assistant, then running a peer tutoring program. Small, steady habits "
               "that add up over a semester, and how one good session spreads.",
         ch=[("The first stone", "One student, one hour a week, and what changed by October."),
             ("Rings that cross", "When tutors started learning from each other's sessions."),
             ("Still water", "The weeks nothing seemed to happen, and why they mattered."),
             ("Throwing the next one", "Handing the program on, and what to keep small.")]),
]

W, H = 1440, 1090
for b in BOOKS:
    if f'{b["key"]}_title' not in IDS:
        continue
    fb.IDS = IDS
    board = (f'<div style="width:{W}px;height:{H}px;background:var(--paper);color:var(--ink);font-family:var(--font-sans);'
             f'overflow:hidden"><div style="position:relative;height:100%"><span class="frame-label" '
             f'style="position:absolute;left:44px;top:56px">Book screen · {b["label"]}</span>'
             f'<div style="position:absolute;left:0;top:100px">{fb.swap(fb.opened, b)}</div></div></div>\n')
    h = re.sub(r"<title>.*?</title>", f"<title>Book screen · {b['label']}</title>", fb.head)
    t = fb.tail.replace('"width":1440,"height":2020', f'"width":{W},"height":{H}')
    open(f"{P}/{b['file']}.dc.html", "w").write(h + board + t)
print("ok")
