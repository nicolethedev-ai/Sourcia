from uuid import uuid4, UUID

from app import repo
from app.extraction import ExtractionError, extract_jd
from app.schemas import ExtractionResult, JDExtraction
from app.scoring import rank_candidates
from app.deps import get_graph
from app.graph import describe
from app import tools

from fastapi import FastAPI, HTTPException, Query, Depends, APIRouter
from fastapi.staticfiles import StaticFiles

from langgraph.types import Command

from psycopg.errors import ForeignKeyViolation

from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field

app = FastAPI(title="Sourcia API", version="0.1.0")
router = APIRouter()

class JDRequest(BaseModel):
    text: str = Field(default="", min_length=20, max_length=20000)

class JDResponse(BaseModel):
    id: str
    chars: int
    preview: str

class ConfirmRequest(BaseModel):
    approve: bool = True
    extraction: JDExtraction | None = None   # nếu người dùng sửa yêu cầu

class DecisionRequest(BaseModel):
    decision: Literal["shortlisted", "rejected"]
    note: str | None = Field(default=None, max_length=500)


@router.get("/health")
def health():
    return {"status": "ok"}


@router.post("/jd", response_model=JDResponse, status_code=201)
def submit_jd(req: JDRequest):
    # Tạm thời chỉ nhận JD và trả lại thông tin cơ bản.
    # Các lab sau sẽ gọi Bedrock để phân tích và lưu vào DB.
    return JDResponse(
        id=str(uuid4()),
        chars=len(req.text),
        preview=req.text[:80],
    )

@router.post("/jd/extract", response_model=ExtractionResult)
def extract(req: JDRequest):
    try:
        return extract_jd(req.text)
    except ExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

@router.post("/jobs", status_code=201)
def create_job(req: JDRequest):
    try:
        result = extract_jd(req.text)
    except ExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    job_id = repo.save_job(req.text, result)
    return {"job_id": job_id, "result": result}


@router.get("/jobs/{job_id}")
def read_job(job_id: UUID):
    job = repo.get_job(str(job_id))
    if job is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy JD")
    return job

@router.post("/jobs/{job_id}/score")
def score_job(job_id: UUID):
    job = repo.get_job(str(job_id))
    if job is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy JD")
    if not job["extraction"]:
        raise HTTPException(status_code=409, detail="JD chưa có kết quả trích xuất")
    ex = JDExtraction.model_validate(job["extraction"])
    ranked = rank_candidates(ex, repo.all_candidates_full())
    repo.save_scores(str(job_id), ranked)
    return {"job_id": str(job_id), "scored": len(ranked)}


@router.get("/jobs/{job_id}/ranking")
def read_ranking(job_id: UUID, limit: int = Query(20, ge=1, le=100)):
    return repo.get_ranking(str(job_id), limit)


@router.get("/candidates")
def read_candidates(
    location: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    return repo.list_candidates(location, limit, offset)


@router.get("/candidates/{candidate_id}")
def read_candidate(candidate_id: UUID):
    cand = repo.get_candidate(str(candidate_id))
    if cand is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy ứng viên")
    return cand

def graph_dep():
    return get_graph()

def _config(search_id) -> dict:
    return {"configurable": {"thread_id": str(search_id)}}    

@router.post("/searches", status_code=201)
def start_search(req: JDRequest, graph=Depends(graph_dep)):
    search_id = uuid4()
    try:
        graph.invoke({"jd_text": req.text}, _config(search_id))
    except ExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return {"search_id": str(search_id), **describe(graph, _config(search_id))}


@router.get("/searches/{search_id}")
def read_search(search_id: UUID, graph=Depends(graph_dep)):
    view = describe(graph, _config(search_id))
    if view is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lượt tìm kiếm")
    return {"search_id": str(search_id), **view}


@router.post("/searches/{search_id}/confirm")
def confirm_search(search_id: UUID, req: ConfirmRequest, graph=Depends(graph_dep)):
    config = _config(search_id)
    view = describe(graph, config)
    if view is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lượt tìm kiếm")
    if view["status"] != "awaiting_confirmation":
        raise HTTPException(status_code=409,
                            detail=f"Không thể xác nhận, trạng thái hiện tại: {view['status']}")
    payload = {"approve": req.approve,
               "extraction": req.extraction.model_dump() if req.extraction else None}
    graph.invoke(Command(resume=payload), config)
    return {"search_id": str(search_id), **describe(graph, config)}



@router.get("/jobs/{job_id}/decisions")
def read_decisions(job_id: UUID):
    return repo.list_decisions(str(job_id))


@router.put("/jobs/{job_id}/decisions/{candidate_id}")
def put_decision(job_id: UUID, candidate_id: UUID, req: DecisionRequest):
    try:
        repo.set_decision(str(job_id), str(candidate_id), req.decision, req.note)
    except ForeignKeyViolation:
        raise HTTPException(status_code=404, detail="Không tìm thấy JD hoặc ứng viên")
    return {"job_id": str(job_id), "candidate_id": str(candidate_id),
            "decision": req.decision}


@router.delete("/jobs/{job_id}/decisions/{candidate_id}", status_code=204)
def delete_decision(job_id: UUID, candidate_id: UUID):
    repo.clear_decision(str(job_id), str(candidate_id))


# Mọi route phải được khai báo xong trước khi include.
app.include_router(router)                                         # /health, /searches, ...
app.include_router(router, prefix="/api", include_in_schema=False)  # /api/health, /api/searches, ...

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.is_dir():
    # Phải đặt CUỐI CÙNG: mount ở "/" sẽ nhận mọi đường dẫn chưa khớp route nào.
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="ui")


@router.post("/jd/parse", response_model=ExtractionResult)
def parse_with_tools(req: JDRequest):
    """Giống /jd/extract nhưng đi qua tầng tools (TOOL_MODE=local hoặc lambda). Không cần DB."""
    try:
        return tools.parse_jd(req.text)
    except ExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

