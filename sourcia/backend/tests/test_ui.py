from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_ui_is_served():
    r = client.get("/")
    assert r.status_code == 200
    assert "Sourcia" in r.text


def test_static_assets_are_served():
    assert client.get("/app.js").status_code == 200
    assert client.get("/styles.css").status_code == 200


def test_api_prefix_mirrors_root_routes():
    assert client.get("/health").status_code == 200
    assert client.get("/api/health").status_code == 200