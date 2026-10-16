from typing import Literal

from pydantic import BaseModel, Field


class Requirement(BaseModel):
    skill: str = Field(description="Tên kỹ năng hoặc yêu cầu, ngắn gọn")
    kind: Literal["must_have", "nice_to_have", "unclear"] = Field(
        description=(
            "must_have nếu JD nêu rõ là bắt buộc/yêu cầu; "
            "nice_to_have nếu JD nêu rõ là ưu tiên/lợi thế/plus; "
            "unclear nếu JD không đủ rõ để phân biệt"
        )
    )
    evidence: str = Field(
        description="Câu hoặc cụm từ trích NGUYÊN VĂN từ JD làm bằng chứng"
    )


class JDExtraction(BaseModel):
    job_title: str | None = Field(default=None, description="Chức danh nếu JD nêu")
    min_years_experience: int | None = Field(
        default=None,
        description="Số năm kinh nghiệm tối thiểu NẾU JD nêu con số. Không nêu thì để null.",
    )
    locations: list[str] = Field(
        default_factory=list, description="Địa điểm làm việc được nêu trong JD"
    )
    domain: str | None = Field(
        default=None, description="Lĩnh vực/ngành nếu JD nêu rõ"
    )
    requirements: list[Requirement] = Field(default_factory=list)


class ExtractionResult(BaseModel):
    extraction: JDExtraction
    unverified_evidence: list[str] = Field(
        default_factory=list,
        description="Các câu bằng chứng KHÔNG tìm thấy nguyên văn trong JD",
    )
    input_tokens: int = 0
    output_tokens: int = 0