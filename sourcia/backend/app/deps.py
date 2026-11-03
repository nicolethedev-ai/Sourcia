from functools import lru_cache

from app import repo
from app.config import DATABASE_URL, RETRIEVAL_MODE, RETRIEVE_K, DB_CONNECT_TIMEOUT
# from app.extraction import extract_jd
from app import tools
from app.graph import Deps, build_graph
from app.schemas import JDExtraction
from app.scoring import rank_candidates


def _retrieve(ex: JDExtraction) -> list[str]:
    if RETRIEVAL_MODE == "all":
        return repo.all_candidate_ids()
    from app.embeddings import embed_text
    from app.search_index import get_os_client, query_text_from_extraction, search_candidates
    vector, _ = embed_text(query_text_from_extraction(ex))
    hits = search_candidates(get_os_client(), vector, k=RETRIEVE_K)
    return [h["candidate_id"] for h in hits]


def _score(ex: JDExtraction, ids: list[str]):
    return rank_candidates(ex, repo.candidates_by_ids(ids))


def real_deps() -> Deps:
    return Deps(
        # extract=extract_jd,
        extract=tools.parse_jd,
        save_job=repo.save_job,
        save_confirmed=repo.save_confirmed,
        retrieve=_retrieve,
        score=_score,
        save_scores=repo.save_scores,
    )


def make_postgres_saver():
    from langgraph.checkpoint.postgres import PostgresSaver
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool

    pool = ConnectionPool(
        conninfo=DATABASE_URL, min_size=0, max_size=5, max_idle=60, open=True,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row,
                "connect_timeout": DB_CONNECT_TIMEOUT},
    )
    saver = PostgresSaver(pool)
    saver.setup()   # tạo các bảng checkpoint nếu chưa có
    return saver


@lru_cache(maxsize=1)
def get_graph():
    """Đồ thị dùng chung của ứng dụng, trạng thái lưu trong Postgres."""
    return build_graph(real_deps(), make_postgres_saver())