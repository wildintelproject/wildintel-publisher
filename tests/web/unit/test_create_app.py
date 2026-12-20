"""``create_app(container)`` makes the app, as in the other apps: one of its own, with its own container."""
from fastapi.testclient import TestClient

from wildintel_publisher.entrypoints import wiring


def test_create_app_makes_an_app_of_its_own_with_the_routes_of_the_app():
    from wildintel_publisher.web.main import app, create_app

    made = create_app(wiring.make_app_container())

    assert made is not app
    assert made.openapi()["paths"].keys() == app.openapi()["paths"].keys()


def test_the_app_it_makes_answers_through_the_container_it_was_given():
    from wildintel_publisher.web.main import create_app

    answer = TestClient(create_app(wiring.make_app_container()), base_url="http://127.0.0.1").get("/api/health")

    assert answer.status_code == 200


def test_a_request_the_access_refuses_is_answered_as_a_problem_by_the_app_it_makes():
    from wildintel_publisher.web.main import create_app

    client = TestClient(create_app(wiring.make_app_container()), base_url="http://evil.example")

    answer = client.get("/api/health")

    assert answer.status_code == 400 and answer.headers["content-type"].startswith("application/problem+json")
