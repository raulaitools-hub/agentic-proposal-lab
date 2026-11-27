import json
from backend import app as module

def run_data():
    return {"id":"demo", "problem":"problema de soporte", "provider":"gemini", "status":"running", "requirements":"aprobado", "events":[], "sources":[], "report":"", "usage_records":[], "cancel_requested":False}

def test_resume_uses_last_successful_stage(tmp_path,monkeypatch):
    monkeypatch.setattr(module,"DB",tmp_path/"runs.db"); module.init_db()
    run=run_data(); module.save(run)
    class Fails:
        def stream(self,state,stream_mode):
            yield {"investigador":{"sources":[],"events":[]}}
            raise RuntimeError('error de ejemplo')
    monkeypatch.setattr(module,'make_proposal_graph',lambda entry: Fails())
    module.work_proposal(run)
    failed=module.get_run('demo')
    assert failed['status']=='failed'
    assert failed['resume_stage']=='arquitecto'
    received=[]
    class Completes:
        def stream(self,state,stream_mode):
            assert state['requirements']=='aprobado'
            yield {'arquitecto':{'proposal':'conservada'}}
            yield {'riesgos':{'risks':'riesgo'}}
            yield {'revisor':{'review':'revisión','issues':[]}}
            yield {'informe':{'report':'informe'}}
    def factory(entry): received.append(entry); return Completes()
    monkeypatch.setattr(module,'make_proposal_graph',factory)
    failed['status']='running'; module.save(failed); module.work_proposal(failed)
    assert received==['arquitecto']
    assert module.get_run('demo')['report']=='informe'

def test_restart_and_cancel_do_not_lose_checkpoints(tmp_path,monkeypatch):
    monkeypatch.setattr(module,"DB",tmp_path/"runs.db"); module.init_db()
    run=run_data(); run['resume_stage']='riesgos'; run['checkpoint_state']={'proposal':'salvada'}; module.save(run)
    module.recover_interrupted()
    recovered=module.get_run('demo')
    assert recovered['status']=='failed' and recovered['resume_stage']=='riesgos'
    assert recovered['checkpoint_state']['proposal']=='salvada'
    recovered['status']='running'; module.save(recovered)
    assert module.cancel_run('demo')['status']=='cancelling'
    assert module.cancel_if_requested(recovered)
    assert module.get_run('demo')['status']=='cancelled'

def test_deadline_blocks_new_model_call(monkeypatch):
    import pytest
    from backend import usage, graph
    monkeypatch.setattr(graph,'model_for',lambda _: (_ for _ in ()).throw(AssertionError('No debería llamar al proveedor')))
    token=usage.deadline_reached.set(lambda: True)
    try:
        with pytest.raises(TimeoutError): graph.call_model('gemini','a','b')
    finally: usage.deadline_reached.reset(token)

def test_actual_graph_resumes_at_architect_without_research(monkeypatch):
    from backend import graph
    from backend.contracts import ReviewResult
    monkeypatch.setattr(graph,"call_model",lambda *args: "Propuesta [POL-01]")
    monkeypatch.setattr(graph,"structured",lambda *args: ReviewResult(issues=[],needs_revision=False))
    from backend.graph import make_proposal_graph
    state={'provider':'gemini','problem':'Pedidos y soporte','requirements':'Escalar fraude','sources':[{'id':'POL-01','title':'Política','text':'Ejemplo','version':'1'},{'id':'SUP-02','title':'Atención','text':'Ejemplo','version':'1'},{'id':'SYS-04','title':'Sistemas','text':'Ejemplo','version':'1'}]}
    events=list(make_proposal_graph('arquitecto').stream(state,stream_mode='updates'))
    stages=[next(iter(event)) for event in events]
    assert stages==['arquitecto','riesgos','revisor','informe']
    assert 'investigador' not in stages

def test_cancel_during_approval_is_preserved(tmp_path,monkeypatch):
    monkeypatch.setattr(module,'DB',tmp_path/'runs.db'); module.init_db()
    original=run_data(); module.save(original)
    assert module.cancel_run('demo')['status']=='cancelling'
    stale=run_data(); stale['status']='awaiting_review'; module.save(stale)
    assert module.get_run('demo')['status']=='cancelled'

def test_cancel_prevents_new_provider_calls(monkeypatch):
    import pytest
    from backend import usage, graph
    monkeypatch.setattr(graph,'model_for',lambda _: (_ for _ in ()).throw(AssertionError('No llamar al proveedor')))
    token=usage.cancel_requested.set(lambda: True)
    try:
        with pytest.raises(RuntimeError,match='Cancelación'): graph.call_model('gemini','test','contexto')
    finally: usage.cancel_requested.reset(token)
