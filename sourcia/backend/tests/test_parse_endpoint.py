from fastapi.testclient import TestClient

from app import tools
from app.main import app
from app.schemas import ExtractionResult, JDExtraction

client = TestClient(app)
JD = "Senior AI Engineer, 3+ years Python, LLM experience."


def test_parse_endpoint_uses_the_tools_layer(monkeypatch):
    expected = ExtractionResult(extraction=JDExtraction(job_title="X"))
    monkeypatch.setattr("app.main.tools.parse_jd", lambda text: expected)
    r = client.post("/jd/parse", json={"text": JD})
    assert r.status_code == 200
    assert r.json()["extraction"]["job_title"] == "X"


def test_parse_endpoint_maps_tool_errors_to_502(monkeypatch):
    def boom(text):
        raise tools.ToolError("lambda hỏng")
    monkeypatch.setattr("app.main.tools.parse_jd", boom)
    assert client.post("/jd/parse", json={"text": JD}).status_code == 502