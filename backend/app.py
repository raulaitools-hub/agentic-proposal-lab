from __future__ import annotations
import json, os, sqlite3, threading, uuid, time
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from .graph import make_analysis_graph, make_proposal_graph, route_review
from . import usage

load_dotenv()
DB = Path(os.getenv("APP_DB", "runs.db"))
@asynccontextmanager
async def lifespan(_app):
    recover_interrupted()
    yield

app = FastAPI(title="Agentic Proposal Lab", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:15173", "http://127.0.0.1:15173"], allow_methods=["*"], allow_headers=["*"])
lock = threading.RLock()

def init_db():
    with sqlite3.connect(DB) as c: c.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, data TEXT NOT NULL)")

def recover_interrupted():
    """Called once at server startup; no workers from the previous process remain."""
    with lock, sqlite3.connect(DB) as c:
        for run_id, raw in c.execute("SELECT id,data FROM runs").fetchall():
            run=json.loads(raw)
            if run.get("status") not in {"running", "cancelling"}: continue
            if run.get("cancel_requested"):
                run["status"]="cancelled"
                message="Cancelación completada tras el reinicio."
            else:
                run["status"]="failed"
                message="La ejecución se interrumpió por un reinicio. Puedes reanudar desde la última etapa guardada."
            run.setdefault("events", []).append({"stage":"sistema", "message":message})
            c.execute("UPDATE runs SET data=? WHERE id=?", (json.dumps(run,ensure_ascii=False),run_id))
init_db()


def get_run(run_id):
    with sqlite3.connect(DB) as c: row = c.execute("SELECT data FROM runs WHERE id=?", (run_id,)).fetchone()
    if not row: raise HTTPException(404, "Ejecución no encontrada")
    return json.loads(row[0])

def save(run):
    with lock, sqlite3.connect(DB) as c:
        row=c.execute("SELECT data FROM runs WHERE id=?", (run["id"],)).fetchone()
        if row:
            current=json.loads(row[0])
            if current.get("cancel_requested"):
                run["cancel_requested"]=True
                if run.get("status")=="running": run["status"]="cancelling"
                elif run.get("status") in {"awaiting_review", "completed_with_issues"}: run["status"]="cancelled"
        c.execute("INSERT OR REPLACE INTO runs VALUES (?, ?)", (run["id"], json.dumps(run, ensure_ascii=False)))

def event(run, stage, message):
    run["events"].append({"stage": stage, "message": message}); save(run)

def cancel_if_requested(run):
    current=get_run(run["id"])
    if not current.get("cancel_requested"): return False
    run["cancel_requested"]=True
    run["status"]="cancelled"
    event(run,"sistema","Cancelación completada. Una llamada ya iniciada puede haber consumido cuota.")
    return True

def fail(run, exc):
    if cancel_if_requested(run): return
    run["status"] = "failed"
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    kind = type(exc).__name__
    if isinstance(exc, ValueError) and (str(exc).startswith("Falta ") or str(exc).startswith("La respuesta del modelo") or str(exc).startswith("Se alcanzó el máximo") or str(exc).startswith("Ollama") or str(exc).startswith("El contexto supera")):
        message = str(exc)
    elif isinstance(exc, TimeoutError):
        message = "Se alcanzó el límite de tiempo entre llamadas. Puedes reanudar desde la última etapa guardada."
    elif status == 429 or "RateLimit" in kind or "ResourceExhausted" in kind:
        message = "Se ha alcanzado un límite del proveedor. Espera a que se restablezca o reintenta con otro proveedor."
    elif status == 503:
        message = "El proveedor no está disponible (503). Espera y reintenta o selecciona otro proveedor."
    elif status in (401, 403) or "Authentication" in kind or "Permission" in kind:
        message = "El proveedor ha rechazado el acceso. Comprueba la clave, el acceso al modelo y la configuración de la cuenta."
    elif status == 404 or "NotFound" in kind:
        message = "El modelo configurado no está disponible. Comprueba el nombre y el acceso en la consola del proveedor."
    else:
        message = f"No se pudo completar la etapa ({kind}). Comprueba disponibilidad, red y configuración del proveedor o MCP."
    event(run, "error", message)

def record_usage(run, record):
    run.setdefault("usage_records", []).append(record)
    run["usage_summary"] = usage.summarize(run["usage_records"])
    save(run)

def work_analysis(run):
    language_token = usage.language.set(run.get("language", "es"))
    token = usage.sink.set(lambda record: record_usage(run, record))
    limit_token = usage.call_limit_reached.set(lambda: len(run.get("usage_records", [])) >= 12)
    deadline = time.monotonic() + 900
    deadline_token = usage.deadline_reached.set(lambda: time.monotonic() >= deadline)
    cancel_token = usage.cancel_requested.set(lambda: get_run(run["id"]).get("cancel_requested", False))
    try:
        if cancel_if_requested(run): return
        run["current_stage"]="analista"
        event(run, "analista", "Analizando requisitos")
        result = make_analysis_graph().invoke({"problem": run["problem"], "provider": run["provider"]})
        if cancel_if_requested(run): return
        run["requirements"] = result["requirements"]; run["status"] = "awaiting_review"; run["current_stage"]="revisión humana"
        event(run, "analista", "Requisitos preparados para revisión humana")
    except Exception as exc: fail(run, exc)
    finally:
        usage.cancel_requested.reset(cancel_token); usage.deadline_reached.reset(deadline_token); usage.call_limit_reached.reset(limit_token); usage.sink.reset(token); usage.language.reset(language_token)

