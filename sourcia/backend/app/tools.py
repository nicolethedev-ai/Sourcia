import json
import logging

import boto3
from botocore.config import Config
from pydantic import ValidationError

from app.config import AWS_PROFILE, AWS_REGION, PARSE_JD_FUNCTION, TOOL_MODE
from app.extraction import ExtractionError, extract_jd
from app.schemas import ExtractionResult

logger = logging.getLogger("sourcia.tools")


class ToolError(ExtractionError):
    """Lỗi hạ tầng khi gọi tool (Lambda lỗi, timeout...)."""


def _lambda_client():
    session = boto3.Session(profile_name=AWS_PROFILE, region_name=AWS_REGION)
    return session.client(
        "lambda",
        config=Config(connect_timeout=5, read_timeout=70,
                      retries={"max_attempts": 2, "mode": "standard"}),
    )


def invoke_lambda(function_name: str, payload: dict, client=None) -> dict:
    client = client or _lambda_client()
    response = client.invoke(
        FunctionName=function_name,
        InvocationType="RequestResponse",
        Payload=json.dumps(payload, default=str, ensure_ascii=False).encode("utf-8"),
    )
    request_id = response.get("ResponseMetadata", {}).get("RequestId")
    body = json.loads(response["Payload"].read())
    if response.get("FunctionError"):
        logger.error(json.dumps({"event": "lambda_function_error", "function": function_name,
                                 "request_id": request_id}))
        raise ToolError(f"Lambda {function_name} lỗi: "
                        f"{body.get('errorType')}: {body.get('errorMessage')}")
    logger.info(json.dumps({"event": "lambda_ok", "function": function_name,
                            "request_id": request_id}))
    return body


def parse_jd(jd_text: str, correlation_id: str | None = None, client=None,
             mode: str | None = None) -> ExtractionResult:
    """Trích xuất JD. Cùng một giao diện cho chế độ local và Lambda."""
    if (mode or TOOL_MODE) != "lambda":
        return extract_jd(jd_text)

    body = invoke_lambda(PARSE_JD_FUNCTION,
                         {"jd_text": jd_text, "correlation_id": correlation_id}, client)
    if not body.get("ok"):
        error = body.get("error", {})
        raise ExtractionError(error.get("message", "Lambda trả lỗi không rõ"))
    try:
        return ExtractionResult.model_validate(body["result"])
    except (KeyError, ValidationError) as exc:
        raise ExtractionError(f"Lambda trả dữ liệu sai schema: {exc}") from exc