import os
import sys

# Ensure backend directory is in the path for absolute imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from podcast_agent.agent import root_agent

# Expose the full pipeline agent as the root for this testing app
root_agent = root_agent
