"""Who may use the local API (web.access): this computer's names, the app's own pages and, with a token, who has its cookie."""
import doctest
import asyncio
import logging

import pytest
from fastapi import FastAPI, WebSocket
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from wildintel_publisher.web import access

TOKEN = "s3cret-token"
APP = "http://127.0.0.1:8767"


def _client(token=None, base_url=APP) -> TestClient:
    app = FastAPI()
    app.add_api_route("/api/health", lambda: {"ok": True})
    app.add_api_route("/api/settings", lambda: {"secret": 1}, methods=["GET", "PUT"])
    app.add_api_route("/", lambda: {"page": True})
    app.add_middleware(
        access.LocalAccess, allowed_hosts=["127.0.0.1", "localhost", "[::1]"], trusted_origins=["http://localhost:5174"],
        token=lambda: token,
    )
    return TestClient(app, base_url=base_url)


def _kind(response) -> str:
    return response.json()["type"].rsplit("#", 1)[-1]


def test_the_examples_hold():
    result = doctest.testmod(access)
    assert result.attempted > 0 and result.failed == 0


def test_a_request_that_names_another_site_is_refused():
    response = _client(base_url="http://evil.example:8767").get("/api/settings")

    assert (response.status_code, _kind(response)) == (400, "wrong-host")


@pytest.mark.parametrize("origin", ["http://evil.example", "http://127.0.0.1:9999", "null"])
def test_what_changes_something_is_not_taken_from_another_page(origin):
    response = _client().put("/api/settings", headers={"Origin": origin})

    assert (response.status_code, _kind(response)) == (403, "wrong-origin")


@pytest.mark.parametrize("headers", [{}, {"Origin": APP}, {"Origin": "http://localhost:5174"}])
def test_what_changes_something_is_taken_from_the_app_and_from_its_development_server(headers):
    assert _client().put("/api/settings", headers=headers).status_code == 200


def test_with_a_token_only_the_page_of_the_app_changes_something():
    client = _client(TOKEN)
    client.get("/", params={"token": TOKEN})

    assert client.put("/api/settings", headers={"Origin": "http://localhost:5174"}).status_code == 403
    assert client.put("/api/settings", headers={"Origin": APP}).status_code == 200


def test_without_the_cookie_the_api_is_refused_but_for_its_health():
    client = _client(TOKEN)

    response = client.get("/api/settings")

    assert (response.status_code, _kind(response)) == (401, "not-opened-by-the-app")
    assert client.get("/api/health").status_code == 200


def test_the_first_load_trades_the_token_for_a_cookie():
    client = _client(TOKEN)

    first = client.get("/", params={"token": TOKEN, "lang": "es"}, follow_redirects=False)

    assert first.status_code == 303 and first.headers["location"] == "/?lang=es"
    cookie = first.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert client.get("/api/settings").status_code == 200


def _location_of_the_first_load(path: str) -> str:
    """The ``location`` the app answers to the first load of a path, which reaches it as it is written (the test client
    would take ``//host/x`` for another host)."""
    app = _client(TOKEN).app
    scope = {
        "type": "http", "method": "GET", "path": path, "raw_path": path.encode(), "root_path": "", "scheme": "http",
        "query_string": f"token={TOKEN}".encode(), "headers": [(b"host", b"127.0.0.1:8767")],
        "server": ("127.0.0.1", 8767), "client": ("127.0.0.1", 50000),
    }
    sent: list[dict] = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    assert sent[0]["status"] == 303
    return dict(sent[0]["headers"])[b"location"].decode()


@pytest.mark.parametrize("path", ["//evil.example/x", "///evil.example", "//evil.example"])
def test_the_first_load_never_sends_the_browser_to_another_site(path):
    location = _location_of_the_first_load(path)

    assert location.startswith("/") and not location.startswith("//") and "://" not in location


@pytest.mark.parametrize("given", ["wrong", "año"])
def test_a_wrong_token_gives_no_cookie(given):
    client = _client(TOKEN)

    response = client.get("/", params={"token": given}, follow_redirects=False)

    assert "set-cookie" not in response.headers
    assert client.get("/api/settings").status_code == 401


def test_the_log_does_not_say_the_token():
    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s"', ("127.0.0.1", "GET", f"/?token={TOKEN}"), None)

    access.HideToken().filter(record)

    assert TOKEN not in record.getMessage()


