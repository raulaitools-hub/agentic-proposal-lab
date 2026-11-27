from backend import graph
from backend.contracts import Analysis
from pydantic import ValidationError
import pytest


def test_call_model_extracts_text_blocks_without_metadata(monkeypatch):
    from types import SimpleNamespace
    response = SimpleNamespace(content=[{"type": "text", "text": '{"ok":true}', "extras": {"signature": "private-metadata"}}], response_metadata={})
    monkeypatch.setattr(graph, "model_for", lambda provider: SimpleNamespace(invoke=lambda messages: response))
    monkeypatch.setattr(graph.usage, "emit", lambda *args, **kwargs: None)
    assert graph.call_model("gemini", "test", "") == '{"ok":true}'


def test_english_selection_reaches_model(monkeypatch):
    from types import SimpleNamespace
    seen = []
    response = SimpleNamespace(content="ok", response_metadata={})
    monkeypatch.setattr(graph, "model_for", lambda provider: SimpleNamespace(invoke=lambda messages: (seen.extend(messages), response)[1]))
    monkeypatch.setattr(graph.usage, "emit", lambda *args, **kwargs: None)
    token = graph.usage.language.set("en")
    try:
        graph.call_model("gemini", "test", "context")
    finally:
        graph.usage.language.reset(token)
    assert "Respond in English" in seen[0][1]


def test_analysis_contract_requires_requirements():
    with pytest.raises(ValidationError):
        Analysis.model_validate({"requirements": []})


def test_structured_retries_once_and_validates(monkeypatch):
    calls = []
    responses = iter(["no es json", '{"requirements":["Mantener soporte humano"],"assumptions":[],"questions":[]}'])
    def fake(*args):
        calls.append(args)
        return next(responses)
    monkeypatch.setattr(graph, "call_model", fake)
    result = graph.structured("gemini", "Analiza", "contexto", Analysis)
    assert result.requirements == ["Mantener soporte humano"]
    assert len(calls) == 2


def test_review_checks_unknown_citations_and_caps_revision(monkeypatch):
    from backend.contracts import ReviewResult
    monkeypatch.setattr(graph,"structured",lambda *args: ReviewResult(issues=[],needs_revision=False))
    state = {"provider":"gemini", "proposal":"Ejemplo [FAK-99]", "risks":"", "sources":[], "problem":"test", "requirements":"test"}
    result = graph.review(state)
    assert "FAK-99" in result["issues"][0]
    assert graph.route_review({**state, **result, "provider":"gemini", "revision_count":0}) == "corregir"
    assert graph.route_review({**state, **result, "provider":"gemini", "revision_count":1}) == "informe"

def test_research_continues_when_public_search_fails(monkeypatch):
    from backend import graph
    from backend.contracts import SearchPlan
    async def fake_mcp(queries):
        return [{"id":"POL-01", "title":"Política", "text":"Escalar", "version":"1"}]
    monkeypatch.setattr(graph, "query_mcp", fake_mcp)
    monkeypatch.setattr(graph, "structured", lambda *args: SearchPlan(queries=["fraude"]))
    def fail(_query): raise RuntimeError("sin red")
    monkeypatch.setattr(graph, "search_public", fail)
    result = graph.research({"provider":"gemini", "requirements":"Escalar fraude"})
    assert result["sources"][0]["id"] == "POL-01"
    assert "no disponible" in result["events"][0]["message"]


def test_truncated_correction_keeps_original_and_discloses(monkeypatch):
    from backend import graph
    def fail(*args): raise ValueError("La respuesta del modelo quedó incompleta por el límite de salida")
    monkeypatch.setattr(graph, 'call_model', fail)
    result=graph.correct({'provider':'gemini','problem':'test','requirements':'test','proposal':'Propuesta íntegra','issues':['incidencia']})
    assert result['proposal']=='Propuesta íntegra'
    assert 'descartada' in result['correction_note']
    assert result['revision_count']==1

def test_unknown_citation_in_comma_separated_group(monkeypatch):
    from backend.contracts import ReviewResult
    monkeypatch.setattr(graph,"structured",lambda *args: ReviewResult(issues=[],needs_revision=False))
    result=graph.review({'provider':'gemini','proposal':'Fuentes [POL-01, FAK-99]','risks':'','problem':'test','requirements':'test','sources':[{'id':'POL-01','title':'Política','version':'1'}]})
    assert any('FAK-99' in issue for issue in result['issues'])

