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


def test_score_and_read_ranking():
    ex = JDExtraction.model_validate({
        "job_title": "AI Engineer", "min_years_experience": 3, "locations": ["Ho Chi Minh City"],
        "requirements": [{"skill": "Python", "kind": "must_have", "evidence": "Python"}],
    })
    job_id = repo.save_job("JD thử nghiệm cho chấm điểm", ExtractionResult(extraction=ex))
    try:
        r = client.post(f"/jobs/{job_id}/score")
        assert r.status_code == 200
        assert r.json()["scored"] >= 40
        ranking = client.get(f"/jobs/{job_id}/ranking", params={"limit": 5}).json()
        assert len(ranking) == 5
        assert ranking[0]["total"] is not None
    finally:
        with get_conn() as conn:
            conn.execute("DELETE FROM jobs WHERE id = %s", (job_id,))