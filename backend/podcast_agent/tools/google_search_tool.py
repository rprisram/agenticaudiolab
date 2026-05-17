"""
tools/google_search_tool.py
───────────────────────────
Google Search grounding tool using ADK built-in google_search tool.

CURRENT STATE: File does not exist.

NEW STATE:
  - Uses ADK's built-in google_search tool via Gemini generate_content
  - Returns web snippets + citations → stored in session state["google_context"]
  - Runs in parallel with vertex_search_grounding and extract_ner

API AVAILABILITY NOTE:
  The google_search grounding tool is available as a first-class ADK primitive:
    from google.adk.tools import google_search  (ADK >= 1.0.0)
  Alternatively, use google.genai.types.GoogleSearch in generate_content tools=[].
  Both approaches work; this file uses the genai types approach for consistency
  with vertex_search.py.
"""

import os
import logging
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


def get_client() -> genai.Client:
    return genai.Client(
        vertexai=True,
        project=os.environ["VERTEX_PROJECT"],
        location=os.environ.get("VERTEX_REGION", "us-central1"),
    )

def get_model() -> str:
    return os.getenv("MODEL_NAME", "gemini-2.5-flash")


async def google_search_grounding(query: str) -> dict:
    """
    Run Google Search grounding for the given query.

    Args:
        query: User's podcast topic query

    Returns:
        {
          "context_text": str,        # web search summary for script generation
          "snippet_count": int,
          "web_sources": [            # for FE GroundingPanel (web section)
            {"uri": str, "title": str}
          ],
          "search_queries": [str]     # queries Gemini actually issued
        }

    Stored in: session state["google_context"]
    Called by: google_search_agent (LlmAgent)

    API NOTE:
        google_search grounding requires Vertex AI Gemini endpoint (vertexai=True).
        It is NOT available through the Gemini Developer API (api_key= path).
        Ensure GOOGLE_GENAI_USE_VERTEXAI=true in backend/.env.

    KNOWN LIMITATION:
        Google Search grounding is subject to Google's SafeSearch and content
        policies. Queries about sensitive topics may return fewer results.
        The pipeline handles empty results gracefully (continues with Vertex only).
    """
    client = get_client()
    model = get_model()

    google_search_tool = types.Tool(
        google_search=types.GoogleSearch()
    )

    try:
        response = await client.aio.models.generate_content(
            model=model,
            contents=f"Find the latest information and insights about: {query}",
            config=types.GenerateContentConfig(
                tools=[google_search_tool],
                temperature=0.0,
            ),
        )

        web_sources = []
        search_queries = []
        context_parts = []

        candidate = response.candidates[0] if response.candidates else None
        if candidate:
            if candidate.content and candidate.content.parts:
                context_parts.append(candidate.content.parts[0].text)

            grounding_meta = getattr(candidate, "grounding_metadata", None)
            if grounding_meta:
                # Extract web search queries issued
                for q in getattr(grounding_meta, "web_search_queries", []) or []:
                    search_queries.append(q)

                # Extract grounding chunks (web sources)
                for chunk in getattr(grounding_meta, "grounding_chunks", []) or []:
                    web = getattr(chunk, "web", None)
                    if web:
                        web_sources.append({
                            "uri": getattr(web, "uri", ""),
                            "title": getattr(web, "title", ""),
                        })

        context_text = "\n\n".join(p for p in context_parts if p)

        logger.info(f"Google Search: {len(web_sources)} sources, "
                    f"queries={search_queries[:2]}")

        return {
            "context_text": context_text,
            "snippet_count": len(web_sources),
            "web_sources": web_sources,
            "search_queries": search_queries,
        }

    except Exception as e:
        logger.error(f"Google Search grounding failed: {e}")
        return {
            "context_text": "",
            "snippet_count": 0,
            "web_sources": [],
            "search_queries": [],
            "error": str(e),
        }
