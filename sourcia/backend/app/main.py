from uuid import uuid4 

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(title="Sourcia API", version="0.1.0")

class JDRequest(BaseModel):
    text: str = Field(min_length=20, max_length=20000)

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


