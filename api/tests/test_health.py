async def test_health_reports_database_state(client_without_database):
    response = await client_without_database.get("/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True, "database": False}
    assert response.headers["cache-control"] == "no-store"


async def test_database_routes_return_503_without_a_database(client_without_database):
    response = await client_without_database.post(
        "/auth/login", json={"email": "a@example.com", "password": "x"}
    )
    assert response.status_code == 503


async def test_a_read_while_the_database_is_down_says_when_to_try_again(client_without_database):
    # A restart takes a few seconds: the web retries a read quietly after Retry-After before showing an error page.
    response = await client_without_database.get("/books/some-book")
    assert response.status_code == 503
    assert response.headers["retry-after"] == "2"


async def test_a_dropped_database_connection_mid_request_says_when_to_try_again():
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient
    from pymongo.errors import AutoReconnect

    from trove.core.errors import register_error_handlers

    app = FastAPI()
    register_error_handlers(app)

    @app.get("/read")
    async def read() -> None:
        raise AutoReconnect("connection reset")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.get("/read")
    assert response.status_code == 503
    assert response.headers["retry-after"] == "2"
    assert "lost" in response.json()["detail"]
