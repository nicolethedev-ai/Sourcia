from psycopg.types.json import Jsonb

from app.db import get_conn
from app.schemas import ExtractionResult


def save_job(raw_text: str, result: ExtractionResult) -> str:
    with get_conn() as conn:
        row = conn.execute(
            "INSERT INTO jobs (raw_text, extraction, unverified_evidence) "
            "VALUES (%s, %s, %s) RETURNING id",
            (raw_text, Jsonb(result.extraction.model_dump()), Jsonb(result.unverified_evidence)),
        ).fetchone()
    return str(row["id"])


def get_job(job_id: str) -> dict | None:
    with get_conn() as conn:
        return conn.execute(
            "SELECT id, raw_text, extraction, unverified_evidence, status, created_at "
            "FROM jobs WHERE id = %s",
            (job_id,),
        ).fetchone()


def list_candidates(location: str | None = None, limit: int = 20, offset: int = 0) -> list[dict]:
    sql = "SELECT id, full_name, headline, location_city, availability FROM candidates"
    params: list = []
    if location:
        sql += " WHERE location_city = %s"
        params.append(location)
    sql += " ORDER BY full_name LIMIT %s OFFSET %s"
    params += [limit, offset]
    with get_conn() as conn:
        return conn.execute(sql, params).fetchall()


def get_candidate(candidate_id: str) -> dict | None:
    with get_conn() as conn:
        cand = conn.execute(
            "SELECT id, full_name, headline, location_city, availability, summary "
            "FROM candidates WHERE id = %s",
            (candidate_id,),
        ).fetchone()
        if cand is None:
            return None
        cand["experiences"] = conn.execute(
            "SELECT company, title, start_date, end_date, description, skills "
            "FROM experiences WHERE candidate_id = %s ORDER BY start_date DESC",
            (candidate_id,),
        ).fetchall()
        
        return cand

def all_candidates_full() -> list[dict]:
    """Toàn bộ ứng viên kèm lịch sử làm việc (dùng để tạo chỉ mục)."""
    with get_conn() as conn:
        cands = conn.execute(
            "SELECT id, full_name, headline, location_city, availability, summary "
            "FROM candidates ORDER BY full_name"
        ).fetchall()
        exps = conn.execute(
            "SELECT candidate_id, company, title, start_date, end_date, description, skills "
            "FROM experiences ORDER BY start_date DESC"
        ).fetchall()
    by_candidate: dict = {}
    for e in exps:
        by_candidate.setdefault(e["candidate_id"], []).append(e)
    for c in cands:
        c["experiences"] = by_candidate.get(c["id"], [])
    return cands