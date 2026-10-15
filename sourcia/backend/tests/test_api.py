from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

SAMPLE_JD = "Senior AI Engineer, 3+ years Python, experience with LLM and vector search."


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_submit_jd_ok():
    r = client.post("/jd", json={"text": SAMPLE_JD})
    assert r.status_code == 201
    body = r.json()
    assert body["chars"] == len(SAMPLE_JD)
    assert body["preview"] == SAMPLE_JD[:80]
    assert body["id"]


def test_submit_jd_too_short():
    r = client.post("/jd", json={"text": "hi"})
    assert r.status_code == 422