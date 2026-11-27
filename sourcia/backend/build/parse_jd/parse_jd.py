import json
import logging

from app.extraction import ExtractionError, extract_jd

logger = logging.getLogger("sourcia.parse_jd")
logger.setLevel(logging.INFO)

MIN_CHARS = 20
MAX_CHARS = 20000


def _error(code: str, message: str) -> dict:
    return {"ok": False, "error": {"code": code, "message": message}}


def handler(event, context):
    request_id = getattr(context, "aws_request_id", "local")
    correlation_id = (event or {}).get("correlation_id") if isinstance(event, dict) else None

    text = event.get("jd_text") if isinstance(event, dict) else None
    if not isinstance(text, str) or not (MIN_CHARS <= len(text) <= MAX_CHARS):
        logger.warning(json.dumps({"event": "invalid_input", "request_id": request_id,
                                   "correlation_id": correlation_id}))
        return _error("invalid_input",
                      f"jd_text phải là chuỗi dài {MIN_CHARS}-{MAX_CHARS} ký tự")

    try:
        result = extract_jd(text)
    except ExtractionError as exc:
        logger.warning(json.dumps({"event": "extraction_error", "request_id": request_id,
                                   "correlation_id": correlation_id, "error": str(exc)}))
        return _error("extraction_error", str(exc))

    # CHỈ ghi số liệu, KHÔNG ghi nội dung JD vào log.
    logger.info(json.dumps({
        "event": "parse_jd_done", "request_id": request_id, "correlation_id": correlation_id,
        "chars": len(text), "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "unverified_evidence": len(result.unverified_evidence),
    }))
    return {"ok": True, "result": result.model_dump()}