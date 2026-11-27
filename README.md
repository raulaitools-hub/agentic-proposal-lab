# Agentic Proposal Lab

Aplicación local que transforma un problema de negocio en una propuesta técnica fundamentada en documentación y sometida a revisión humana. Es una prueba de concepto centrada en soporte al cliente: permite explorar cómo coordinar modelos de lenguaje, recuperación de información y herramientas sin presentar el resultado como una decisión definitiva.

Por ejemplo, ante una petición de automatizar consultas sobre pedidos o cambios de datos de pago, la aplicación extrae requisitos, busca información de referencia, propone alternativas y señala riesgos. Una persona puede corregir los requisitos antes de que se genere la propuesta y debe revisar el informe final y sus fuentes.

## Qué hace

1. **Analiza la petición.** Un modelo identifica requisitos, hipótesis y preguntas abiertas. La respuesta se valida con un esquema Pydantic.
2. **Solicita revisión humana.** La persona puede corregir y aprobar el análisis antes de continuar. Esta pausa la gestiona la aplicación; no es un checkpoint nativo de LangGraph.
3. **Investiga.** El modelo propone consultas y el grafo usa un cliente MCP para consultar un servidor local de documentación de ejemplo. También intenta obtener resultados de búsqueda web pública.
4. **Diseña y revisa.** Las etapas de arquitectura y riesgos generan una propuesta, alternativas y un análisis de costes. Otra etapa revisa contradicciones y citas; si detecta incidencias, se permite una corrección y una nueva revisión.
5. **Entrega un informe.** La interfaz muestra etapas, fuentes, consumo de tokens cuando está disponible y un informe descargable en Markdown.

El flujo está controlado por etapas y no constituye un conjunto de agentes con autonomía general. No genera un prototipo de código ni PDF. Los documentos internos son datos de ejemplo y no representan políticas reales de ninguna empresa.

## Arquitectura

```text
React → FastAPI → LangGraph: análisis → revisión humana → investigación
                                                    ↓
                            arquitectura → riesgos → revisión → informe
                                  ↑                      │
                                  └── corrección limitada┘
                                   
Investigación → MCP local → recuperación vectorial / léxica
              → búsqueda web pública (cuando está disponible)
Persistencia → SQLite local · Modelos → Gemini u Ollama
```

- **Frontend:** React y TypeScript. Permite elegir español o inglés, proveedor, revisar requisitos, consultar fuentes y descargar el informe.
- **Backend:** Python y FastAPI. Coordina ejecuciones en segundo plano y expone su estado al frontend.
- **Orquestación:** LangGraph separa las responsabilidades de análisis, investigación, arquitectura, riesgos y revisión. Pydantic valida salidas estructuradas.
- **RAG y MCP:** un servidor MCP de solo lectura expone diez documentos breves de ejemplo. FastEmbed calcula embeddings multilingües localmente; si no están disponibles, se utiliza búsqueda léxica. Cada documento se trata como un fragmento.
- **Fuentes web:** la búsqueda puede devolver extractos del buscador o texto de páginas de una lista restringida. Las fuentes muestran su procedencia y requieren verificación humana.
- **Persistencia:** SQLite guarda el estado local por etapas. Tras un fallo puede reanudarse desde la última etapa completada, dentro del límite de llamadas. La cancelación es cooperativa: una petición en curso puede tardar en finalizar.
- **Modelos:** Gemini 3.5 Flash o Qwen3 8B mediante Ollama local. Se puede configurar el nombre de cada modelo mediante variables de entorno.

## Requisitos

- Python 3.10 o superior y Node.js con npm.
- Para Gemini: una clave de API y una cuenta con acceso al modelo. Revisa el plan y la facturación: la aplicación no controla los cargos de tu cuenta.
- Para el modelo local: [Ollama](https://ollama.com/) y Qwen3 8B instalados. Su funcionamiento depende de la memoria y de los recursos disponibles. La búsqueda web puede seguir usando Internet aunque el modelo sea local.

## Instalación y ejecución en Windows

Desde la carpeta del proyecto, en PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Para Gemini, añade `GEMINI_API_KEY` al archivo `.env`. Nunca lo subas al repositorio ni compartas la clave. Para Ollama, descarga el modelo con `ollama pull qwen3:8b`; mantén Ollama iniciado cuando lo uses. `GEMINI_MODEL` y `OLLAMA_MODEL` permiten modificar los modelos predeterminados.

El índice vectorial funciona localmente. Para descargar por primera vez el modelo gratuito de embeddings:

```powershell
.\.venv\Scripts\python -c "from fastembed import TextEmbedding; from backend.retrieval import MODEL,CACHE; TextEmbedding(model_name=MODEL,cache_dir=str(CACHE),threads=2)"
```

Inicia el backend:

```powershell
.\.venv\Scripts\python -m uvicorn backend.app:app --host 127.0.0.1 --port 18080
```

En otra terminal, inicia el frontend:

```powershell
cd frontend
npm ci
node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 15173 --strictPort
```

Abre `http://127.0.0.1:15173/`. Selecciona el proveedor, escribe un problema y revisa los requisitos antes de aprobarlos. Una vez terminado, consulta el informe y las fuentes. El botón «Nuevo análisis» limpia la pantalla; las ejecuciones permanecen en SQLite, pero aún no hay una pantalla de historial para abrirlas.

## Evaluación y límites conocidos

Las pruebas automáticas cubren contratos, recuperación, API, errores y ciclo de vida. Se ejecutan con:

```powershell
.\.venv\Scripts\python -m pytest -q
cd frontend
npm run build
```

El directorio `evaluation/` incluye casos y scripts reproducibles. La evaluación de recuperación es pequeña: 13 consultas con documentos relevantes etiquetados y cinco sin respuesta. No existe un umbral calibrado de abstención, por lo que la búsqueda vectorial puede devolver resultados aunque no respondan a la pregunta. Las etiquetas disponibles tampoco permiten generalizar las métricas a otros dominios.

En una evaluación de cambios de datos de pago, Qwen3 8B generó una propuesta que entraba en conflicto con la política de ejemplo, pese a que el revisor señaló el problema. También se observaron costes sin respaldo y requisitos añadidos por el modelo. La revisión automática, las citas y la corrección limitada no garantizan exactitud. En consecuencia, no se deben ejecutar decisiones basadas en el informe sin revisión humana.

Los modelos externos pueden presentar límites de cuota o errores temporales. El registro de tokens depende de los datos comunicados por el proveedor y puede ser parcial; cualquier precio mostrado es una referencia hipotética, no una factura. La versión inglesa puede conservar mensajes o documentos en su idioma original. El cliente MCP independiente se ha probado con el mismo SDK, no con otra implementación.

Esta aplicación está pensada para uso local y no incorpora autenticación ni controles de seguridad de producción. Usa información pública o de ejemplo: las peticiones enviadas a Gemini y las consultas de búsqueda web salen del equipo. No expongas la API a Internet sin diseñar autenticación, permisos y protección de datos.
