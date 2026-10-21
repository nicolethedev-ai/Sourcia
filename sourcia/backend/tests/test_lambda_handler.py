import logging

from app.extraction import ExtractionError
from app.schemas import ExtractionResult, JDExtraction
from lambda_functions import parse_jd as fn

JD = "Senior AI Engineer, 3+ years Python, LLM experience."


def _result():
    return ExtractionResult(extraction=JDExtraction(job_title="AI Engineer"),
                            input_tokens=11, output_tokens=7)


def test_handler_ok(monkeypatch):
    monkeypatch.setattr(fn, "extract_jd", lambda text: _result())
    out = fn.handler({"jd_text": JD}, None)
    assert out["ok"] is True
    assert out["result"]["extraction"]["job_title"] == "AI Engineer"
    assert out["result"]["input_tokens"] == 11


def test_handler_rejects_bad_input():
    for event in ({}, {"jd_text": "hi"}, {"jd_text": 123}, {"jd_text": "x" * 20001}, None):
        out = fn.handler(event, None)
        assert out["ok"] is False
        assert out["error"]["code"] == "invalid_input"


def test_handler_reports_extraction_error(monkeypatch):
    def boom(text):
        raise ExtractionError("model không trả về công cụ")
    monkeypatch.setattr(fn, "extract_jd", boom)
    out = fn.handler({"jd_text": JD}, None)
    assert out["ok"] is False
    assert out["error"]["code"] == "extraction_error"


def test_handler_never_logs_the_jd_text(monkeypatch, caplog):
    monkeypatch.setattr(fn, "extract_jd", lambda text: _result())
    secret = "BÍ MẬT-" + JD
    with caplog.at_level(logging.INFO, logger="sourcia.parse_jd"):
        fn.handler({"jd_text": secret, "correlation_id": "abc"}, None)
    assert "BÍ MẬT" not in caplog.text
    assert "parse_jd_done" in caplog.text
    assert "abc" in caplog.text