"""
Eval Runner - Runs the PodcastAgent in eval mode and captures responses.
Uses EVAL_DISABLE_PODCAST=true to skip TTS/MCP, only runs context_retriever → ner_extractor → script_generator.
"""
import asyncio
import os
import ast
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Ensure eval mode is set
os.environ["EVAL_DISABLE_PODCAST"] = "true"


async def run_agent_for_eval(query: str, duration: int = 5) -> dict:
    """
    Runs the PodcastAgent in eval mode and captures all tool outputs.
    
    Returns:
        dict with keys: context, script, ner_results, metadata
    """
    from agents.podcast_generator.agent import create_podcast_app
    
    app = await create_podcast_app(status_update_callback=lambda msg: print(f"[EVAL] {msg}"))
    
    session_service = InMemorySessionService()
    input_data = {
        "query": query,
        "duration": duration,
        "audio_output_path": "eval_output",
        "gen_alt_queries": True,
        "literal_search": False,
        "semantic_fusion_search": False,
        "semantic_refined_fusion_search": True
    }
    
    await session_service.create_session(
        app_name="podcast_generator",
        user_id="eval_user",
        session_id="eval_session",
        state=input_data
    )
    
    runner = Runner(app=app, session_service=session_service)
    content = types.Content(
        role="user",
        parts=[types.Part(text=query)]
    )
    
    result = {"context": "", "script": "", "ner_results": "", "metadata": {}, "tool_trajectory": []}
    
    async for event in runner.run_async(
        user_id="eval_user",
        session_id="eval_session",
        new_message=content
    ):
        author = event.author
        parts = event.content.parts if event.content else []
        
        # Capture intermediate tool outputs as they happen
        for part in parts:
            text_val = ""
            resp_data = {}
            
            # Handle function_response parts
            if hasattr(part, 'function_response') and part.function_response:
                resp_data = part.function_response.response or {}
                text_val = resp_data.get("text", "")
            # Handle text parts from tool role
            elif hasattr(part, 'text') and part.text and event.content.role == 'tool':
                text_val = part.text
            
            if not text_val and not resp_data:
                continue
            
            # Map author to canonical tool name for trajectory
            tool_map = {
                "ContextRetrievalWithGrounding": "context_retriever",
                "context_retriever": "context_retriever",
                "ExtractNERTool": "ner_extractor",
                "ner_extractor": "ner_extractor",
                "ScriptGenerationTool": "script_generator",
                "script_generator": "script_generator"
            }
            
            # Track tool trajectory (only add once per tool)
            canonical = tool_map.get(author)
            if canonical and canonical not in result["tool_trajectory"]:
                result["tool_trajectory"].append(canonical)
            
            # Map tool outputs to result dict
            if author in ("ContextRetrievalWithGrounding", "context_retriever"):
                result["context"] = text_val or str(resp_data)
                print(f"[EVAL] Captured context ({len(result['context'])} chars)")
            elif author in ("ExtractNERTool", "ner_extractor"):
                result["ner_results"] = text_val or str(resp_data)
                print(f"[EVAL] Captured NER results")
            elif author in ("ScriptGenerationTool", "script_generator"):
                result["script"] = text_val or str(resp_data)
                print(f"[EVAL] Captured script ({len(result['script'])} chars)")
        
        # Also parse final PodcastAgent response (has aggregated data)
        if author == "PodcastAgent" and parts:
            try:
                final_result = ast.literal_eval(parts[0].text)
                # Merge - prefer already captured data, fall back to final
                for key in ["context", "script", "ner_results", "metadata"]:
                    if not result.get(key) and final_result.get(key):
                        result[key] = final_result[key]
            except:
                pass
    
    return result


async def run_eval_cases(test_cases: list) -> list:
    """
    Runs agent for each test case and returns list of results.
    
    Args:
        test_cases: List of dicts with 'input_text' key
        
    Returns:
        List of result dicts, one per test case
    """
    results = []
    for i, case in enumerate(test_cases):
        print(f"\n{'='*60}")
        print(f"Running eval case {i+1}/{len(test_cases)}")
        print(f"Input: {case['input_text'][:80]}...")
        print(f"{'='*60}")
        
        result = await run_agent_for_eval(case["input_text"])
        results.append({
            "input": case["input_text"],
            "result": result,
            "rubric_criteria": case.get("expected_output", {}).get("rubric_criteria", {}),
            "expected_actions": case.get("expected_actions", [])
        })
        
        print(f"✓ Captured script ({len(result.get('script', ''))} chars)")
        print(f"✓ Captured context ({len(result.get('context', ''))} chars)")
        print(f"✓ Captured NER results ({len(result.get('ner_results', ''))} chars)")
        print(f"✓ Captured tool_trajectory ({result.get('tool_trajectory', '')})")
    return results


# Quick test
if __name__ == "__main__":
    import json
    
    # Load test cases
    with open("evals/podcast/podcast.test.json", "r") as f:
        test_cases = json.load(f)
    
    results = asyncio.run(run_eval_cases(test_cases))
    
    print("\n" + "="*60)
    print("EVAL RESULTS SUMMARY")
    print("="*60)
    for r in results:
        print(f"\nInput: {r['input'][:50]}...")
        print(f"Context preview: {r['result'].get('context', '')[:2000]}...")
        print(f"NER preview: {r['result'].get('ner_results', '')[:2000]}...")
        print(f"Script preview: {r['result'].get('script', '')[:2000]}...")
        print(f"tool_trajectory preview: {r['result'].get('tool_trajectory', '')[:2000]}...")
