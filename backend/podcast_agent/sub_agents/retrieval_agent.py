"""
sub_agents/retrieval_agent.py
──────────────────────────────
ParallelAgent wrapping three LlmAgents:
  1. vertex_search_agent  — Vertex AI Search grounding → doc chunks + citations
  2. google_search_agent  — Google Search grounding → web snippets
  3. ner_agent            — NER extraction → entity map

CURRENT STATE: Empty file.

NEW STATE:
  - Three LlmAgents each call one tool function
  - Each agent writes its result into session state
  - ParallelAgent runs all three concurrently
  - After parallel phase, session state contains:
      state["vertex_context"]  = {context_text, chunk_count, citations}
      state["google_context"]  = {context_text, snippet_count, web_sources}
      state["ner_result"]      = {Topic, CoreConcept, Subtopics, NotableEntities,
                                  persons, organizations, locations, concepts, ...}

ADK EVENT EMISSION:
  Each LlmAgent fires these ADK lifecycle events automatically:
    - agent_start  → we map this to SSE "agent_started"
    - tool_call    → we map this to SSE "agent_progress"
    - agent_end    → we map this to SSE "agent_complete"
  The event enrichment (adding statusText, citations etc.) happens in
  main.py's event_handler callback — not here.

API AVAILABILITY:
  ParallelAgent is GA in google-adk >= 1.0.0
  LlmAgent is GA in google-adk >= 1.0.0
"""

from typing import Optional
from google.adk.agents import ParallelAgent
from google.adk.tools.tool_context import ToolContext
import logging

#from .direct_tool_agent import DirectToolAgent
from .direct_tool_agent_tracing import DirectToolAgent
from ..tools.ner_extractor import extract_ner
from ..tools.vertex_search import vertex_search_grounding
from ..tools.google_search_tool import google_search_grounding

logger = logging.getLogger(__name__)

# ── Tool wrapper functions ───────────────────────────────────────────────────

async def run_vertex_search(query: str, tool_context: Optional[ToolContext] = None) -> dict:
    """Fetch context from Vertex AI Search."""
    result = await vertex_search_grounding(
        query=query,
        upload_id=tool_context.session.state.get("upload_id") if tool_context else None,
    )
    if tool_context:
        tool_context.session.state["vertex_context"] = result
    return result


async def run_google_search(query: str, tool_context: Optional[ToolContext] = None) -> dict:
    """Fetch Google Insights for the query."""
    result = await google_search_grounding(query=query)
    if tool_context:
        tool_context.session.state["google_context"] = result
    return result


async def run_ner_extraction(query: str, tool_context: Optional[ToolContext] = None) -> dict:
    """Extract named entities and topic structure."""
    vertex_ctx = tool_context.session.state.get("vertex_context", {}) if tool_context else {}
    context_text = vertex_ctx.get("context_text", "") if vertex_ctx else ""

    result = await extract_ner(query=query, context=context_text)
    if tool_context:
        tool_context.session.state["ner_result"] = result
    return result


# ── Individual Agents (No LLM) ───────────────────────────────────────────────

vertex_search_agent = DirectToolAgent(
    name="vertex_search_agent",
    description="Fetches context from Vertex AI Search.",
    tool=run_vertex_search,
)

google_search_agent = DirectToolAgent(
    name="google_search_agent",
    description="Fetches live web insights using Google Search.",
    tool=run_google_search,
)

ner_agent = DirectToolAgent(
    name="ner_agent",
    description="Extracts topic structure from the query.",
    tool=run_ner_extraction,
)

# ── ParallelAgent — runs all three concurrently ───────────────────────────────

retrieval_agent = ParallelAgent(
    name="retrieval_agent",
    description=(
        "Parallel retrieval phase using DirectToolAgents to bypass LLM latency.Runs Vertex AI Search grounding, Google Search grounding, and NER "
        "extraction in parallel. All three results are stored in session state."
    ),
    sub_agents=[
        vertex_search_agent,
        google_search_agent,
        ner_agent,
    ],
)
