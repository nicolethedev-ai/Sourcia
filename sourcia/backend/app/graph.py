from dataclasses import dataclass
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.schemas import ExtractionResult, JDExtraction
from app.scoring import CandidateScore

TOP_N = 20


class SearchState(TypedDict, total=False):
    jd_text: str
    job_id: str
    extraction: dict               # bản AI đề xuất
    unverified_evidence: list[str]
    cancelled: bool
    confirmed: dict                # bản người dùng đã xác nhận
    candidate_ids: list[str]
    ranking: list[dict]            # gọn: chỉ id, tên, điểm, độ tin cậy, gate
    status: str


@dataclass
class Deps:
    """Các hàm có tác dụng phụ, tách riêng để test có thể thay bằng hàm giả."""
    extract: Callable[[str], ExtractionResult]
    save_job: Callable[[str, ExtractionResult], str]
    save_confirmed: Callable[[str, dict], None]
    retrieve: Callable[[JDExtraction], list[str]]
    score: Callable[[JDExtraction, list[str]], list[CandidateScore]]
    save_scores: Callable[[str, list[CandidateScore]], int]


def build_graph(deps: Deps, checkpointer):
    def analyze_jd(state: SearchState) -> dict:
        result = deps.extract(state["jd_text"])
        job_id = deps.save_job(state["jd_text"], result)
        return {
            "job_id": job_id,
            "extraction": result.extraction.model_dump(),
            "unverified_evidence": result.unverified_evidence,
            "status": "awaiting_confirmation",
        }

    def confirm_requirements(state: SearchState) -> dict:
        # CHÚ Ý: khi chạy tiếp, cả hàm này chạy lại từ đầu.
        # Không đặt tác vụ có tác dụng phụ (ghi DB, gọi Bedrock) ở đây.
        decision = interrupt({
            "type": "confirm_requirements",
            "job_id": state["job_id"],
            "extraction": state["extraction"],
            "unverified_evidence": state["unverified_evidence"],
        })
        if not decision.get("approve", True):
            return {"cancelled": True, "status": "cancelled"}
        chosen = decision.get("extraction") or state["extraction"]
        return {"confirmed": JDExtraction.model_validate(chosen).model_dump(),
                "status": "confirmed"}

    def save_confirmed(state: SearchState) -> dict:
        deps.save_confirmed(state["job_id"], state["confirmed"])
        return {"status": "confirmed_saved"}

    def retrieve(state: SearchState) -> dict:
        ex = JDExtraction.model_validate(state["confirmed"])
        return {"candidate_ids": deps.retrieve(ex), "status": "retrieved"}

    def score(state: SearchState) -> dict:
        ex = JDExtraction.model_validate(state["confirmed"])
        ranked = deps.score(ex, state["candidate_ids"])
        deps.save_scores(state["job_id"], ranked)
        compact = [
            {"candidate_id": s.candidate_id, "full_name": s.full_name, "total": s.total,
             "coverage": s.coverage, "gate": s.gate}
            for s in ranked[:TOP_N]
        ]
        return {"ranking": compact, "status": "done"}

    g = StateGraph(SearchState)
    g.add_node("analyze_jd", analyze_jd)
    g.add_node("confirm_requirements", confirm_requirements)
    g.add_node("save_confirmed", save_confirmed)
    g.add_node("retrieve", retrieve)
    g.add_node("score", score)

    g.add_edge(START, "analyze_jd")
    g.add_edge("analyze_jd", "confirm_requirements")
    g.add_conditional_edges(
        "confirm_requirements",
        lambda s: "stop" if s.get("cancelled") else "go",
        {"go": "save_confirmed", "stop": END},
    )
    g.add_edge("save_confirmed", "retrieve")
    g.add_edge("retrieve", "score")
    g.add_edge("score", END)
    return g.compile(checkpointer=checkpointer)


def describe(graph, config) -> dict | None:
    """Mô tả trạng thái hiện tại của một lượt tìm kiếm; None nếu không tồn tại."""
    snapshot = graph.get_state(config)
    values = snapshot.values
    if not values:
        return None
    for task in snapshot.tasks:
        if task.interrupts:
            return {"status": "awaiting_confirmation", **task.interrupts[0].value}
    if values.get("cancelled"):
        return {"status": "cancelled", "job_id": values.get("job_id")}
    if values.get("status") == "done":
        return {"status": "done", "job_id": values["job_id"],
                "ranking": values.get("ranking", [])}
    return {"status": "running", "job_id": values.get("job_id")}