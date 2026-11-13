import io
import json

import pytest

from app.config import EMBEDDING_DIM
from app.embeddings import EmbeddingError, embed_text
from app.schemas import JDExtraction
from app.search_index import (bulk_index, 
    # candidate_profile_text, 
    ensure_index,
    get_os_client, index_body, search_candidates)

from app.profiles import candidate_profile_text, query_text_from_extraction  # noqa: F401


class FakeBedrock:
    def __init__(self, vector):
        self.vector = vector

    def invoke_model(self, **kwargs):
        body = json.dumps({"embedding": self.vector, "inputTextTokenCount": 7}).encode()
        return {"body": io.BytesIO(body)}


def test_embed_text_ok():
    vec, tokens = embed_text("hello", client=FakeBedrock([0.1] * EMBEDDING_DIM))
    assert len(vec) == EMBEDDING_DIM
    assert tokens == 7


def test_embed_text_wrong_dimension():
    with pytest.raises(EmbeddingError):
        embed_text("hello", client=FakeBedrock([0.1] * 3))


def test_embed_text_empty():
    with pytest.raises(EmbeddingError):
        embed_text("   ", client=FakeBedrock([0.1] * EMBEDDING_DIM))


CANDIDATE = {
    "full_name": "Nguyễn Văn A",
    "headline": "AI Engineer",
    "summary": "Làm việc với LLM.",
    "experiences": [
        {"title": "AI Engineer", "company": "Lantern AI", "skills": ["Python", "LLM"],
         "description": None},
    ],
}


def test_profile_text_excludes_name():
    text = candidate_profile_text(CANDIDATE)
    assert "Nguyễn Văn A" not in text
    assert "Python" in text and "Lantern AI" in text


def test_profile_text_empty_for_candidate_without_data():
    assert candidate_profile_text({"headline": None, "summary": None, "experiences": []}) == ""


def test_index_body_uses_dimension():
    body = index_body(8)
    assert body["mappings"]["properties"]["embedding"]["dimension"] == 8


def test_query_text_from_extraction():
    ex = JDExtraction.model_validate({
        "job_title": "AI Engineer",
        "domain": "fintech",
        "requirements": [
            {"skill": "Python", "kind": "must_have", "evidence": "Python"},
            {"skill": "LangGraph", "kind": "nice_to_have", "evidence": "LangGraph"},
        ],
    })
    text = query_text_from_extraction(ex)
    assert "Must have: Python" in text
    assert "Nice to have: LangGraph" in text
    assert "fintech" in text


def _os_available() -> bool:
    try:
        get_os_client().info()
        return True
    except Exception:
        return False


def _doc(cid, city, vector):
    return {"candidate_id": cid, "full_name": cid, "headline": "x", "location_city": city,
            "availability": "unknown", "skills": [], "profile_text": "x", "embedding": vector}


@pytest.mark.skipif(not _os_available(), reason="OpenSearch local chưa chạy")
def test_knn_search_and_location_filter():
    client = get_os_client()
    name = "candidates_test"
    ensure_index(client, name, dim=3, recreate=True)
    try:
        bulk_index(client, [
            _doc("a", "Hà Nội", [1.0, 0.0, 0.0]),
            _doc("b", "Hồ Chí Minh", [0.9, 0.1, 0.0]),
            _doc("c", "Hà Nội", [0.0, 1.0, 0.0]),
        ], name)
        hits = search_candidates(client, [1.0, 0.0, 0.0], k=3, index_name=name)
        assert hits[0]["candidate_id"] == "a"
        filtered = search_candidates(client, [1.0, 0.0, 0.0], k=3,
                                     location="Hà Nội", index_name=name)
        assert {h["candidate_id"] for h in filtered} == {"a", "c"}
    finally:
        client.indices.delete(index=name)