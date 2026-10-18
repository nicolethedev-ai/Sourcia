from psycopg.types.json import Jsonb

from app.db import get_conn
from app.schemas import ExtractionResult
from app.scoring import CandidateScore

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

def save_scores(job_id: str, scores: list[CandidateScore]) -> int:
    rows = [
        (job_id, s.candidate_id, s.total, s.coverage, s.gate,
         Jsonb({k: v.model_dump() for k, v in s.criteria.items()}),
         Jsonb(s.flags), Jsonb(s.must_have_missing))
        for s in scores
    ]
    with get_conn() as conn:
        conn.execute("DELETE FROM scores WHERE job_id = %s", (job_id,))
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO scores (job_id, candidate_id, total, coverage, gate, criteria, "
                "flags, must_have_missing) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", rows)
    return len(rows)


def get_ranking(job_id: str, limit: int = 20) -> list[dict]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT s.candidate_id, c.full_name, c.headline, s.total, s.coverage, s.gate, "
            "s.flags, s.criteria "
            "FROM scores s JOIN candidates c ON c.id = s.candidate_id "
            # "WHERE s.job_id = %s ORDER BY s.total DESC NULLS LAST LIMIT %s",
            "WHERE s.job_id = %s "
            "ORDER BY CASE s.gate WHEN 'passed' THEN 0 WHEN 'unknown' THEN 1 ELSE 2 END, "
            "s.total DESC NULLS LAST, c.full_name LIMIT %s",
            (job_id, limit),
        ).fetchall()


def save_confirmed(job_id: str, extraction: dict) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE jobs SET confirmed_extraction = %s, status = 'confirmed' WHERE id = %s",
            (Jsonb(extraction), job_id),
        )


def all_candidate_ids() -> list[str]:
    with get_conn() as conn:
        return [str(r["id"]) for r in conn.execute("SELECT id FROM candidates")]


def candidates_by_ids(ids: list[str]) -> list[dict]:
    """Ứng viên kèm lịch sử làm việc, chỉ cho các id được yêu cầu."""
    if not ids:
        return []
    with get_conn() as conn:
        cands = conn.execute(
            "SELECT id, full_name, headline, location_city, availability, summary "
            "FROM candidates WHERE id = ANY(%s::uuid[]) ORDER BY full_name",
            (ids,),
        ).fetchall()
        exps = conn.execute(
            "SELECT candidate_id, company, title, start_date, end_date, description, skills "
            "FROM experiences WHERE candidate_id = ANY(%s::uuid[]) ORDER BY start_date DESC",
            (ids,),
        ).fetchall()
    by_candidate: dict = {}
    for e in exps:
        by_candidate.setdefault(e["candidate_id"], []).append(e)
    for c in cands:
        c["experiences"] = by_candidate.get(c["id"], [])
    return cands

def set_decision(job_id: str, candidate_id: str, decision: str, note: str | None = None) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO decisions (job_id, candidate_id, decision, note) "
            "VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (job_id, candidate_id) DO UPDATE "
            "SET decision = EXCLUDED.decision, note = EXCLUDED.note, decided_at = now()",
            (job_id, candidate_id, decision, note),
        )


def clear_decision(job_id: str, candidate_id: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM decisions WHERE job_id = %s AND candidate_id = %s",
            (job_id, candidate_id),
        )
        return cur.rowcount > 0


def list_decisions(job_id: str) -> dict[str, str]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT candidate_id, decision FROM decisions WHERE job_id = %s", (job_id,)
        ).fetchall()
    return {str(r["candidate_id"]): r["decision"] for r in rows}

