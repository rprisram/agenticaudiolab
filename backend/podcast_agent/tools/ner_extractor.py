"""
tools/ner_extractor.py
──────────────────────
Named Entity Recognition tool rewritten for the new ADK LlmAgent pattern.

CURRENT STATE (extractNER_tool.py):
  - Uses BaseTool + ToolContext (old ADK pattern)
  - Reads query from tool_context.state["query"]
  - Returns an ADK Event object directly
  - Hardcoded model 'gemini-3-flash-preview' (deprecated)
  - Has status_update_callback wired manually

NEW STATE (this file):
  - Plain Python module — no BaseTool, no ToolContext
  - Called directly by ner_agent (LlmAgent) as a function tool
  - Model injected via env var MODEL_NAME (swappable)
  - Returns KeyTopicsResult dict → stored in session state by ner_agent
  - ADK event emission handled by LlmAgent lifecycle callbacks, not here

KeyTopics schema (preserved from extractNER_tool.py — same fields):
  Topic, CoreConcept, Subtopics, Context, NotableEntities, Recommendations
  Extended with: persons, organizations, locations for FE entity chips
"""

import os
import json
import logging
from typing import Optional
from pydantic import BaseModel
from typing import List
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

# ── Pydantic schema ─────────────────────────────────────────────────────────
# PRESERVED from extractNER_tool.py + extended with FE-facing entity fields

class KeyTopics(BaseModel):
    """NER extraction result — same schema as extractNER_tool.py + persons/orgs/locations."""
    Topic: str
    CoreConcept: str
    Subtopics: List[str]
    Context: str
    NotableEntities: List[str]   # kept for script generation deepDives_string
    Recommendations: str
    # Extended fields for FE entity chips (new)
    persons: List[str] = []
    organizations: List[str] = []
    locations: List[str] = []
    concepts: List[str] = []     # maps to Subtopics distilled

# ── Gemini client (singleton) ────────────────────────────────────────────────

def _get_client() -> genai.Client:
    use_vertex = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "true").lower() == "true"
    if use_vertex:
        return genai.Client(
            vertexai=True,
            project=os.environ["VERTEX_PROJECT"],
            location=os.environ.get("VERTEX_REGION", "us-central1"),
        )
    return genai.Client(api_key=os.environ["GOOGLE_API_KEY"])

_client: Optional[genai.Client] = None

def get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = _get_client()
    return _client

# ── Model name (swappable via env) ───────────────────────────────────────────
# Set MODEL_NAME in backend/.env to change model without touching code.
# Tested: gemini-2.5-flash | gemini-2.0-flash
# NOTE: gemini-3-flash-preview is deprecated — do NOT use.

def get_model() -> str:
    return os.getenv("MODEL_NAME", "gemini-2.5-flash")

# ── Core function ─────────────────────────────────────────────────────────────

async def extract_ner(query: str, context: str = "") -> dict:
    """
    Run NER extraction on a query + optional grounded context.

    Args:
        query:   The user's podcast query (e.g. "AI in healthcare")
        context: Optional pre-fetched Vertex AI Search context to ground NER

    Returns:
        dict matching KeyTopics schema — stored in session state["ner_result"]

    Called by: ner_agent (LlmAgent with this as a function tool)
    """
    client = get_client()
    model = get_model()

    prompt = f"""Label the main topic or topics in the following text: {query}

    Additional context for grounding:
    {context if context else "None provided — use query only."}

    Instructions:
    1. Identify the primary topic and core concept.
    2. List 3-7 subtopics or secondary themes.
    3. Extract named entities:
       - persons: real people mentioned or implied
       - organizations: companies, institutions, agencies
       - locations: countries, cities, regions
       - concepts: technical terms, theories, methods
    4. Include ALL entities in NotableEntities (union of persons+orgs+locations+concepts).
    5. Provide recommendations for further learning.

    Ensure your output strictly matches the JSON schema provided.
    """

    try:
        response = await client.aio.models.generate_content(
            model=model,
            contents=query,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=KeyTopics.model_json_schema(),
                system_instruction=prompt,
            ),
        )

        # Parse the JSON response
        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        result = json.loads(raw)

        # Ensure extended fields exist (backfill from NotableEntities if absent)
        if not result.get("concepts") and result.get("Subtopics"):
            result["concepts"] = result["Subtopics"][:5]

        logger.info(f"NER extracted: topic={result.get('Topic')}, "
                    f"entities={len(result.get('NotableEntities', []))}")
        return result

    except Exception as e:
        logger.error(f"NER extraction failed: {e}")
        # Return safe fallback so pipeline can continue
        return {
            "Topic": query[:80],
            "CoreConcept": query,
            "Subtopics": [query],
            "Context": "",
            "NotableEntities": [],
            "Recommendations": "",
            "persons": [],
            "organizations": [],
            "locations": [],
            "concepts": [],
        }
