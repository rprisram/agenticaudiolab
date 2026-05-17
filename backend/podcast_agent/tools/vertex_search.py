"""
tools/vertex_search.py
──────────────────────
Vertex AI Search grounding tool.

CURRENT STATE: Empty file (placeholder).

NEW STATE:
  - Gemini generate_content() with vertex_ai_search retrieval tool
  - Returns chunks + citations dict → stored in session state["vertex_context"]
  - Model/datastore injected via env vars (swappable)
  - Falls back gracefully if datastore is empty (fresh session before any upload)
"""

import os
import logging
from typing import Optional
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ── Config (all from env — never hardcoded) ──────────────────────────────────
# VERTEX_PROJECT       = GCP project ID
# VERTEX_DATASTORE_ID  = Full resource path from Phase 1 setup
# VERTEX_LOCATION      = "global" for most data stores
# MODEL_NAME           = Gemini model name (default: gemini-2.5-flash)

def get_datastore_path() -> str:
    project = os.environ["VERTEX_PROJECT"]
    datastore_id = os.environ["VERTEX_DATASTORE_ID"]
    location = os.environ.get("VERTEX_LOCATION", "global")
    # If user passed a full resource path already, use it as-is
    if datastore_id.startswith("projects/"):
        return datastore_id
    return (
        f"projects/{project}/locations/{location}"
        f"/collections/default_collection/dataStores/{datastore_id}"
    )

def get_client() -> genai.Client:
    return genai.Client(
        vertexai=True,
        project=os.environ["VERTEX_PROJECT"],
        location=os.environ.get("VERTEX_REGION", "us-central1"),
    )

def get_model() -> str:
    return os.getenv("MODEL_NAME", "gemini-2.5-flash")

# ── Core function ─────────────────────────────────────────────────────────────

async def vertex_search_grounding(query: str, upload_id: Optional[str] = None) -> dict:
    """
    Run Vertex AI Search grounding for the given query.

    Args:
        query:     User's podcast topic query
        upload_id: Optional — if set, filter results to this upload session
                   (requires documents tagged with upload_id at import time)

    Returns:
        {
          "context_text": str,       # merged chunk text for script generation
          "chunk_count": int,
          "citations": [             # for FE GroundingPanel
            {"source_uri": str, "title": str, "page": int|None}
          ]
        }

    Stored in: session state["vertex_context"]
    Called by: vertex_search_agent (LlmAgent)

    KNOWN LIMITATION:
        Vertex AI Search filter by metadata (upload_id) requires documents to be
        imported with custom metadata. The import_documents() call in upload.py
        must tag each document. Without a tagged upload, all docs in the store
        are searched (correct behavior for demo).
    """
    client = get_client()
    model = get_model()
    datastore = get_datastore_path()

    # Build filter expression if upload_id provided
    # Vertex AI Search filter syntax: field_path: "value"
    # Requires metadata field "upload_id" set at import time (see upload.py)
    filter_expr = None
    if upload_id:
        filter_expr = f'upload_id: "{upload_id}"'

    retrieval_config = types.Retrieval(
        vertex_ai_search=types.VertexAISearch(
            datastore=datastore,
            # filter=filter_expr  # Uncomment when upload metadata tagging is confirmed
        )
    )

    grounding_tool = types.Tool(retrieval=retrieval_config)

    try:
        response = await client.aio.models.generate_content(
            model=model,
            contents=f"Retrieve and summarize all relevant information about: {query}",
            config=types.GenerateContentConfig(
                tools=[grounding_tool],
                temperature=0.0,  # Deterministic for retrieval
            ),
        )

        # Extract grounding metadata
        citations = []
        context_parts = []

        candidate = response.candidates[0] if response.candidates else None
        if candidate:
            context_parts.append(candidate.content.parts[0].text if candidate.content.parts else "")

            grounding_meta = getattr(candidate, "grounding_metadata", None)
            if grounding_meta:
                for chunk in getattr(grounding_meta, "grounding_chunks", []) or []:
                    retrieved = getattr(chunk, "retrieved_context", None)
                    if retrieved:
                        citations.append({
                            "source_uri": getattr(retrieved, "uri", ""),
                            "title": getattr(retrieved, "title", ""),
                            "page": None,
                        })

        context_text = "\n\n".join(p for p in context_parts if p)

        logger.info(f"Vertex Search: {len(citations)} citations for query='{query[:60]}'")

        return {
            "context_text": context_text,
            "chunk_count": len(citations),
            "citations": citations,
        }

    except Exception as e:
        logger.error(f"Vertex Search grounding failed: {e}")
        # Non-fatal: pipeline continues with empty context
        # Script agent will note context unavailability
        return {
            "context_text": "",
            "chunk_count": 0,
            "citations": [],
            "error": str(e),
        }