def test_gemini_max_tokens_finish_is_rejected(monkeypatch):
    from types import SimpleNamespace
    import pytest
    from backend import graph
    class Model:
        def invoke(self, messages):
            return SimpleNamespace(content='incompleto', response_metadata={'finish_reason':'MAX_TOKENS'}, usage_metadata={'input_tokens':3,'output_tokens':4})
    monkeypatch.setattr(graph,'model_for',lambda _:Model())
    with pytest.raises(ValueError,match='incompleta'):
        graph.call_model('gemini','instrucción','contexto')

def test_graph_routes_back_to_risks_after_correction(monkeypatch):
    from backend import graph
    from backend.contracts import ReviewResult
    def fake_call(provider,instruction,context): return 'Propuesta íntegra [POL-01]'
    def fake_structured(provider,instruction,context,schema):
        return ReviewResult(issues=['Primera revisión'],needs_revision=True)
    monkeypatch.setattr(graph,'call_model',fake_call)
    monkeypatch.setattr(graph,'structured',fake_structured)
    state={'provider':'gemini','problem':'test','requirements':'test','proposal':'Original','risks':'Original','sources':[{'id':'POL-01','title':'Política','version':'1'}]}
    updates=list(graph.make_proposal_graph('revisor').stream(state,stream_mode='updates'))
    names=[next(iter(update)) for update in updates]
    assert names==['revisor','corregir','riesgos','revisor','informe']


def test_report_uses_clear_example_source_label():
    from backend.graph import compile_report
    state={'problem':'soporte','requirements':'revisados','proposal':'Propuesta del corpus ficticio','risks':'riesgos','review':'revisar','sources':[{'id':'POL-01','title':'Política','origin':'corpus ficticio','version':'1'}]}
    report=compile_report(state)['report']
    assert 'corpus ficticio' not in report.lower()
    assert 'documentación de ejemplo' in report.lower()

def test_payment_change_has_explicit_policy_warning(monkeypatch):
    from backend.contracts import ReviewResult
    monkeypatch.setattr(graph,"structured",lambda *args: ReviewResult(issues=[],needs_revision=False))
    result=graph.review({'provider':'gemini','problem':'Automatizar cambios de tarjetas de pago','proposal':'Sin cambios','requirements':'test','risks':'','sources':[{'id':'POL-01'}]})
    assert any('requiere revisión humana' in x for x in result['issues'])
    assert 'no debe ejecutarse automáticamente' in result['review']

def test_cancel_during_research_prevents_web_requests(monkeypatch):
    import pytest
    from backend import usage
    from backend.contracts import SearchPlan
    async def fake_mcp(queries): return []
    monkeypatch.setattr(graph,'query_mcp',fake_mcp)
    monkeypatch.setattr(graph,'structured',lambda *args: SearchPlan(queries=['consulta']))
    monkeypatch.setattr(graph,'search_public',lambda _: (_ for _ in ()).throw(AssertionError('No se debe consultar')))
    token=usage.cancel_requested.set(lambda: True)
    try:
        with pytest.raises(RuntimeError,match='Cancelación'):
            graph.research({'provider':'gemini','requirements':'test'})
    finally: usage.cancel_requested.reset(token)

def test_unknown_budget_warning_during_review(monkeypatch):
    from backend.contracts import Analysis
    monkeypatch.setattr(graph,'structured',lambda *args: Analysis(requirements=['Sin presupuesto adicional'],assumptions=[],questions=[]))
    result=graph.analyze({'problem':'Mejorar soporte sin datos de volumen ni presupuesto','provider':'gemini'})
    assert 'Posible contradicción' in result['requirements']
    assert 'confírmalo' in result['requirements'].lower()

def test_unknown_budget_warning_covers_assumptions(monkeypatch):
    from backend.contracts import Analysis
    monkeypatch.setattr(graph,'structured',lambda *args: Analysis(requirements=['Mejorar soporte'],assumptions=['No se dispone de presupuesto'],questions=[]))
    result=graph.analyze({'problem':'Mejorar soporte sin datos de volumen ni presupuesto','provider':'gemini'})
    assert 'Posible contradicción' in result['requirements']

