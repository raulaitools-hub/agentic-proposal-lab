from types import SimpleNamespace
from backend import usage, graph

def test_usage_counts_and_partial_estimate():
    rows=[]
    sink = usage.sink.set(rows.append)
    phase = usage.stage.set("analista")
    try:
        usage.emit("gemini", "gemini-4-hydrogen", SimpleNamespace(usage_metadata={"input_tokens":20000,"output_tokens":5000,"output_token_details":{"reasoning":500}}))
        usage.emit("gemini", "gemini-4-hydrogen", error=True)
    finally:
        usage.stage.reset(phase); usage.sink.reset(sink)
    summary=usage.summarize(rows)
    assert summary["input_tokens"] == 20000
    assert summary["output_tokens"] == 5000
    assert abs(summary["paid_estimate_usd"] - .0675) < .0000001
    assert summary["unmeasured_calls"] == 1
    assert rows[0]["reasoning_tokens"] == 500
    assert rows[0]["stage"] == "analista"

def test_usage_survives_langgraph_context(monkeypatch):
    rows=[]
    class Model:
        def invoke(self, messages):
            return SimpleNamespace(content='{"requirements":["humano"],"assumptions":[],"questions":[]}', usage_metadata={"input_tokens":100,"output_tokens":20})
    monkeypatch.setattr(graph, "model_for", lambda provider: Model())
    token=usage.sink.set(rows.append)
    try: graph.make_analysis_graph().invoke({"problem":"test", "provider":"gemini"})
    finally: usage.sink.reset(token)
    assert len(rows)==1 and rows[0]["stage"]=="analista"
    assert rows[0]["input_tokens"]==100

def test_call_limit_blocks_before_model_is_invoked(monkeypatch):
    def forbidden(_):
        raise AssertionError("No debería invocarse el proveedor")
    monkeypatch.setattr(graph, "model_for", forbidden)
    limit = usage.call_limit_reached.set(lambda: True)
    try:
        import pytest
        with pytest.raises(ValueError, match="máximo de 12"):
            graph.call_model("gemini", "instrucción", "contexto")
    finally:
        usage.call_limit_reached.reset(limit)
