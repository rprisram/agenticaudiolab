import os
import sys

# Ensure backend directory is in the path for absolute imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from podcast_agent.sub_agents.retrieval_agent import google_search_agent

# Expose the agent as root_agent so ADK Web UI discovers it as an app
root_agent = google_search_agent
