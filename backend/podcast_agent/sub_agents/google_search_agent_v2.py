import logging
from google.adk.agents import LlmAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.tools.google_search_tool import GoogleSearchTool
from google.genai import types

logger = logging.getLogger(__name__)

# 1. DEFINE NATIVE ADK TOOL
google_search_tool = GoogleSearchTool()

# 2. DEFINE CALLBACK TO SAVE STATE (Commented out for performance testing)
# async def save_google_context(callback_context: CallbackContext):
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
#     sources = []
#     
#     # Extract native grounding metadata if available
#     if event.grounding_metadata:
#         gm = event.grounding_metadata
#         for metadata in getattr(gm, "search_entry_point", []) or []:
#             # Note: Google Search metadata structure differs slightly from Vertex
#             pass 
#         
#         # We can also check grounding_chunks if applicable
#         for chunk in getattr(gm, "grounding_chunks", []) or []:
#             web = getattr(chunk, "web", None)
#             if web:
#                 sources.append({
#                     "uri": getattr(web, "uri", ""),
#                     "title": getattr(web, "title", ""),
#                 })
#     
#     callback_context.state["google_context"] = {
#         "context_text": text,
#         "source_count": len(sources),
#         "sources": sources
#     }
#     logger.info(f"Google Search V2: Saved context with {len(sources)} sources.")

# 3. DEFINE AGENT
google_search_agent_v2 = LlmAgent(
    name="google_search_agent_v2",
    description="Searches the web using native Gemini Google Search grounding.",
    instruction="You are a research assistant. Use the provided search tool to find the latest information on the web. Return a comprehensive summary with key facts.",
    tools=[google_search_tool],
    model="gemini-2.5-flash",
    output_key="google_context"
    # after_agent_callback=save_google_context
)
