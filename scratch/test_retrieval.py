import os
import sys
import asyncio
import logging

# Ensure backend directory is in python path
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "backend", ".env"))

# Configure logging
logging.basicConfig(level=logging.WARNING)

from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai import types

from podcast_agent.sub_agents.retrieval_agent_v3 import retrieval_agent_v3

async def main():
    print("Initializing ADK Runner for retrieval_agent_v3...")
    
    runner = Runner(
        app_name="podcast_agent",
        agent=retrieval_agent_v3,
        session_service=InMemorySessionService(),
        auto_create_session=True,
    )
    
    print("\nRunning parallel retrieval on query 'Google Agent Development Kit'...\n")
    
    new_message = types.Content(parts=[types.Part(text="Tell me about Google Agent Development Kit")])
    
    # Run the agent async and stream events
    async for event in runner.run_async(user_id="test_user", session_id="test_session", new_message=new_message):
        print("="*60)
        print(f"JSON FOR {event.author}:")
        print(event.model_dump_json(by_alias=True, indent=2))
        print("="*60 + "\n")

if __name__ == "__main__":
    asyncio.run(main())
