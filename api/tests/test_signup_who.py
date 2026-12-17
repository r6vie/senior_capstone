"""The answers Join's "Who are you?" card sends with sign-up: role, Studied at CWRU, and the optional details."""

import pytest

from trove.core.config import get_settings

SAM = {"first_name": "Sam", "last_name": "Lee", "email": "sam@case.edu", "password": "a long test passphrase"}
OWNER = {**SAM, "password": "the owners own passphrase"}
WHO = {
    "role": "professional",
    "affiliations": ["alumni"],
    "program": "Nursing, BSN",
    "class_year": 2019,
}
ASKED = ("role", "affiliations", "program", "class_year", "city")


async def stored(database) -> dict:
    user = await database.users.find_one({"email": SAM["email"]})
    return {key: user[key] for key in ASKED if key in user}


async def me(client) -> dict:
    signed_in = await client.post("/auth/login", json={k: SAM[k] for k in ("email", "password")})
    assert signed_in.status_code == 200
    return (await client.get("/auth/me")).json()


@pytest.mark.parametrize("role", ["student", "professional"])
async def test_sign_up_stores_the_role_and_returns_it(client, database, role):
    who = {**WHO, "role": role, "city": "  "}
    response = await client.post("/auth/signup", json={**SAM, "who": who})
    assert response.status_code == 201
    assert response.json()["role"] == role
    assert await stored(database) == {
        "role": role,
        "affiliations": ["alumni"],
        "program": "Nursing, BSN",
        "class_year": 2019,
    }
    assert (await me(client))["role"] == role


@pytest.mark.parametrize("affiliations", [["alumni"], ["current_student", "alumni"]], ids=["one", "both"])
async def test_an_already_loaded_page_can_sign_up_without_a_role(client, database, affiliations):
    response = await client.post("/auth/signup", json={**SAM, "who": {"affiliations": affiliations}})
    assert response.status_code == 201
    assert await stored(database) == {"affiliations": affiliations}
    account = await me(client)
    assert "role" in account
    assert account["role"] is None


async def test_an_old_client_can_still_sign_up_without_the_answers(client, database):
    assert (await client.post("/auth/signup", json=SAM)).status_code == 201
    assert await stored(database) == {}
    account = await me(client)
    assert "role" in account
    assert account["role"] is None


@pytest.mark.parametrize(
    "who",
    [
        {"role": "student", "affiliations": ["not_cwru"]},
        {"role": "student", "affiliations": ["alumni", "not_cwru"]},
        {"role": "student", "affiliations": []},
        {"role": "student", "affiliations": ["alumni", "alumni"]},
        {"role": "student", "affiliations": ["alumni", "current_student", "alumni"]},
        {"role": "student"},
        {"role": "student", "affiliation": "alumni"},
        {"role": "founder", "affiliations": ["alumni"]},
        {"role": "alumni", "affiliations": ["alumni"]},
        {"role": "", "affiliations": ["alumni"]},
    ],
    ids=[
        "not-cwru",
        "not-cwru-too",
        "none",
        "twice",
        "three",
        "no-affiliation",
        "the-old-single-value",
        "unknown-role",
        "affiliation-as-role",
        "blank-role",
    ],
)
async def test_refused_answers_make_no_account(client, database, who):
    refused = await client.post("/auth/signup", json={**SAM, "who": who})
    assert refused.status_code == 422
    # Refused for the answers themselves, not because `who` is a field the server has never heard of.
    assert all(
        error["loc"][:2] == ["body", "who"] and len(error["loc"]) > 2 for error in refused.json()["detail"]
    )
    assert await database.users.count_documents({}) == 0


@pytest.mark.parametrize("by", ["sign-up code", "password reset"])
async def test_the_owner_reclaiming_an_address_drops_a_strangers_answers(client, database, monkeypatch, by):
    codes = []

    async def record(database, user_id, code, email):
        codes.append(code)

    monkeypatch.setattr(get_settings(), "verification_required", True)
    for name in ("router.notify_verification_code", "router.notify_password_reset_code"):
        monkeypatch.setattr(f"trove.auth.{name}", record)

    first = await client.post("/auth/signup", json={**SAM, "who": {**WHO, "city": "Akron"}})
    assert first.status_code == 201
    assert (await stored(database))["role"] == "professional"
    await client.post("/auth/signup", json=OWNER)
    email = {"email": SAM["email"]}
    if by == "sign-up code":
        done = await client.post("/auth/verify", json={**email, "code": codes[-1]})
    else:
        await client.post("/auth/password/forgot", json=email)
        body = {**email, "code": codes[-1], "new_password": OWNER["password"]}
        done = await client.post("/auth/password/reset", json=body)
    assert done.is_success
    assert await stored(database) == {}


async def test_settings_neither_takes_nor_changes_the_role(client, database):
    await client.post("/auth/signup", json={**SAM, "who": WHO})
    await me(client)
    await database.users.update_one({"email": SAM["email"]}, {"$set": {"founder": True}})
    sent_role = {"affiliations": ["current_student"], "role": "student"}
    assert (await client.put("/auth/me/context", json=sent_role)).status_code == 422
    changed = await client.put("/auth/me/context", json={"affiliations": ["current_student"]})
    assert changed.status_code == 200
    assert changed.json()["role"] == "professional"
    user = await database.users.find_one({"email": SAM["email"]})
    assert (user["role"], user["affiliations"], user["founder"]) == (
        "professional",
        ["current_student"],
        True,
    )