def work_proposal(run):
    language_token = usage.language.set(run.get("language", "es"))
    token = usage.sink.set(lambda record: record_usage(run, record))
    limit_token = usage.call_limit_reached.set(lambda: len(run.get("usage_records", [])) >= 12)
    deadline = time.monotonic() + 900
    deadline_token = usage.deadline_reached.set(lambda: time.monotonic() >= deadline)
    cancel_token = usage.cancel_requested.set(lambda: get_run(run["id"]).get("cancel_requested", False))
    try:
        state=run.get("checkpoint_state") or {"problem":run["problem"],"requirements":run["requirements"]}
        state["provider"]=run["provider"]
        entry=run.get("resume_stage") or "investigador"
        run["current_stage"]=entry
        save(run)
        graph = make_proposal_graph(entry)
        for update in graph.stream(state, stream_mode="updates"):
            if cancel_if_requested(run): return
            for stage, result in update.items():
                state.update(result)
                if stage == "investigador":
                    run["sources"] = result.get("sources", [])
                    for item in result.get("events", []): event(run, item["stage"], item["message"])
                if stage == "informe": run["report"] = result["report"]
                transitions={"investigador":"arquitecto","arquitecto":"riesgos","riesgos":"revisor","corregir":"riesgos","informe":None}
                next_stage = route_review(state) if stage=="revisor" else transitions[stage]
                run["checkpoint_state"]=state.copy(); run["resume_stage"]=next_stage; run["current_stage"]=next_stage
                event(run, stage, "Etapa completada")
                if next_stage is not None and time.monotonic() >= deadline: raise TimeoutError("Tiempo de ejecución agotado")
        if cancel_if_requested(run): return
        run["status"] = "completed_with_issues"; event(run, "sistema", "Informe preparado; requiere revisión humana. Consulta las fuentes y los avisos del investigador.")
    except Exception as exc: fail(run, exc)
    finally:
        usage.cancel_requested.reset(cancel_token); usage.deadline_reached.reset(deadline_token); usage.call_limit_reached.reset(limit_token); usage.sink.reset(token); usage.language.reset(language_token)

class CreateRun(BaseModel):
    problem: str = Field(min_length=10, max_length=4000)
    provider: str = Field(default="gemini", pattern="^(gemini|ollama)$")
    language: str = Field(default="es", pattern="^(es|en)$")

class Review(BaseModel):
    requirements: str = Field(min_length=1, max_length=8000)

class Retry(BaseModel):
    provider: str = Field(pattern="^(gemini|ollama)$")

@app.get("/health")
def health(): return {"status": "ok"}

@app.post("/runs", status_code=202)
def create_run(body: CreateRun):
    run = {"id": str(uuid.uuid4()), "problem": body.problem, "provider": body.provider, "language": body.language, "status": "running", "requirements": "", "events": [], "sources": [], "report": "", "usage_records": [], "usage_summary": usage.summarize([]), "cancel_requested":False}
    save(run); threading.Thread(target=work_analysis, args=(run,), daemon=True).start(); return {"id": run["id"]}

@app.get("/runs/{run_id}")
def read_run(run_id: str): return get_run(run_id)

@app.post("/runs/{run_id}/review", status_code=202)
def submit_review(run_id: str, body: Review):
    with lock, sqlite3.connect(DB) as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT data FROM runs WHERE id=?",(run_id,)).fetchone()
        if not row: raise HTTPException(404,"Ejecución no encontrada")
        run=json.loads(row[0])
        if run["status"]!="awaiting_review": raise HTTPException(409,"No hay revisión pendiente")
        run["requirements"]=body.requirements; run["status"]="running"
        run["events"].append({"stage":"humano","message":"Requisitos aprobados"})
        c.execute("UPDATE runs SET data=? WHERE id=?",(json.dumps(run,ensure_ascii=False),run_id))
    threading.Thread(target=work_proposal,args=(run,),daemon=True).start()
    return {"id":run_id,"status":"running"}

@app.post("/runs/{run_id}/retry", status_code=202)
def retry_run(run_id: str, body: Retry):
    with lock, sqlite3.connect(DB) as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT data FROM runs WHERE id=?",(run_id,)).fetchone()
        if not row: raise HTTPException(404,"Ejecución no encontrada")
        run=json.loads(row[0])
        if run["status"]!="failed": raise HTTPException(409,"Solo se pueden reintentar ejecuciones fallidas")
        if len(run.get("usage_records", [])) >= 12: raise HTTPException(409,"Se alcanzó el máximo de 12 llamadas. Inicia una nueva ejecución.")
        run["provider"]=body.provider; run["status"]="running"; run["cancel_requested"]=False
        run["events"].append({"stage":"sistema","message":f"Reintento solicitado con {body.provider} desde la última etapa guardada."})
        c.execute("UPDATE runs SET data=? WHERE id=?",(json.dumps(run,ensure_ascii=False),run_id))
    worker=work_proposal if run.get("requirements") else work_analysis
    threading.Thread(target=worker,args=(run,),daemon=True).start()
    return {"id":run_id,"status":"running"}

@app.post("/runs/{run_id}/cancel", status_code=202)
def cancel_run(run_id: str):
    with lock, sqlite3.connect(DB) as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT data FROM runs WHERE id=?",(run_id,)).fetchone()
        if not row: raise HTTPException(404,"Ejecución no encontrada")
        run=json.loads(row[0])
        if run["status"] not in {"running","awaiting_review","cancelling"}: raise HTTPException(409,"La ejecución ya ha terminado")
        run["cancel_requested"]=True
        run["status"]="cancelled" if run["status"]=="awaiting_review" else "cancelling"
        run["events"].append({"stage":"sistema","message":"Cancelación solicitada; se espera la llamada actual si existe."})
        c.execute("UPDATE runs SET data=? WHERE id=?",(json.dumps(run,ensure_ascii=False),run_id))
    return {"id":run_id,"status":run["status"]}






