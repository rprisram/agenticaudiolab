import logging
from google.adk.agents import LlmAgent
from google.genai import types
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

# Re-use the schema from ner_extractor.py
class NotableEntities(BaseModel):
    persons: list[str] = Field(default_factory=list)
    organizations: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    concepts: list[str] = Field(default_factory=list)

class KeyTopics(BaseModel):
    topic: str = Field(description="Primary topic of the content")
    subtopics: list[str] = Field(default_factory=list, description="Secondary themes")
    notable_entities: NotableEntities = Field(default_factory=lambda: NotableEntities(), description="Extracted entities")
    recommendations: list[str] = Field(default_factory=list, description="Learning recommendations")
    concepts: list[str] = Field(default_factory=list, description="Extracted technical concepts")

NER_PROMPT = """
You are a highly precise Named Entity Recognition (NER) and Topic Extraction expert.
Your goal is to analyze the provided podcast query or script and extract a structured knowledge graph.

INSTRUCTIONS:
1. Identify the primary topic.
2. List 3-7 subtopics or secondary themes.
3. Extract named entities:
   - persons: real people mentioned or implied
   - organizations: companies, institutions, agencies
   - locations: countries, cities, regions
   - concepts: technical terms, theories, methods
4. Include ALL entities in notable_entities (union of persons+orgs+locations+concepts).
5. Provide recommendations for further learning.

Ensure your output strictly matches the JSON schema provided.
"""

ner_agent_v2 = LlmAgent(
    name="ner_agent_v2",
    description="Extracts topics and entities from the session query using native LLM capabilities.",
    instruction=NER_PROMPT,
    model="gemini-2.5-flash",
    output_schema=KeyTopics,
    output_key="ner_result",
    generate_content_config=types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.0
    )
)