def test_every_route_of_the_app_is_under_the_part_the_cookie_guards():
    # Here and not above: importing the app configures logging, which would change it for the tests collected after.
    from wildintel_publisher.web.main import app

    assert not [path for path in app.openapi()["paths"] if not path.startswith("/api/")]


def test_the_web_app_refuses_another_host():
    from wildintel_publisher.web.main import app

    assert TestClient(app, base_url="http://evil.example").get("/api/health").status_code == 400


@pytest.mark.parametrize("site", ["same-site", "cross-site"])
def test_with_a_token_a_change_from_another_origin_is_refused_whatever_it_says_of_itself(site):
    client = _client(TOKEN)
    client.get("/", params={"token": TOKEN})

    response = client.put("/api/settings", headers={"Sec-Fetch-Site": site})

    assert (response.status_code, _kind(response)) == (403, "not-same-origin")
    assert client.put("/api/settings", headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200
    assert client.get("/api/settings", headers={"Sec-Fetch-Site": site}).status_code == 200      # reading changes nothing


@pytest.mark.parametrize("path", ["/openapi.json", "/docs", "/redoc"])
def test_the_description_of_the_api_asks_for_the_cookie(path):
    client = _client(TOKEN)

    assert client.get(path).status_code == 401
    client.get("/", params={"token": TOKEN})
    assert client.get(path).status_code == 200


def test_no_answer_is_handed_to_a_page_of_another_origin():
    for response in (_client().get("/api/settings"), _client(TOKEN).get("/api/settings")):
        assert response.headers["cross-origin-resource-policy"] == "same-origin"


def test_a_websocket_asks_for_the_cookie():
    client = _client(TOKEN)

    with pytest.raises(WebSocketDisconnect) as refused, client.websocket_connect("/api/socket"):
        pass

    assert refused.value.code == 1008


def _status_of(path: str, headers: list[tuple[bytes, bytes]], root_path: str = "") -> int:
    """What the app answers to a request as it is written, with a token."""
    scope = {
        "type": "http", "method": "GET", "path": path, "raw_path": path.encode(), "root_path": root_path, "scheme": "http",
        "query_string": b"", "headers": [(b"host", b"127.0.0.1:8767"), *headers], "server": ("127.0.0.1", 8767),
        "client": ("127.0.0.1", 50000),
    }
    sent: list[dict] = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        sent.append(message)

    asyncio.run(_client(TOKEN).app(scope, receive, send))
    return sent[0]["status"]


def test_a_cookie_with_other_characters_is_refused_not_an_error():
    assert _status_of("/api/settings", [(b"cookie", access.cookie_name(8767).encode() + b"=\xf1")]) == 401


def test_the_prefix_of_the_server_does_not_hide_the_api():
    assert _status_of("/x/api/settings", [], root_path="/x") == 401


def test_the_cookie_of_another_port_is_refused():
    client = _client(TOKEN)
    client.cookies.set(access.cookie_name(9999), TOKEN)

    assert client.get("/api/settings").status_code == 401


def test_only_reading_the_page_trades_the_token_for_a_cookie():
    response = _client(TOKEN).put("/api/settings", params={"token": TOKEN})

    assert response.status_code == 401 and "set-cookie" not in response.headers


def test_a_websocket_with_the_cookie_is_taken():
    app = FastAPI()

    @app.websocket("/ws")
    async def ws(websocket: WebSocket) -> None:
        await websocket.accept()
        await websocket.send_json({"ws": "data"})
        await websocket.close()

    app.add_middleware(access.LocalAccess, allowed_hosts=["127.0.0.1"], token=lambda: TOKEN)
    client = TestClient(app, base_url=APP)

    # The test client says a WebSocket reaches port 80: the cookie is the one of that port.
    with client.websocket_connect("/ws", headers={"host": "127.0.0.1:8767", "cookie": f"{access.cookie_name(80)}={TOKEN}"}) as socket:
        assert socket.receive_json() == {"ws": "data"}


def test_the_log_hides_the_token_in_arguments_given_by_name():
    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, "%(address)s", ({"address": f"/?token={TOKEN}"},), None)

    access.HideToken().filter(record)

    assert TOKEN not in record.getMessage()
