import time
from fastapi.testclient import TestClient
from backend import app as module

def wait(client, run_id, status):
    for _ in range(200):
        run = client.get(f"/runs/{run_id}").json()
        if run["status"] in status: return run
        time.sleep(.1)
    raise AssertionError("La ejecución no terminó a tiempo")

def test_pipeline_and_duplicate_review(tmp_path, monkeypatch):
    from backend import graph
    from backend.contracts import Analysis, SearchPlan, ReviewResult
    def fake_structured(provider, instruction, context, schema):
        if schema is Analysis: return Analysis(requirements=["Escalar fraude"], assumptions=[], questions=[])
        if schema is SearchPlan: return SearchPlan(queries=["fraude cambio pago"])
        return ReviewResult(issues=[], needs_revision=False)
    monkeypatch.setattr(graph, "structured", fake_structured)
    monkeypatch.setattr(graph, "call_model", lambda *args: "Propuesta [POL-01]")
    monkeypatch.setattr(graph, "search_public", lambda *args: [])
    monkeypatch.setattr(module, "DB", tmp_path / "runs.db")
    module.init_db()
    with TestClient(module.app) as client:
        result = client.post("/runs", json={"problem":"Reducir consultas sobre pedidos y fraude", "provider":"gemini"})
        assert result.status_code == 202
        run_id = result.json()["id"]
        run = wait(client, run_id, {"awaiting_review", "failed"})
        assert run["status"] == "awaiting_review"
        assert client.post(f"/runs/{run_id}/review", json={"requirements":run["requirements"]}).status_code == 202
        assert client.post(f"/runs/{run_id}/review", json={"requirements":"duplicado"}).status_code == 409
        run = wait(client, run_id, {"completed_with_issues", "failed"})
        assert run["status"] == "completed_with_issues", run["events"]
        assert "[POL-01]" in run["report"]
        assert any(source["id"] == "POL-01" for source in run["sources"])
        assert "textos web" in run["report"]

def test_rejects_invalid_provider(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "DB", tmp_path / "runs.db")
    module.init_db()
    with TestClient(module.app) as client:
        assert client.post("/runs", json={"problem":"Una petición suficientemente larga", "provider":"unknown"}).status_code == 422
        assert client.post("/runs", json={"problem":"Una petición suficientemente larga", "provider":"mock"}).status_code == 422
        for removed in ("groq", "openrouter"):
            assert client.post("/runs", json={"problem":"Una petición suficientemente larga", "provider":removed}).status_code == 422



