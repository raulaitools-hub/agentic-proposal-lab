from types import SimpleNamespace
import httpx
import pytest
from backend import ollama_local, graph
from backend.contracts import Analysis


def test_local_schema_and_usage(monkeypatch):
    captured = {}
    def post(url, **kwargs):
        captured.update(url=url, **kwargs)
        return SimpleNamespace(status_code=200, json=lambda: {"message": {"content": '{"requirements":["Help"],"assumptions":[],"questions":[]}'}, "done_reason": "stop", "prompt_eval_count": 12, "eval_count": 9})
    monkeypatch.setattr(ollama_local.httpx, "post", post)
    result = graph.structured("ollama", "Analyze", "Help", Analysis)
    assert result.requirements == ["Help"]
    assert captured["url"] == "http://127.0.0.1:11434/api/chat"
    assert captured["json"]["format"] == Analysis.model_json_schema()
    assert captured["json"]["truncate"] is False
    assert captured["trust_env"] is False


def test_unavailable_local_server_gives_actionable_error(monkeypatch):
    def fail(*args, **kwargs): raise httpx.ConnectError("offline")
    monkeypatch.setattr(ollama_local.httpx, "post", fail)
    with pytest.raises(ValueError, match="Inicia Ollama"):
        ollama_local.LocalOllamaModel().invoke([("human", "hello")])


def test_truncated_output_is_rejected(monkeypatch):
    response = SimpleNamespace(status_code=200, json=lambda: {"message": {"content":"partial"}, "done_reason":"length"})
    monkeypatch.setattr(ollama_local.httpx, "post", lambda *args, **kwargs: response)
    with pytest.raises(ValueError, match="incompleta"):
        graph.call_model("ollama", "test", "context")
