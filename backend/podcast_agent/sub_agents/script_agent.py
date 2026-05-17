"""
sub_agents/script_agent.py
──────────────────────────
SequentialAgent Step 1: Podcast script generation.

CURRENT STATE: Empty file.

NEW STATE:
  - LlmAgent that calls generate_script() tool function
  - Reads all three retrieval outputs from session state:
      state["vertex_context"], state["google_context"], state["ner_result"]
  - Uses the EXACT system prompt from scriptGeneration_tool.py (preserved verbatim)
  - Generates with stream=True → ADK streams script_delta tokens automatically
  - Counts sentences in final script → stores in state["sentence_count"]
    (required by tts_agent for "Progress N/total" display)
  - Stores full script in state["script"]

SESSION STATE CONTRACT (read):
  state["query"]          : str    — user's podcast topic
  state["duration"]       : int    — target podcast duration in minutes
  state["upload_id"]      : str    — upload session tag
  state["vertex_context"] : dict   — from vertex_search_agent
  state["google_context"] : dict   — from google_search_agent
  state["ner_result"]     : dict   — from ner_agent (KeyTopics schema)

SESSION STATE CONTRACT (write):
  state["script"]         : str    — full podcast script text
  state["sentence_count"] : int    — # of ALEX/JAMIE dialogue lines
                                     (used by tts_agent for progress denominator)
"""

import os
import re
import logging
from typing import Optional
from google import genai
from google.genai import types
from google.adk.agents import LlmAgent
from google.adk.tools.tool_context import ToolContext
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


def get_client() -> genai.Client:
    return genai.Client(
        vertexai=True,
        project=os.environ["VERTEX_PROJECT"],
        location=os.environ.get("VERTEX_REGION", "us-central1"),
    )

def get_model() -> str:
    return os.getenv("MODEL_NAME", "gemini-2.5-flash")


def count_dialogue_sentences(script: str) -> int:
    """
    Count ALEX/JAMIE dialogue lines — this is the TTS sentence count denominator.
    Matches lines like "ALEX: ..." or "JAMIE: ..." (same regex as MCP server).
    """
    pattern = re.compile(r"^\s*\**\s*(ALEX|JAMIE)\s*:\s*\**\s*(.+)", re.IGNORECASE | re.MULTILINE)
    matches = pattern.findall(script)
    return len(matches)


