import pytest
from fastapi.testclient import TestClient

from app import repo
from app.db import get_conn
from app.main import app
from app.schemas import ExtractionResult, JDExtraction


def _db_available() -> bool:
    try:
        with get_conn():
            return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _db_available(), reason="Postgres local chưa chạy")

client = TestClient(app)


def _make_result() -> ExtractionResult:
    return ExtractionResult(
        extraction=JDExtraction(job_title="Test Engineer", min_years_experience=3, locations=["Hà Nội"]),
        unverified_evidence=[],
        input_tokens=10,
        output_tokens=5,
    )


def _delete_job(job_id: str):
    with get_conn() as conn:
        conn.execute("DELETE FROM jobs WHERE id = %s", (job_id,))


def test_seed_loaded():
    assert len(repo.list_candidates(limit=100)) >= 40, "Chạy: python -m scripts.seed_candidates"


def test_job_roundtrip():
    job_id = repo.save_job("JD thử nghiệm đủ dài để lưu", _make_result())
    try:
        job = repo.get_job(job_id)
        assert job["status"] == "draft"
        assert job["extraction"]["min_years_experience"] == 3
    finally:
        _delete_job(job_id)


def test_candidate_detail_has_sorted_experiences():
    first = repo.list_candidates(limit=1)[0]
    cand = repo.get_candidate(str(first["id"]))
    starts = [e["start_date"] for e in cand["experiences"]]
    assert starts == sorted(starts, reverse=True)


def test_candidate_without_experience_returns_empty_list():
    people = repo.list_candidates(limit=100)
    huy = next(p for p in people if p["full_name"] == "Phạm Gia Huy")
    cand = repo.get_candidate(str(huy["id"]))
    assert cand["experiences"] == []


def test_api_create_job_with_fake_extraction(monkeypatch):
    monkeypatch.setattr("app.main.extract_jd", lambda text: _make_result())
    r = client.post("/jobs", json={"text": "Senior AI Engineer, 3+ years Python, LLM experience."})
    assert r.status_code == 201
    job_id = r.json()["job_id"]
    try:
        assert client.get(f"/jobs/{job_id}").status_code == 200
    finally:
        _delete_job(job_id)


def test_api_candidate_not_found():
    r = client.get("/candidates/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
    