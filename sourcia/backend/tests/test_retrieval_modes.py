import pytest

from app import deps
from app.schemas import JDExtraction


def test_retrieve_all(monkeypatch):
    monkeypatch.setattr(deps, "RETRIEVAL_MODE", "all")
    monkeypatch.setattr(deps.repo, "all_candidate_ids", lambda: ["a", "b"])
    assert deps._retrieve(JDExtraction()) == ["a", "b"]


def test_retrieve_pgvector(monkeypatch):
    monkeypatch.setattr(deps, "RETRIEVAL_MODE", "pgvector")
    monkeypatch.setattr("app.embeddings.embed_text", lambda text: ([0.1, 0.2], 3))
    monkeypatch.setattr(deps.repo, "search_by_vector",
                        lambda vector, k: [{"candidate_id": "x"}, {"candidate_id": "y"}])
    assert deps._retrieve(JDExtraction(job_title="AI Engineer")) == ["x", "y"]


def test_unknown_mode_fails_loudly(monkeypatch):
    monkeypatch.setattr(deps, "RETRIEVAL_MODE", "magic")
    with pytest.raises(ValueError, match="RETRIEVAL_MODE"):
        deps._retrieve(JDExtraction())