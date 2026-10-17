from uuid import uuid4, UUID

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from app import repo
from app.extraction import ExtractionError, extract_jd
from app.schemas import ExtractionResult, JDExtraction
from app.scoring import rank_candidates


app = FastAPI(title="Sourcia API", version="0.1.0")

class JDRequest(BaseModel):
    text: str = Field(default="", min_length=20, max_length=20000)

class JDResponse(BaseModel):
    id: str
    chars: int
    preview: str

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/jd", response_model=JDResponse, status_code=201)
def submit_jd(req: JDRequest):
    # Tạm thời chỉ nhận JD và trả lại thông tin cơ bản.
    # Các lab sau sẽ gọi Bedrock để phân tích và lưu vào DB.
    return JDResponse(
        id=str(uuid4()),
        chars=len(req.text),
        preview=req.text[:80],
    )

@app.post("/jd/extract", response_model=ExtractionResult)
def extract(req: JDRequest):
    try:
        return extract_jd(req.text)
    except ExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

@app.post("/jobs", status_code=201)
def create_job(req: JDRequest):
    try:
        result = extract_jd(req.text)
    except ExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    job_id = repo.save_job(req.text, result)
    return {"job_id": job_id, "result": result}


@app.get("/jobs/{job_id}")
def read_job(job_id: UUID):
    job = repo.get_job(str(job_id))
    if job is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy JD")
    return job

@app.post("/jobs/{job_id}/score")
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


@app.get("/jobs/{job_id}/ranking")
def read_ranking(job_id: UUID, limit: int = Query(20, ge=1, le=100)):
    return repo.get_ranking(str(job_id), limit)


@app.get("/candidates")
def read_candidates(
    location: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    return repo.list_candidates(location, limit, offset)


@app.get("/candidates/{candidate_id}")
def read_candidate(candidate_id: UUID):
    cand = repo.get_candidate(str(candidate_id))
    if cand is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy ứng viên")
    return cand
