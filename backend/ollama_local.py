"""Local-only Ollama adapter. No network provider or API key is used."""
import os
import httpx
from langchain_core.messages import AIMessage


class LocalOllamaModel:
    def __init__(self):
        self.model = os.getenv("OLLAMA_MODEL", "qwen3:8b")

    def invoke(self, messages, schema=None):
        payload = {
            "model": self.model,
            "messages": [{"role": "user" if role == "human" else role, "content": content} for role, content in messages],
            "stream": False, "think": False, "truncate": False, "shift": False,
            "options": {"num_ctx": 8192, "num_predict": 1536, "temperature": 0},
        }
        if schema is not None:
            payload["format"] = schema
        try:
            response = httpx.post("http://127.0.0.1:11434/api/chat", json=payload, timeout=240, trust_env=False)
        except httpx.ConnectError as exc:
            raise ValueError("Ollama no está disponible. Inicia Ollama y comprueba que el modelo está instalado.") from exc
        except httpx.TimeoutException as exc:
            raise TimeoutError("Ollama tardó demasiado en responder.") from exc
        if response.status_code != 200:
            try:
                detail = response.json().get("error", "")
            except ValueError:
                detail = ""
            if "context" in detail.lower() or "prompt" in detail.lower():
                raise ValueError("El contexto supera el límite local de Ollama; reduce la entrada o las fuentes.")
            raise ValueError(f"Ollama devolvió un error HTTP {response.status_code}. Comprueba el modelo local.")
        data = response.json()
        text = data.get("message", {}).get("content", "")
        reason = data.get("done_reason", "")
        if not text.strip() and reason != "length":
            raise ValueError("Ollama devolvió una respuesta vacía.")
        inp, out = data.get("prompt_eval_count"), data.get("eval_count")
        usage = {"input_tokens": inp, "output_tokens": out, "total_tokens": inp + out} if isinstance(inp, int) and isinstance(out, int) else None
        return AIMessage(content=text, usage_metadata=usage, response_metadata={"finish_reason": reason})
