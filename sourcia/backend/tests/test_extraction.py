import pytest

from app.extraction import ExtractionError, check_evidence, extract_jd
from app.schemas import JDExtraction

JD = """Senior AI Engineer
Requirements:
- At least 3 years of experience in machine learning.
- Strong Python skills.
Nice to have:
- Experience with fintech.
Location: Ho Chi Minh City"""


class FakeClient:
    def __init__(self, tool_input=None, no_tool=False):
        self.tool_input = tool_input
        self.no_tool = no_tool

    def converse(self, **kwargs):
        if self.no_tool:
            content = [{"text": "xin chào"}]
        else:
            content = [{"toolUse": {"name": "record_jd", "input": self.tool_input}}]
        return {
            "output": {"message": {"content": content}},
            "usage": {"inputTokens": 100, "outputTokens": 50},
        }


GOOD = {
    "job_title": "Senior AI Engineer",
    "min_years_experience": 3,
    "locations": ["Ho Chi Minh City"],
    "domain": None,
    "requirements": [
        {
            "skill": "Python",
            "kind": "must_have",
            "evidence": "Strong Python skills.",
        },
        {
            "skill": "Fintech",
            "kind": "nice_to_have",
            "evidence": "Experience with fintech.",
        },
    ],
}


def test_extract_ok():
    result = extract_jd(JD, client=FakeClient(GOOD))
    assert result.extraction.min_years_experience == 3
    assert result.unverified_evidence == []
    assert result.input_tokens == 100


def test_evidence_not_in_jd_is_flagged():
    bad = dict(GOOD)
    bad["requirements"] = [
        {
            "skill": "Kubernetes",
            "kind": "must_have",
            "evidence": "Must know Kubernetes in production.",
        }
    ]
    result = extract_jd(JD, client=FakeClient(bad))
    assert result.unverified_evidence == ["Must know Kubernetes in production."]


def test_evidence_check_ignores_case_and_whitespace():
    data = JDExtraction.model_validate(
        {
            "requirements": [
                {
                    "skill": "Python",
                    "kind": "must_have",
                    "evidence": "strong   python\nskills.",
                }
            ]
        }
    )
    assert check_evidence(JD, data) == []


def test_missing_tool_use_raises():
    with pytest.raises(ExtractionError):
        extract_jd(JD, client=FakeClient(no_tool=True))


def test_invalid_schema_raises():
    with pytest.raises(ExtractionError):
        extract_jd(JD, client=FakeClient({"requirements": [{"skill": "x"}]}))