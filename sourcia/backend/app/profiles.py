import hashlib
from collections.abc import Sequence

from app.schemas import JDExtraction


def candidate_profile_text(c: dict) -> str:
    """Văn bản dùng để tạo embedding. CỐ Ý không đưa tên và địa điểm vào."""
    parts = []
    if c.get("headline"):
        parts.append(f"Headline: {c['headline']}")
    if c.get("summary"):
        parts.append(f"Summary: {c['summary']}")
    for e in c.get("experiences", []):
        skills = ", ".join(e["skills"])
        desc = e.get("description") or ""
        parts.append(f"Experience: {e['title']} at {e['company']}. Skills: {skills}. {desc}".strip())
    return "\n".join(parts)


def query_text_from_extraction(ex: JDExtraction) -> str:
    must = [r.skill for r in ex.requirements if r.kind == "must_have"]
    nice = [r.skill for r in ex.requirements if r.kind == "nice_to_have"]
    unclear = [r.skill for r in ex.requirements if r.kind == "unclear"]
    parts = []
    if ex.job_title:
        parts.append(f"Job title: {ex.job_title}")
    if must:
        parts.append("Must have: " + ", ".join(must))
    if nice:
        parts.append("Nice to have: " + ", ".join(nice))
    if unclear:
        parts.append("Also mentioned: " + ", ".join(unclear))
    if ex.domain:
        parts.append(f"Domain: {ex.domain}")
    return ". ".join(parts)


def profile_hash(text: str, model_id: str, dim: int) -> str:
    """Đổi văn bản, model hoặc số chiều thì mã băm đổi, nghĩa là cần tạo embedding lại."""
    return hashlib.sha256(f"{model_id}|{dim}|{text}".encode("utf-8")).hexdigest()


def vector_literal(vector: Sequence[float]) -> str:
    """Chuỗi '[0.1,0.2,...]' để truyền cho Postgres rồi ép kiểu ::vector (không cần thư viện thêm)."""
    return "[" + ",".join(f"{float(x):.8g}" for x in vector) + "]"