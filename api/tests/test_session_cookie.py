"""The web app's sign-in: an HttpOnly session cookie that lasts about a month, with a CSRF header."""

from httpx import ASGITransport, AsyncClient

from trove.auth import service as auth
from trove.core.config import get_settings
from trove.core.database import get_database
from trove.main import app

SIGNUP = {
    "first_name": "Maya",
    "last_name": "Okafor",
    "email": "maya@example.com",
    "password": "a long passphrase",
}
LOGIN = {"email": SIGNUP["email"], "password": SIGNUP["password"]}


async def signed_in(client):
    await client.post("/auth/signup", json=SIGNUP)
    response = await client.post("/auth/login", json=LOGIN)
    assert response.status_code == 200, response.text
    return response


def set_cookie_header(response) -> str:
    return next(v for k, v in response.headers.multi_items() if k == "set-cookie")


async def test_signing_in_sets_an_httponly_cookie_that_lasts_a_month(client):
    response = await signed_in(client)
    header = set_cookie_header(response).lower()
    assert header.startswith(f"{auth.SESSION_COOKIE}=")
    assert "httponly" in header
    assert "samesite=lax" in header
    assert "path=/" in header
    assert f"max-age={30 * 24 * 3600}" in header
    # Development is on http://, where a Secure cookie wouldn't come back.
    assert "secure" not in header
    # The cookie alone signs the member in: no Authorization header, as in a new tab.
    me = await client.get("/auth/me")
    assert me.status_code == 200
    assert me.json()["first_name"] == "Maya"


async def test_over_https_the_cookie_is_secure_and_host_only(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "frontend_url", "https://trove.example.org")
    header = set_cookie_header(await signed_in(client))
    assert header.startswith(f"__Host-{auth.SESSION_COOKIE}=")
    assert "secure" in header.lower()
    assert "domain=" not in header.lower()


async def test_a_session_lasts_thirty_days(client, database):
    await signed_in(client)
    session = await database.sessions.find_one({})
    left = session["expires_at"] - session["_id"].generation_time
    assert 29 <= left.days <= 30


async def test_a_cookie_request_that_changes_something_needs_the_csrf_header(client):
    await signed_in(client)
    # As a form on another site would send it: the browser adds the cookie, but can't add the header.
    forged = await client.patch("/auth/me", json={"last_name": "Forged"}, headers={auth.CSRF_HEADER: ""})
    assert forged.status_code == 403
    assert (await client.get("/auth/me")).json()["last_name"] == "Okafor"
    # Reading needs no header.
    assert (await client.get("/auth/me", headers={auth.CSRF_HEADER: ""})).status_code == 200
    # The web app sends it with every call.
    changed = await client.patch("/auth/me", json={"last_name": "Okoro"})
    assert changed.status_code == 200
    assert changed.json()["last_name"] == "Okoro"


async def test_signing_in_needs_the_csrf_header_too(client):
    await client.post("/auth/signup", json=SIGNUP)
    # Otherwise another site could sign a visitor in to an account it controls.
    response = await client.post("/auth/login", json=LOGIN, headers={auth.CSRF_HEADER: ""})
    assert response.status_code == 403
    assert "set-cookie" not in response.headers


async def test_a_bearer_token_still_works_and_needs_no_csrf_header(client):
    token = (await signed_in(client)).json()["access_token"]
    client.cookies.clear()
    headers = {"Authorization": f"Bearer {token}", auth.CSRF_HEADER: ""}
    # A page on another site can't send an Authorization header it doesn't know.
    assert (await client.patch("/auth/me", json={"last_name": "Okoro"}, headers=headers)).status_code == 200


async def test_signing_out_ends_the_session_and_clears_the_cookie(client, database):
    await signed_in(client)
    response = await client.post("/auth/logout")
    assert response.status_code == 204
    header = set_cookie_header(response).lower()
    assert header.startswith(f"{auth.SESSION_COOKIE}=")
    assert "max-age=0" in header
    assert await database.sessions.count_documents({}) == 0
    assert (await client.get("/auth/me")).status_code == 401


async def test_signing_out_ends_only_this_session(client, database):
    await signed_in(client)
    this = client.cookies.get(auth.SESSION_COOKIE)
    other = (await client.post("/auth/login", json=LOGIN)).json()["access_token"]
    client.cookies.set(auth.SESSION_COOKIE, this)
    await client.post("/auth/logout")
    assert (await client.get("/auth/me", headers={"Authorization": f"Bearer {other}"})).status_code == 200


async def test_signing_out_works_even_when_the_session_has_already_ended(client, database):
    await signed_in(client)
    await database.sessions.delete_many({})
    assert (await client.post("/auth/logout")).status_code == 204
    # And with no session at all.
    client.cookies.clear()
    assert (await client.post("/auth/logout")).status_code == 204


async def test_a_cookie_cant_sign_out_from_another_site(client, database):
    await signed_in(client)
    assert (await client.post("/auth/logout", headers={auth.CSRF_HEADER: ""})).status_code == 403
    assert await database.sessions.count_documents({}) == 1


async def test_deleting_the_account_clears_the_cookie(client):
    await signed_in(client)
    response = await client.request("DELETE", "/auth/me", json={"email": SIGNUP["email"]})
    assert response.status_code == 204
    assert "max-age=0" in set_cookie_header(response).lower()


async def test_a_new_tab_is_signed_in_with_the_same_cookie(database):
    """Two clients sharing one cookie jar, as two tabs in one browser do."""
    app.dependency_overrides[get_database] = lambda: database
    try:
        transport = ASGITransport(app=app)
        headers = {auth.CSRF_HEADER: "1"}
        async with AsyncClient(transport=transport, base_url="http://test", headers=headers) as first:
            await signed_in(first)
            async with AsyncClient(
                transport=transport, base_url="http://test", headers=headers, cookies=first.cookies
            ) as second:
                assert (await second.get("/auth/me")).status_code == 200
    finally:
        app.dependency_overrides.pop(get_database, None)
