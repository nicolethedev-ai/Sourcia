from uuid import uuid4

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


def _new_job() -> str:
    return repo.save_job("JD thử nghiệm quyết định", ExtractionResult(extraction=JDExtraction()))


def _delete_job(job_id: str):
    with get_conn() as conn:
        conn.execute("DELETE FROM jobs WHERE id = %s", (job_id,))


def test_decision_roundtrip_via_api_prefix():
    job_id = _new_job()
    cand_id = str(repo.list_candidates(limit=1)[0]["id"])
    base = f"/api/jobs/{job_id}/decisions"
    try:
        assert client.put(f"{base}/{cand_id}", json={"decision": "shortlisted"}).status_code == 200
        assert client.get(base).json() == {cand_id: "shortlisted"}

        client.put(f"{base}/{cand_id}", json={"decision": "rejected"})   # đổi ý
        assert client.get(base).json() == {cand_id: "rejected"}

        assert client.delete(f"{base}/{cand_id}").status_code == 204
        assert client.get(base).json() == {}
        assert client.delete(f"{base}/{cand_id}").status_code == 204    # xoá lại vẫn ổn
    finally:
        _delete_job(job_id)


def test_decision_for_unknown_candidate_is_404():
    job_id = _new_job()
    try:
        r = client.put(f"/jobs/{job_id}/decisions/{uuid4()}", json={"decision": "shortlisted"})
        assert r.status_code == 404
    finally:
        _delete_job(job_id)


def test_invalid_decision_is_rejected():
    job_id = _new_job()
    cand_id = str(repo.list_candidates(limit=1)[0]["id"])
    try:
        r = client.put(f"/jobs/{job_id}/decisions/{cand_id}", json={"decision": "hired"})
        assert r.status_code == 422
    finally:
        _delete_job(job_id)


def test_ranking_orders_passed_gate_first():
    job_id = _new_job()
    cands = repo.all_candidates_full()[:3]
    try:
        with get_conn() as conn:
            rows = [(job_id, str(cands[0]["id"]), 90.0, 1.0, "failed"),
                    (job_id, str(cands[1]["id"]), 40.0, 1.0, "passed"),
                    (job_id, str(cands[2]["id"]), None, 0.0, "unknown")]
            for job, cid, total, cov, gate in rows:
                conn.execute(
                    "INSERT INTO scores (job_id, candidate_id, total, coverage, gate, criteria) "
                    "VALUES (%s, %s, %s, %s, %s, '{}'::jsonb)", (job, cid, total, cov, gate))
        gates = [r["gate"] for r in repo.get_ranking(job_id)]
        assert gates == ["passed", "unknown", "failed"]
    finally:
        _delete_job(job_id)