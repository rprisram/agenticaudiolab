import os
import sys

# 1. SETUP ENVIRONMENT VARIABLES FIRST
# These must exist before the instrumentor starts
os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"] = "http://127.0.0.1:8000"
os.environ["OTEL_SERVICE_NAME"] = "podcast-retrieval-service"

# 2. IMPORT AND INITIALIZE INSTRUMENTATION
from openinference.instrumentation.google_adk import GoogleADKInstrumentor
GoogleADKInstrumentor().instrument()

# 3. NOW IMPORT YOUR AGENTS
# By importing after .instrument(), all ADK classes inside this agent 
# will be properly wrapped with telemetry hooks.
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from podcast_agent.sub_agents.retrieval_agent import retrieval_agent

# Expose the agent
root_agent = retrieval_agent