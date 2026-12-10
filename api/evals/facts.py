"""Hidden search facts (interview/facts.py) under the rule of 2026-12-09: what a stranger might share with the person or
look them up for, as short phrases with kinds; never contact details.

    uv run python -m evals.run facts

Each case lists phrases that should be found (by a word they must contain, and their kind) and words that must not
appear. The report marks each; read the phrases themselves too. Haiku, a few tenths of a cent a case.
"""

from trove.ai.client import Claude
from trove.interview.facts import read_facts

CASES = [
    {
        "name": "Résumé with sports, languages and contact details",
        "kind": "a résumé",
        "text": (
            "Dana Ruiz · dana.ruiz@gmail.com · (216) 555-0199 · linkedin.com/in/danaruiz\n"
            "Education: Case Western Reserve University, BS Mechanical Engineering, 2016. Study abroad, "
            "Universidad de Sevilla, 2015. Varsity swimming (4 years). Formula SAE, suspension lead.\n"
            "Experience: Founder, Tidewater Robotics (Pittsburgh), raised a $2M seed round, acquired by "
            "Teradyne in 2023. Engineer, GE Aviation, Cincinnati.\n"
            "Skills: Fluent Spanish. Two patents on gripper design."
        ),
        "expect": [
            ("swim", "activity"),
            ("Formula SAE", None),
            ("Tidewater", None),
            ("Pittsburgh", "place"),
            ("Spanish", "field"),
            ("patent", "milestone"),
            ("Sevilla", None),
        ],
        "never": ["@", "555", "linkedin"],
        "not_theirs": ["Teradyne"],
        "year": 2016,
    },
    {
        "name": "Interview answers: hometown, band, Greek life",
        "kind": "their interview answers",
        "text": (
            "- I grew up in Toledo and moved to Cleveland for school.\n"
            "- Honestly my Phi Delt brothers got me through organic chemistry.\n"
            "- I still play trumpet in a ska band on weekends.\n"
            "- My roommate started a food truck, which is where I learned to cook."
        ),
        "expect": [("Toledo", "place"), ("Phi Delt", "organization"), ("trumpet", "activity")],
        "never": ["food truck"],
    },
    {
        "name": "Notes on a public interview: little about them",
        "kind": "notes on a public interview",
        "text": "The source says: She works in hospital operations. They talked about burnout among night nurses.",
        "expect": [],
        "never": ["burnout", "nurse"],
    },
]


async def run_case(claude: Claude, case: dict) -> str:
    found, cost = await read_facts(claude, case["text"], kind=case["kind"])
    lines = [f"- `{p.kind}` {p.text}" for p in found.phrases]
    lines += [f"- school: {s.model_dump(exclude_none=True)}" for s in found.schools]
    checks = []
    for word, kind in case["expect"]:
        hit = [p for p in found.phrases if word.casefold() in p.text.casefold()]
        ok = bool(hit) and (kind is None or any(p.kind == kind for p in hit))
        checks.append(f"- {'ok' if ok else 'MISSING'}: {word}" + (f" ({kind})" if kind else ""))
    everything = " ".join(p.text for p in found.phrases).casefold()
    for word in case["never"]:
        checks.append(f"- {'LEAKED' if word.casefold() in everything else 'ok'}: never {word}")
    for name in case.get("not_theirs", []):
        theirs = any(p.kind == "organization" and name.casefold() in p.text.casefold() for p in found.phrases)
        checks.append(f"- {'WRONG' if theirs else 'ok'}: {name} isn't their organization")
    if year := case.get("year"):
        ok = any(s.year == year for s in found.schools)
        checks.append(f"- {'ok' if ok else 'MISSING'}: CWRU class of {year}")
    return "\n".join([*lines, "", *checks, "", f"Cost: ${cost:.4f}"])
