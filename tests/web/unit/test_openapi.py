"""The description of the API (/openapi.json, behind /docs) can be built."""


def test_the_api_describes_every_route():
    """An annotation FastAPI cannot resolve only shows here: the routes still answer, /openapi.json does not."""
    from wildintel_publisher.web.main import app

    paths = app.openapi()["paths"]

    assert "/api/publish/start" in paths
    assert "/api/settings" in {path.rstrip("/") for path in paths} or any(p.startswith("/api/settings/") for p in paths)
