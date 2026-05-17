"""
podcast_agent/agent.py
───────────────────────
Root SequentialAgent — the entry point for the entire pipeline.

CURRENT STATE: Empty file.

NEW STATE:
  - SequentialAgent chaining: retrieval_agent → script_agent → tts_agent
  - This is what ADK's adk api_server exposes as "podcast_agent"
  - The root_agent variable name is required by adk api_server autodiscovery

ADK API SERVER CONVENTION:
  When you run: adk api_server --agent_module podcast_agent
  ADK looks for: podcast_agent.agent.root_agent
  The variable MUST be named "root_agent" for auto-discovery.
  If you change the pipeline structure, only this file changes.
"""

import os
from google.adk.agents import SequentialAgent

from .sub_agents.retrieval_agent_v3 import retrieval_agent_v3
from .sub_agents.script_agent import script_generation_agent
from .sub_agents.tts_agent import tts_agent


# ── Root agent — ADK api_server entry point ───────────────────────────────────

root_agent = SequentialAgent(
    name="podcast_pipeline",
    description=(
        "End-to-end ephemeral podcast generation pipeline: "
        "Parallel retrieval (Vertex AI Search + Google Search + NER) → "
        "Script generation → TTS synthesis via MCP/zrok → local MLX."
    ),
    sub_agents=[
        retrieval_agent_v3,        # Step 1: ParallelAgent (3 concurrent agents)
        script_generation_agent,   # Step 2: Script gen from merged context
        tts_agent,                 # Step 3: MCP TTS via zrok → Mac
    ],
)
