"""Run documented synthetic cases against the real provider, sequentially."""
from __future__ import annotations
import argparse, json, os, sqlite3, uuid
from pathlib import Path
from datetime import datetime, timezone
from backend import app

ROOT=Path(__file__).parent

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--case',action='append',help='Repeat to select case IDs; default all')
    parser.add_argument('--resume',action='store_true',help='Resume the latest failed matching case if present')
    parser.add_argument('--provider',choices=['gemini','ollama'],default='gemini')
    args=parser.parse_args()
    cases=json.loads((ROOT/'proposal_cases.json').read_text(encoding='utf-8-sig'))
    chosen=[c for c in cases if not args.case or c['id'] in args.case]
    if not chosen: raise SystemExit('No hay casos seleccionados')
    app.DB=ROOT/'evaluation.db'; app.init_db()
    out=ROOT/'runs'; out.mkdir(exist_ok=True)
    for case in chosen:
        run=None
        if args.resume:
            with sqlite3.connect(app.DB) as conn:
                rows=conn.execute('SELECT data FROM runs ORDER BY rowid DESC').fetchall()
            prior=[json.loads(row[0]) for row in rows if json.loads(row[0]).get('problem')==case['problem'] and json.loads(row[0]).get('status')=='failed']
            if prior and len(prior[0].get('usage_records',[]))<12:
                run=prior[0]; run['status']='running'; run['cancel_requested']=False; run['provider']=args.provider
                run['events'].append({'stage':'evaluación','message':'Reanudación de prueba con esfuerzo configurable; revisar resultados.'})
                app.save(run)
                print(case['id'],'reanudar',run.get('resume_stage') or 'análisis',flush=True)
                if run.get('checkpoint_state'): app.work_proposal(run)
                else: app.work_analysis(run)
        if run is None:
            run={'id':str(uuid.uuid4()),'problem':case['problem'],'provider':args.provider,'status':'running','requirements':'','events':[],'sources':[],'report':'','usage_records':[],'cancel_requested':False}
            app.save(run); print(case['id'],'análisis',flush=True)
            app.work_analysis(run)
        if run['status']=='awaiting_review':
            # This is a controlled evaluation fixture, not an actual business approval.
            run['status']='running'; run['events'].append({'stage':'evaluación','message':'Aprobación automática de prueba; requiere revisión humana posterior.'}); app.save(run)
            print(case['id'],'propuesta',flush=True)
            app.work_proposal(run)
        model_names={'gemini':('GEMINI_MODEL','gemini-3.5-flash'),'ollama':('OLLAMA_MODEL','qwen3:8b')}
        result={'case_id':case['id'],'timestamp':datetime.now(timezone.utc).isoformat(timespec='seconds'),'problem':case['problem'],'provider':args.provider,'model':os.getenv(*model_names[args.provider]),'models_used':sorted({str(x.get('provider'))+'/'+str(x.get('model')) for x in run.get('usage_records',[])}),'reasoning_effort':(os.getenv({'gemini':'GEMINI_REASONING_EFFORT','ollama':'OLLAMA_REASONING_EFFORT'}[args.provider])) or 'provider_default','status':run['status'],'requirements':run['requirements'],'events':run['events'],'sources':run['sources'],'usage_summary':run.get('usage_summary'),'report':run.get('report',''),'auto_approved_for_test':True}
        (out/(case['id']+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(case['id'],run['status'],'informe:',bool(run.get('report')),flush=True)
        if run['status']=='failed' and any('límite del proveedor' in e['message'].lower() or '429' in e['message'] for e in run['events'][-1:]):
            print('Límite alcanzado; se detiene para evitar reintentos innecesarios.',flush=True); break

if __name__=='__main__': main()



