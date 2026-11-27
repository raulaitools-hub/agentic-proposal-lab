"""MCP local, read-only. Run with `python -m backend.mcp_server`."""
import re
from mcp.server.fastmcp import FastMCP
from .corpus import DOCUMENTS
from .retrieval import vector_search, lexical_search

mcp = FastMCP("NexoRetail knowledge")

def search(query: str, limit: int = 5):
    try:
        result = vector_search(query, limit)
        return result
    except Exception:
        # A fallback preserves the demo when the optional local model is missing.
        return lexical_search(query, limit)
@mcp.tool()
def buscar_documentacion(query: str, limit: int = 5) -> list[dict]:
    """Busca documentos de ejemplo de soporte; devuelve documentos y su procedencia."""
    return search(query, limit)

@mcp.tool()
def obtener_documento(document_id: str) -> dict:
    """Obtiene un documento de ejemplo por su identificador."""
    doc = DOCUMENTS.get(document_id)
    return {"id": document_id, **doc, "version": "1", "origin": "documentación de ejemplo"} if doc else {"error": "documento no encontrado"}

if __name__ == "__main__":
    mcp.run(transport="stdio")





