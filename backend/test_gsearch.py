import asyncio
from google import genai
from google.genai import types
import os

async def main():
    client = genai.Client(vertexai=True, project=os.environ["VERTEX_PROJECT"], location=os.environ.get("VERTEX_REGION", "us-central1"))
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents="What is the latest AI news?",
        config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())])
    )
    if response.candidates and response.candidates[0].grounding_metadata:
        print(response.candidates[0].grounding_metadata)
    else:
        print("No grounding metadata")

asyncio.run(main())
