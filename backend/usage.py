"""Token usage as reported by providers. No prompts, responses or credentials stored."""
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Callable
import os

language: ContextVar[str] = ContextVar("language", default="es")

sink: ContextVar[Callable | None] = ContextVar("usage_sink", default=None)
stage: ContextVar[str] = ContextVar("usage_stage", default="desconocida")
call_limit_reached: ContextVar[Callable | None] = ContextVar("call_limit_reached", default=None)
deadline_reached: ContextVar[Callable | None] = ContextVar("deadline_reached", default=None)
cancel_requested: ContextVar[Callable | None] = ContextVar("cancel_requested", default=None)

# Illustrative standard paid prices per million tokens; not actual billing.
# Source: https://ai.google.dev/gemini-api/docs/pricing, checked 2026-11-19.
PAID_PRICES = {
    ("gemini", "gemini-4-hydrogen"): (1.50, 7.50),
    ("gemini", "gemini-3.8-flash"): (0.75, 3.75),
    ("gemini", "gemini-3.5-flash"): (1.50, 9.00),
    ("gemini", "gemini-3.5-flash-lite"): (0.30, 2.50),
}

def emit(provider, model, result=None, error=None):
    callback = sink.get()
    if callback is None: return
    meta = getattr(result, "usage_metadata", None) or {}
    input_tokens = meta.get("input_tokens")
    output_tokens = meta.get("output_tokens")
    details = meta.get("output_token_details") or {}
    reasoning = details.get("reasoning")
    prices = PAID_PRICES.get((provider, model))
    estimated = None
    if prices and isinstance(input_tokens, int) and isinstance(output_tokens, int):
        estimated = (input_tokens * prices[0] + output_tokens * prices[1]) / 1_000_000
    callback({"timestamp":datetime.now(timezone.utc).isoformat(timespec="seconds"), "stage":stage.get(),
              "provider":provider, "model":model, "reasoning_effort": "disabled" if provider == "ollama" else "provider_default", "status":"error" if error else "ok",
              "input_tokens":input_tokens, "output_tokens":output_tokens, "reasoning_tokens":reasoning,
              "paid_estimate_usd":estimated, "pricing_date":"2026-11-19" if prices else None})

def summarize(records):
    known = [r for r in records if isinstance(r.get("input_tokens"), int) and isinstance(r.get("output_tokens"), int)]
    priced = [r for r in known if r.get("paid_estimate_usd") is not None]
    return {"calls":len(records), "measured_calls":len(known), "unmeasured_calls":len(records)-len(known),
            "input_tokens":sum(r["input_tokens"] for r in known), "output_tokens":sum(r["output_tokens"] for r in known),
            "paid_estimate_usd":sum(r["paid_estimate_usd"] for r in priced) if priced else None,
            "unpriced_calls":len(records)-len(priced)}




