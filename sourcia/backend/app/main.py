from uuid import uuid4 

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.extraction import ExtractionError, extract_jd
from app.schemas import ExtractionResult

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
