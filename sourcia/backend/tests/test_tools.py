import io
import json

import pytest

from app import tools
from app.extraction import ExtractionError
from app.schemas import ExtractionResult, JDExtraction

JD = "Senior AI Engineer, 3+ years Python, LLM experience."


class FakeLambda:
    def __init__(self, body, function_error=None):
        self.body, self.function_error, self.calls = body, function_error, []

    def invoke(self, **kwargs):
        self.calls.append(kwargs)
        response = {"Payload": io.BytesIO(json.dumps(self.body).encode()),
                    "ResponseMetadata": {"RequestId": "req-1"}}
        if self.function_error:
            response["FunctionError"] = self.function_error
        return response


def _ok_body():
    result = ExtractionResult(extraction=JDExtraction(job_title="AI Engineer"),
                              input_tokens=5, output_tokens=3)
    return {"ok": True, "result": result.model_dump()}


def test_local_mode_calls_extract_jd(monkeypatch):
    expected = ExtractionResult(extraction=JDExtraction(job_title="Local"))
    monkeypatch.setattr(tools, "extract_jd", lambda text: expected)
    assert tools.parse_jd(JD, mode="local").extraction.job_title == "Local"


def test_lambda_mode_returns_validated_result():
    client = FakeLambda(_ok_body())
    result = tools.parse_jd(JD, correlation_id="s-1", client=client, mode="lambda")
    assert result.extraction.job_title == "AI Engineer"
    call = client.calls[0]
    assert call["FunctionName"] == tools.PARSE_JD_FUNCTION
    sent = json.loads(call["Payload"])
    assert sent["jd_text"] == JD and sent["correlation_id"] == "s-1"


def test_lambda_business_error_becomes_extraction_error():
    client = FakeLambda({"ok": False, "error": {"code": "extraction_error", "message": "hỏng"}})
    with pytest.raises(ExtractionError, match="hỏng"):
        tools.parse_jd(JD, client=client, mode="lambda")


def test_lambda_function_error_becomes_tool_error():
    client = FakeLambda({"errorType": "ClientError", "errorMessage": "AccessDenied"},
                        function_error="Unhandled")
    with pytest.raises(tools.ToolError, match="AccessDenied"):
        tools.parse_jd(JD, client=client, mode="lambda")


def test_tool_error_is_an_extraction_error():
    assert issubclass(tools.ToolError, ExtractionError)   # API vẫn trả 502


def test_lambda_malformed_result_is_rejected():
    client = FakeLambda({"ok": True, "result": {"extraction": {"min_years_experience": "abc"}}})
    with pytest.raises(ExtractionError, match="sai schema"):
        tools.parse_jd(JD, client=client, mode="lambda")