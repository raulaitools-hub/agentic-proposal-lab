def test_truncated_output_is_rejected_and_usage_recorded(monkeypatch):
    import pytest
    from types import SimpleNamespace
    from backend import graph, usage
    class Model:
        def invoke(self, messages):
            return SimpleNamespace(content='texto incompleto', response_metadata={'finish_reason':'length'}, usage_metadata={'input_tokens':5,'output_tokens':9})
    monkeypatch.setattr(graph, 'model_for', lambda _: Model())
    records=[]
    token=usage.sink.set(records.append)
    try:
        with pytest.raises(ValueError, match='incompleta'):
            graph.call_model('gemini','test','contexto')
    finally: usage.sink.reset(token)
    assert records[0]['output_tokens']==9

