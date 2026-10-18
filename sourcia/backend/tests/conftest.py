import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from app.graph import Deps, build_graph
from app.main import app, graph_dep
from app.schemas import ExtractionResult, JDExtraction, Requirement
from app.scoring import CandidateScore


def make_deps(calls: dict) -> Deps:
    def extract(text):
        return ExtractionResult(extraction=JDExtraction(
            job_title="AI Engineer", min_years_experience=3, locations=["Hà Nội"],
            requirements=[Requirement(skill="Python", kind="must_have", evidence="Python")]))

    def retrieve(ex):
        calls["retrieve"] = True
        return ["a"]

    def score(ex, ids):
        calls["score_ex"] = ex
        return [CandidateScore(candidate_id="a", full_name="A", total=80.0, coverage=1.0,
                               gate="passed", must_have_missing=[], criteria={}, flags=[])]

    return Deps(
        extract=extract,
        save_job=lambda text, result: "job-1",
        save_confirmed=lambda job_id, ex: calls.setdefault("confirmed", ex),
        retrieve=retrieve,
        score=score,
        save_scores=lambda job_id, ranked: len(ranked),
    )


@pytest.fixture
def calls():
    return {}


@pytest.fixture
def saver():
    return InMemorySaver()


@pytest.fixture
def graph_factory(saver):
    return lambda c: build_graph(make_deps(c), saver)


@pytest.fixture
def graph(calls, graph_factory):
    return graph_factory(calls)


@pytest.fixture
def api(graph, calls):
    app.dependency_overrides[graph_dep] = lambda: graph
    yield TestClient(app), calls
    app.dependency_overrides.clear()