from langgraph.types import Command

from app.graph import describe
from app.schemas import JDExtraction

JD = "Senior AI Engineer, 3+ years Python, LLM experience."
CONFIG = {"configurable": {"thread_id": "t1"}}


def test_pauses_before_retrieval(graph, calls):
    graph.invoke({"jd_text": JD}, CONFIG)
    view = describe(graph, CONFIG)
    assert view["status"] == "awaiting_confirmation"
    assert view["extraction"]["job_title"] == "AI Engineer"
    assert "retrieve" not in calls


def test_approve_without_edit_uses_ai_proposal(graph, calls):
    graph.invoke({"jd_text": JD}, CONFIG)
    graph.invoke(Command(resume={"approve": True}), CONFIG)
    assert describe(graph, CONFIG)["status"] == "done"
    assert calls["score_ex"].min_years_experience == 3


def test_resume_uses_human_edit(graph, calls):
    graph.invoke({"jd_text": JD}, CONFIG)
    edited = JDExtraction(job_title="AI Engineer", min_years_experience=5,
                          locations=["Hà Nội"], requirements=[]).model_dump()
    graph.invoke(Command(resume={"approve": True, "extraction": edited}), CONFIG)
    assert calls["score_ex"].min_years_experience == 5
    assert calls["confirmed"]["min_years_experience"] == 5


def test_cancel_stops_the_flow(graph, calls):
    graph.invoke({"jd_text": JD}, CONFIG)
    graph.invoke(Command(resume={"approve": False}), CONFIG)
    assert describe(graph, CONFIG)["status"] == "cancelled"
    assert "retrieve" not in calls


def test_resume_in_a_new_graph_instance(graph_factory):
    first = graph_factory({})
    first.invoke({"jd_text": JD}, CONFIG)

    calls = {}
    second = graph_factory(calls)          # mô phỏng khởi động lại tiến trình
    second.invoke(Command(resume={"approve": True}), CONFIG)
    assert describe(second, CONFIG)["status"] == "done"
    assert calls["retrieve"]


def test_unknown_thread_has_no_state(graph):
    assert describe(graph, {"configurable": {"thread_id": "nope"}}) is None