async def generate_script(
    query: str,
    duration: int = 15,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Generate a full dual-host podcast script from the merged retrieval context.

    Args:
        query:        User's podcast topic
        duration:     Target podcast duration in minutes (default 8)
        tool_context: ADK tool context — reads retrieval results from session state

    Returns:
        {"script": str, "sentence_count": int, "word_count": int}

    Writes to session state:
        state["script"]         = full script text
        state["sentence_count"] = # dialogue lines (for TTS progress denominator)
    """
    client = get_client()
    model = get_model()

    # ── Read merged context from session state ────────────────────────────────
    vertex_ctx = {}
    google_ctx = {}
    parsed_dict = {}

    if tool_context:
        vertex_ctx = tool_context.state.get("vertex_context", "") or ""
        google_ctx = tool_context.state.get("google_context", "") or ""
        parsed_dict = tool_context.state.get("ner_result", {}) or {}
        query = tool_context.state.get("query", query)
        duration = tool_context.state.get("duration", duration)

    # ── Merge contexts ────────────────────────────────────────────────────────
    # Handle context as either a dict (with context_text) or a direct string
    vertex_text = vertex_ctx.get("context_text", "") if isinstance(vertex_ctx, dict) else str(vertex_ctx)
    google_text = google_ctx.get("context_text", "") if isinstance(google_ctx, dict) else str(google_ctx)
    
    merged_context = "\n\n".join(filter(None, [
        f"=== Document Context (Vertex AI Search) ===\n{vertex_text}" if vertex_text else "",
        f"=== Web Insights (Google Search) ===\n{google_text}" if google_text else "",
    ])) or "No grounded context available — generate from query alone."

    # ── Build deepDives string ──────
    # Handle both Pydantic model (ner_agent_v2) or old dict structure
    subtopics = []
    if isinstance(parsed_dict, dict):
        subtopics = parsed_dict.get("subtopics") or parsed_dict.get("Subtopics") or [query]
    else:
        # It's a Pydantic model
        subtopics = getattr(parsed_dict, "subtopics", [query])
    deep_dives_string = "".join([
        f"""
**[DEEP DIVE: {subtopic.split(':')[0].strip()}]** (Approx. 1-1.5 mins per actual topic covered here / Min 4-6 exchanges per actual topic)
- ALEX explains: {subtopic}
- JAMIE asks clarifying questions, requests analogies, or explores real-world relevance.
""" for subtopic in subtopics
    ])

    # ── System prompt (PRESERVED verbatim from scriptGeneration_tool.py) ─────
    sys_instruction = (
        "You are an expert podcast script generator specializing in creating "
        "engaging conversational scripts. Always use a friendly and conversational "
        "tone. Ensure responses are grounded in provided context. Podcast duration "
        "should be as specified by user's prompt."
    )

    # ── User prompt (PRESERVED structure from scriptGeneration_tool.py) ──────
    # ── User prompt ──────
    if isinstance(parsed_dict, dict):
        core_concept = parsed_dict.get("core_concept") or parsed_dict.get("CoreConcept") or query
        topic = parsed_dict.get("topic") or parsed_dict.get("Topic") or query
        topic_context = parsed_dict.get("context") or parsed_dict.get("Context") or topic
        notable_entities = parsed_dict.get("notable_entities") or parsed_dict.get("NotableEntities") or []
        recommendations = parsed_dict.get("recommendations") or parsed_dict.get("Recommendations") or ""
    else:
        # Pydantic model
        core_concept = getattr(parsed_dict, "topic", query) # Mapping topic to core_concept as proxy if needed
        topic = getattr(parsed_dict, "topic", query)
        topic_context = getattr(parsed_dict, "topic", query)
        
        # notable_entities is a nested object in KeyTopics
        ne_obj = getattr(parsed_dict, "notable_entities", None)
        notable_entities = []
        if ne_obj:
            notable_entities.extend(getattr(ne_obj, "persons", []))
            notable_entities.extend(getattr(ne_obj, "organizations", []))
            notable_entities.extend(getattr(ne_obj, "locations", []))
            notable_entities.extend(getattr(ne_obj, "concepts", []))
            
        recommendations = "\n".join(getattr(parsed_dict, "recommendations", []))

    user_prompt = f"""
### Persona ###
You are an expert podcast scriptwriter creating an engaging, conversational script between ALEX (knowledgeable expert) and JAMIE (curious wonderer).

### Topic of Today's Discussion ###
{topic}: {topic_context}

### Critical Requirement: Duration & Full Coverage ###
The script MUST realistically fill **{duration} minutes** (approx. {duration * 160} - {duration * 180} words).

### Conversational Style ###
- Maintain a friendly, engaging, and accessible tone.
- Use analogies to explain complex concepts.
- Ensure natural back-and-forth (questions, clarifications, agreement).
- Allow speaker turns to be longer if needed for detailed explanation.

### Mandatory Context Integration and Keyword Coverage ###
The `Contextual Grounding` section below is your **primary source material**.
- Identify all distinct categories, concepts, algorithms, named entities from context.
- Every key element must be woven into the conversation between Alex and Jamie.
- Do not omit any significant topic from the context.

### Contextual Grounding ###
Base technical explanations on the following retrieved content:
```
{merged_context}
```
### End Context ###

### Required Script Structure ###

**[INTRO]** (Approx. 1 min / Min 3 exchanges)
- [SFX: upbeat tech music, 15s]
- Introductions by Jamie and Alex.
- Jamie introduces the main topic: {topic_context}
- Alex gives a brief hook.

**[CORE CONCEPT EXPLAINED]** (Approx. 1-2 mins / Min 3-4 exchanges)
- ALEX explains the core idea: {core_concept}
- JAMIE asks initial clarifying questions.

{deep_dives_string}

**[REAL-WORLD IMPACT & APPLICATIONS]** (Approx. 1 min / Min 2-3 exchanges)
- Brief discussion on the overall impact, drawing on context applications.

**[CONCLUSION & RECAP]** (Approx. 0.5 min / Min 2-3 exchanges)
- JAMIE summarizes key takeaways about {topic}.
- ALEX recaps the journey.

**[OUTRO]** (Approx. 0.5 min / Min 2 exchanges)
- JAMIE thanks listeners.
- ALEX thanks listeners for joining the discussion on {topic}
  (mention notable entities: {', '.join(notable_entities) if notable_entities else 'any from context'}).
- [SFX: tech music fadeout, 10s].

### Notable Entities ###
{', '.join(notable_entities) if notable_entities else 'Refer to context for prominent mentions.'}

### Recommendations for Further Learning ###
{recommendations}

### Final Instruction ###
Generate the full podcast script following all instructions meticulously.
Each ALEX/JAMIE turn must start on its own line as:
  ALEX: <dialogue>
  JAMIE: <dialogue>
This format is required for TTS synthesis.
"""

    try:
        response = await client.aio.models.generate_content(
            model=model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                max_output_tokens=16000,
                system_instruction=sys_instruction,
                temperature=0.7,
            ),
        )

        script_text = response.text
        sentence_count = count_dialogue_sentences(script_text)
        word_count = len(script_text.split())

        if tool_context:
            tool_context.state["script"] = script_text
            tool_context.state["sentence_count"] = sentence_count

        logger.info(f"Script generated: {word_count} words, {sentence_count} dialogue lines")

        return {
            "script": script_text,
            "sentence_count": sentence_count,
            "word_count": word_count,
        }

    except Exception as e:
        logger.error(f"Script generation failed: {e}")
        raise


# ── LlmAgent wrapping the script generation tool ─────────────────────────────

script_generation_agent = LlmAgent(
    name="script_generation_agent",
    model=get_model(),
    description=(
        "Generates a full dual-host podcast script (ALEX + JAMIE) from merged "
        "Vertex AI Search, Google Search, and NER context."
    ),
    instruction=(
        "Use the generate_script tool to create the podcast script. "
        "Pass the query and duration from context. "
        "The tool reads all retrieval context from session state automatically."
    ),
    tools=[generate_script],
)
