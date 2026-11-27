from opensearchpy import OpenSearch, helpers

from app.config import EMBEDDING_DIM, INDEX_NAME, OPENSEARCH_URL
from app.schemas import JDExtraction


def get_os_client() -> OpenSearch:
    return OpenSearch(hosts=[OPENSEARCH_URL], timeout=10)


def index_body(dim: int) -> dict:
    return {
        "settings": {"index": {"knn": True, "number_of_shards": 1, "number_of_replicas": 0}},
        "mappings": {
            "properties": {
                "candidate_id": {"type": "keyword"},
                "full_name": {"type": "text"},
                "headline": {"type": "text"},
                "location_city": {"type": "keyword"},
                "availability": {"type": "keyword"},
                "skills": {"type": "keyword"},
                "profile_text": {"type": "text"},
                "embedding": {
                    "type": "knn_vector",
                    "dimension": dim,
                    "method": {"name": "hnsw", "space_type": "cosinesimil", "engine": "lucene"},
                },
            }
        },
    }


def ensure_index(client, index_name: str = INDEX_NAME, dim: int = EMBEDDING_DIM,
                 recreate: bool = False) -> None:
    exists = client.indices.exists(index=index_name)
    if exists and recreate:
        client.indices.delete(index=index_name)
        exists = False
    if not exists:
        client.indices.create(index=index_name, body=index_body(dim))


# def candidate_profile_text(c: dict) -> str:
#     """Văn bản dùng để tạo embedding. CỐ Ý không đưa tên và địa điểm vào."""
#     parts = []
#     if c.get("headline"):
#         parts.append(f"Headline: {c['headline']}")
#     if c.get("summary"):
#         parts.append(f"Summary: {c['summary']}")
#     for e in c.get("experiences", []):
#         skills = ", ".join(e["skills"])
#         desc = e.get("description") or ""
#         parts.append(f"Experience: {e['title']} at {e['company']}. Skills: {skills}. {desc}".strip())
#     return "\n".join(parts)


def candidate_doc(c: dict, vector: list[float], text: str) -> dict:
    skills = sorted({s for e in c.get("experiences", []) for s in e["skills"]})
    return {
        "candidate_id": str(c["id"]),
        "full_name": c["full_name"],
        "headline": c["headline"],
        "location_city": c["location_city"],
        "availability": c["availability"],
        "skills": skills,
        "profile_text": text,
        "embedding": vector,
    }


def bulk_index(client, docs: list[dict], index_name: str = INDEX_NAME) -> int:
    actions = [{"_index": index_name, "_id": d["candidate_id"], "_source": d} for d in docs]
    ok, _ = helpers.bulk(client, actions, refresh=True)
    return ok


def search_candidates(client, vector: list[float], k: int = 10, location: str | None = None,
                      index_name: str = INDEX_NAME) -> list[dict]:
    knn: dict = {"vector": vector, "k": k}
    if location:
        knn["filter"] = {"term": {"location_city": location}}
    body = {
        "size": k,
        "_source": {"excludes": ["embedding", "profile_text"]},
        "query": {"knn": {"embedding": knn}},
    }
    hits = client.search(index=index_name, body=body)["hits"]["hits"]
    return [
        {
            "candidate_id": h["_source"]["candidate_id"],
            "full_name": h["_source"]["full_name"],
            "headline": h["_source"]["headline"],
            "location_city": h["_source"]["location_city"],
            "skills": h["_source"]["skills"],
            "score": h["_score"],
        }
        for h in hits
    ]


# def query_text_from_extraction(ex: JDExtraction) -> str:
#     must = [r.skill for r in ex.requirements if r.kind == "must_have"]
#     nice = [r.skill for r in ex.requirements if r.kind == "nice_to_have"]
#     unclear = [r.skill for r in ex.requirements if r.kind == "unclear"]
#     parts = []
#     if ex.job_title:
#         parts.append(f"Job title: {ex.job_title}")
#     if must:
#         parts.append("Must have: " + ", ".join(must))
#     if nice:
#         parts.append("Nice to have: " + ", ".join(nice))
#     if unclear:
#         parts.append("Also mentioned: " + ", ".join(unclear))
#     if ex.domain:
#         parts.append(f"Domain: {ex.domain}")
#     return ". ".join(parts)