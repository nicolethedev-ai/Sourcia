import re

import boto3
from botocore.config import Config

from app.config import AWS_REGION, BEDROCK_MODEL_ID
from app.schemas import ExtractionResult, JDExtraction

SYSTEM_PROMPT = """Bạn trích xuất thông tin có cấu trúc từ Job Description (JD).

Quy tắc bắt buộc:
1. CHỈ dùng thông tin có trong JD. Không suy đoán, không bịa.
2. Thông tin không được nêu thì để null hoặc danh sách rỗng. Đặc biệt: không suy ra số năm kinh nghiệm từ chức danh như "Senior".
3. Mỗi yêu cầu phải có "evidence" là câu trích NGUYÊN VĂN từ JD, không diễn đạt lại.
4. Phân loại: must_have khi JD nêu rõ bắt buộc/yêu cầu/tối thiểu; nice_to_have khi JD nêu rõ ưu tiên/lợi thế/plus/nice to have; unclear khi chỉ nói chung chung (ví dụ "là tốt", "có kinh nghiệm"). Khi phân vân, chọn unclear.
5. Giữ nguyên ngôn ngữ của JD trong các trường văn bản.
Luôn trả kết quả bằng công cụ record_jd."""

TOOL_NAME = "record_jd"


class ExtractionError(Exception):
    pass


def get_client():
    if not BEDROCK_MODEL_ID:
        raise ExtractionError("Chưa đặt biến môi trường BEDROCK_MODEL_ID")
    return boto3.client(
        "bedrock-runtime",
        region_name=AWS_REGION,
        config=Config(
            retries={"max_attempts": 3, "mode": "standard"},
            read_timeout=60,
        ),
    )


def _tool_config() -> dict:
    return {
        "tools": [
            {
                "toolSpec": {
                    "name": TOOL_NAME,
                    "description": "Ghi lại thông tin đã trích xuất từ JD",
                    "inputSchema": {"json": JDExtraction.model_json_schema()},
                }
            }
        ],
        "toolChoice": {"tool": {"name": TOOL_NAME}},
    }


def _find_tool_input(response: dict) -> dict:
    content = response.get("output", {}).get("message", {}).get("content", [])
    for block in content:
        tool_use = block.get("toolUse")
        if tool_use and tool_use.get("name") == TOOL_NAME:
            return tool_use["input"]
    raise ExtractionError("Model không trả về kết quả theo công cụ record_jd")


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def check_evidence(jd_text: str, data: JDExtraction) -> list[str]:
    """Trả về các câu bằng chứng KHÔNG nằm nguyên văn trong JD."""
    haystack = _normalize(jd_text)
    return [
        r.evidence
        for r in data.requirements
        if _normalize(r.evidence) not in haystack
    ]


def extract_jd(jd_text: str, client=None) -> ExtractionResult:
    client = client or get_client()
    response = client.converse(
        modelId=BEDROCK_MODEL_ID,
        system=[{"text": SYSTEM_PROMPT}],
        messages=[{"role": "user", "content": [{"text": jd_text}]}],
        inferenceConfig={"maxTokens": 500, "temperature": 0},
        toolConfig=_tool_config(),
    )

    try:
        data = JDExtraction.model_validate(_find_tool_input(response))
    except ExtractionError:
        raise
    except Exception as exc:  # lỗi validate schema
        raise ExtractionError(f"Kết quả không đúng schema: {exc}") from exc

    usage = response.get("usage", {})
    return ExtractionResult(
        extraction=data,
        unverified_evidence=check_evidence(jd_text, data),
        input_tokens=usage.get("inputTokens", 0),
        output_tokens=usage.get("outputTokens", 0),
    )