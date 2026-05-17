import logging
from google.adk.agents import ParallelAgent
from .ner_agent_v2 import ner_agent_v2
from .vertex_search_agent_v2 import vertex_search_agent_v2
from .google_search_agent_v2 import google_search_agent_v2

logger = logging.getLogger(__name__)

# Orchestrate the "First-Class" Agents in Parallel
retrieval_agent_v3 = ParallelAgent(
    name="retrieval_agent_v3",
    description="Optimized retrieval pipeline using native ADK LlmAgents with direct grounding tools.",
    sub_agents=[
        vertex_search_agent_v2,
        google_search_agent_v2,
        ner_agent_v2
    ]
)
