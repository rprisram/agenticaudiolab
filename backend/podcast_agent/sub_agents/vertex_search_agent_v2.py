import os
import logging
from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.tools.vertex_ai_search_tool import VertexAiSearchTool
from google.genai import types

logger = logging.getLogger(__name__)

def get_datastore_path() -> str:
    project = os.environ["VERTEX_PROJECT"]
    datastore_id = os.environ["VERTEX_DATASTORE_ID"]
    location = os.environ.get("VERTEX_LOCATION", "global")
    if datastore_id.startswith("projects/"):
        return datastore_id
    return (
        f"projects/{project}/locations/{location}"
        f"/collections/default_collection/dataStores/{datastore_id}"
    )

# 1. DEFINE NATIVE ADK TOOL
grounding_tool = VertexAiSearchTool(data_store_id=get_datastore_path())

# 2. DEFINE CALLBACK TO SAVE STATE (Commented out for performance testing)
# async def save_vertex_context(callback_context: CallbackContext):
#     """
#     Extracts grounding metadata from the LLM response and saves it to session state.
#     """
#     # Filter events for this invocation to find the last response
#     invocation_events = [
#         e for e in callback_context.session.events 
#         if e.invocation_id == callback_context.invocation_id
#     ]
#     if not invocation_events:
#         return
#     
#     event = invocation_events[-1]
#     if not event.content or not event.content.parts:
#         return
#
#     text = event.content.parts[0].text
#     citations = []
#     
#     # Extract native grounding metadata if available
#     if event.grounding_metadata:
#         gm = event.grounding_metadata
#         for chunk in getattr(gm, "grounding_chunks", []) or []:
#             retrieved = getattr(chunk, "retrieved_context", None)
#             if retrieved:
#                 citations.append({
#                     "source_uri": getattr(retrieved, "uri", ""),
#                     "title": getattr(retrieved, "title", ""),
#                     "page": None,
#                 })
#     
#     callback_context.state["vertex_context"] = {
#         "context_text": text,
#         "chunk_count": len(citations),
#         "citations": citations
#     }
#     logger.info(f"Vertex Search V2: Saved context with {len(citations)} citations.")

# 3. DEFINE AGENT
vertex_search_agent_v2 = LlmAgent(
    name="vertex_search_agent_v2",
    description="Searches internal documentation using native Vertex AI Search grounding.",
    instruction="You are a research assistant. Use the provided search tool to retrieve and summarize information. Return a concise but comprehensive summary.",
    tools=[grounding_tool],
    model="gemini-2.5-flash",
    output_key="vertex_context"
    # after_agent_callback=save_vertex_context
)
