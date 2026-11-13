import pytest

from app import repo
from app.db import get_conn
from app.profiles import vector_literal


def _pgvector_ready() -> bool:
    try:
        with get_conn() as conn:
            row = conn.execute("SELECT to_regclass('candidate_embeddings') AS t").fetchone()
            return row["t"] is not None
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _pgvector_ready(),
                                reason="Postgres chưa có pgvector hoặc chưa chạy migration 005")


def _vec(*head: float) -> list[float]:
    return list(head) + [0.0] * (512 - len(head))


def test_search_orders_by_similarity_and_filters_by_city():
    ids: list[str] = []
    cases = [("TEST-A", "TestCity", _vec(1.0)), ("TEST-B", "TestCity", _vec(0.9, 0.1)),
             ("TEST-C", "TestCity", _vec(0.0, 1.0)), ("TEST-D", "OtherCity", _vec(1.0))]
    try:
        with get_conn() as conn:
            for name, city, vec in cases:
                row = conn.execute("INSERT INTO candidates (full_name, location_city) "
                                   "VALUES (%s, %s) RETURNING id", (name, city)).fetchone()
                ids.append(str(row["id"]))
                conn.execute("INSERT INTO candidate_embeddings (candidate_id, model_id, profile_hash, embedding) "
                             "VALUES (%s, 'test', 'h', %s::vector)", (row["id"], vector_literal(vec)))
        hits = repo.search_by_vector(_vec(1.0), k=10, location="TestCity")
        assert [h["full_name"] for h in hits] == ["TEST-A", "TEST-B", "TEST-C"]
        assert hits[0]["similarity"] > hits[1]["similarity"] > hits[2]["similarity"]
    finally:
        with get_conn() as conn:
            conn.execute("DELETE FROM candidates WHERE id = ANY(%s::uuid[])", (ids,))