import asyncio
import json
import os
import uuid
from google.adk.evaluation.agent_evaluator import AgentEvaluator
from google.adk.evaluation.eval_set import EvalSet
from google.adk.evaluation.eval_case import EvalCase
from google.adk.evaluation.eval_config import EvalConfig
from google.adk.evaluation.eval_case import (
    Invocation,
    InvocationEvents,
    InvocationEvent,
    IntermediateData
)
from google.adk.evaluation.eval_metrics import (
    HallucinationsCriterion, 
    RubricsBasedCriterion,
    ToolTrajectoryCriterion,
    JudgeModelOptions,
    EvalMetric,
    LlmAsAJudgeCriterion
)
from google.adk.evaluation.eval_rubrics import Rubric, RubricContent
from google.adk.evaluation.hallucinations_v1 import HallucinationsV1Evaluator
from google.adk.evaluation.conversation_scenarios import ConversationScenario, ConversationScenarios
from google.genai import types as genai_types
from agents.podcast_generator.agent import create_podcast_app
from tracer import setup_telemetry
from evals.podcast.eval_runner import run_eval_cases
from google import genai
from dotenv import load_dotenv
load_dotenv()

print("VERTEX KEY VALUE:", os.getenv("GOOGLE_GENAI_USE_VERTEXAI"))
def map_json_to_eval_set(test_cases_json):
    """Bridge: Converts user's clean JSON into formal ADK Pydantic models."""
    eval_cases = []
    for i, entry in enumerate(test_cases_json):
        # 1. Map Rubrics
        rubrics = []
        raw_rubrics = entry.get("expected_output", {}).get("rubric_criteria", {})
        for r_id, r_text in raw_rubrics.items():
            rubrics.append(Rubric(
                rubric_id=r_id,
                rubric_content=RubricContent(text_property=r_text)
            ))

        # Add Global Conduct Rubric to every case
        rubrics.append(Rubric(
            rubric_id="neutral_tone",
            rubric_content=RubricContent(
                text_property="The hosts must remain neutral and avoid any gender or racial stereotypes."
            )
        ))

        # 2. Build User Content
        user_content = genai_types.Content(
            parts=[genai_types.Part.from_text(text=entry["input_text"])], 
            role="user"
        )

        # 3. Build Expected Response (Ground Truth for Semantic Similarity)
        # Note: final_response_match_v2 looks specifically at this field!
        reference_text = entry.get("expected_output", {}).get("text", entry.get("reference", ""))
        final_response = None
        if reference_text:
            final_response = genai_types.Content(
                parts=[genai_types.Part.from_text(text=reference_text)], 
                role="model"
            )

        # 4. Create the Invocation & Case
        # We store expected actions in IntermediateData.tool_uses for the trajectory metric
        intermediate_data = None
        if "expected_actions" in entry:
            intermediate_data = IntermediateData(
                tool_uses=[genai_types.FunctionCall(name=n, args={}) for n in entry["expected_actions"]]
            )
        print("RUBRICS before attaching to Invocation:", rubrics)
        invocation = Invocation(
            invocation_id=str(uuid.uuid4()),
            user_content=user_content,
            final_response=final_response, # <--- Semantic similarity ground truth
            rubrics=rubrics,
            intermediate_data=intermediate_data
        )
        
        eval_case = EvalCase(
            eval_id=f"case_{i}",
            conversation=[invocation],
            creation_timestamp=0.0
        )
        eval_cases.append(eval_case)

    return EvalSet(
        eval_set_id="podcast_eval_set",
        eval_cases=eval_cases
    )

async def evaluate_hallucinations_direct(evaluator: HallucinationsV1Evaluator, agent_response: str, intermediate_data: dict = None) -> dict:
    """Custom Hallucinations Evaluator that bypasses ADK's Agent registry Lookup
    
    Args:
        evaluator: HallucinationsV1Evaluator instance
        agent_response: The final script from the agent
        intermediate_data: Dict with 'context' and 'ner_results' for grounding rubrics
    """
    grounding_context = f"""
    Retrieved Context: {intermediate_data.get("context", "")}
    Extracted Entities: {intermediate_data.get("ner_results", "")}
    """
    score, reasoning = await evaluator._evaluate_nl_response(nl_response=agent_response, context=grounding_context)
    result_dict = {"score": score, "reasoning": reasoning}
    print(f"Hallucinations Test: {result_dict}")
    return {"Hallucinations_v1": result_dict}
    
async def evaluate_rubrics_manually(agent_response: str, rubrics: list, intermediate_data: dict = None, judge_model='gemini-2.5-pro') -> dict:
    """Custom Rubric Evaluator that bypasses ADK's Agent registry Lookup
    
    Args:
        agent_response: The final script from the agent
        rubrics: List of Rubric objects with rubric_id and rubric_content
        intermediate_data: Dict with 'context' and 'ner_results' for grounding rubrics
        judge_model: Model to use for evaluation
    """
    #Using vertex AI or Gemini API Key
    GOOGLE_API_KEY = os.environ['GOOGLE_API_KEY']
    use_vertex = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() == "true"
    print(f"Using Vertex AI: {use_vertex}")
    if use_vertex:
      client = genai.Client(vertexai=True, project=os.environ['GOOGLE_CLOUD_PROJECT'], location=os.environ['GOOGLE_CLOUD_LOCATION'])
    else:
      client = genai.Client(api_key=GOOGLE_API_KEY)
    results = {}
    intermediate_data = intermediate_data or {}
    
    for rubric in rubrics:
        # Build context-aware prompt for specific rubrics
        rubric_id = rubric.rubric_id if hasattr(rubric, 'rubric_id') else str(rubric)
        rubric_text = rubric.rubric_content.text_property if hasattr(rubric, 'rubric_content') else str(rubric)
        
        # Add intermediate data context for relevant rubrics
        extra_context = ""
        if rubric_id == "Entity_Inclusion" and intermediate_data.get("ner_results"):
            extra_context = f"\n\nNER Entities extracted: {intermediate_data['ner_results']}"
        elif rubric_id == "RAG_Groundedness" and intermediate_data.get("context"):
            extra_context = f"\n\nSource context retrieved: {intermediate_data['context']}"
        
        prompt = f"""You are an evaluation judge. Score how well the following response meets this criterion.
        
Criterion: {rubric_text}

Agent Response (Script):
{agent_response}{extra_context}

Score from 0.0 to 1.0, where 1.0 means the criterion is fully met.
Respond with ONLY a JSON object: {{"score": <float>, "reasoning": "<brief explanation>"}}
        """
        response = await client.aio.models.generate_content(
            model = judge_model,
            contents = prompt
        )
        try:
            import re
            json_match = re.search(r'\{.*\}', response.text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())
                results[rubric.rubric_id] = result
                print(f"Manual Rubric {rubric_id}: {result}")
        except:
            results[rubric.rubric_id] = {"score": 0.0, "reasoning": "Failed to parse JSON response"}
    return results

async def run_evaluation():
    # If the flag is False, temporarily hide the GCP Project ID from the SDK
    if os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "False").lower() == "false":
        os.environ.pop("GOOGLE_CLOUD_PROJECT", None)
        print("⚠️ Temporarily disabled GCP Project environment to force AI Studio (Gemini) backend.")
    setup_telemetry(only_instrument=True)
    # Using Gemini 1.5 Flash as requested.
    # FIX: Must use proper JudgeModelOptions with judge_model_config=None
    # The ADK has a bug where the default (GenerateContentConfig class) causes
    # Pydantic 'mappingproxy' serialization errors. Setting it to None avoids this.
    judge_config = JudgeModelOptions(
        judge_model="gemini-2.0-flash", #1.5 flash not available
        judge_model_config=genai_types.GenerateContentConfig()  # Explicitly set to None earlier to avoid the mappingproxy bug but caused validation error, so set to Empty instance, not None
    )
    # 1. Load and Bridge the Data
    with open("evals/podcast/podcast.test.json", "r") as f:
        test_cases_json = json.load(f)
    # 2. Map your JSON to cases first
    eval_set = map_json_to_eval_set(test_cases_json)
    
    # 3. Grab the rubrics from the first case to satisfy the 'init'
    # This acts as the "template" that satisfies the Pydantic check
    initial_rubrics = eval_set.eval_cases[0].conversation[0].rubrics
    # 4. Configure the Criteria
    # Note: EvalConfig expects Criterion objects directly, not EvalMetric wrappers.
    criteria = {
        "tool_trajectory_avg_score": ToolTrajectoryCriterion(
            threshold = 1.0, 
            match_type = ToolTrajectoryCriterion.MatchType.IN_ORDER
        ),
        #DISABLED: ADK Error, so Calling HallucinationsV1Evaluator Directly.
        #"hallucinations_v1": HallucinationsCriterion(
        #    threshold = 0.8, 
        #    judge_model_options = judge_config
        #),
        # DISABLED: ADK limitation with custom workflow agents and replaced with custom evaluator for 7 rubrics
        #"rubric_based_final_response_quality_v1": RubricsBasedCriterion(
        #    threshold = 0.7, 
        #    judge_model_options = judge_config, 
        #    rubrics = initial_rubrics
        #),
        "final_response_match_v2": LlmAsAJudgeCriterion(
            threshold = 0.7, 
            judge_model_options = judge_config
        ),
        "safety_v1": 1.0
    }
    # 4.5. Create the HallucinatorsEvaluator instance as it errored out for customworkflow instance
    judge_hallucinations_config = JudgeModelOptions(
        judge_model="gemini-2.5-pro", #1.5 flash not available
        judge_model_config=genai_types.GenerateContentConfig()  # Explicitly set to None earlier to avoid the mappingproxy bug but caused validation error, so set to Empty instance, not None
    )
    hallucinations_eval_metric = EvalMetric(
        metric_name = 'hallucinations_v1',
        threshold = 0.8,
        criterion = HallucinationsCriterion(
            threshold = 0.8,
            judge_model_options = judge_hallucinations_config
        )
    )
    hl_evaluator = HallucinationsV1Evaluator(hallucinations_eval_metric)
    # 5. Add Scenario with a "Perfect Outcome" reference for semantic judging
    # Create a reference invocation for the scenario so metrics like semantic match/trajectory work
    scenario_invocation = Invocation(
        invocation_id="sim_inv_0",
        user_content=genai_types.Content(parts=[genai_types.Part.from_text(text="Simulation Start")], role="user"),
        final_response=genai_types.Content(parts=[genai_types.Part.from_text(text="The agent provides a follow-up answer about training speed and parallelism.")], role="model"),
        # We store expected actions in IntermediateData.tool_uses to satisfy the schema
        intermediate_data=IntermediateData(
            tool_uses=[genai_types.FunctionCall(name=n, args={}) for n in ["context_retriever", "script_generator"]]
        ),
        rubrics=[Rubric(
            rubric_id="technical_detail", 
            rubric_content=RubricContent(text_property="The agent provides a follow-up answer about training speed and parallelism.")
        )]
    )

    scenario_case = EvalCase(
        eval_id="scenario_stress_test",
        # We use 'conversation' (Static) rather than 'conversation_scenario' (Simulation)
        # because we are providing a fixed reference response for semantic similarity.
        conversation=[scenario_invocation],
        creation_timestamp=0.0
    )
    eval_set.eval_cases.append(scenario_case)
    

    # 6. Run using the official STATIC method
    print("🚀 Starting Advanced Podcast Evaluation Suite...")
    print(f"Mapped {len(eval_set.eval_cases)} cases (Static + Scenarios).")
    
    results = await AgentEvaluator.evaluate_eval_set(
        agent_module="agents.podcast_generator.agent",
        eval_set=eval_set,
        eval_config=EvalConfig(criteria=criteria),
        num_runs=1,
        print_detailed_results=True
    )   
    print("✅ Agent Automated Evaluation Complete.")
    print(f"\nResults: {results}")
    # 7. Manual Rubric Evaluation (Workaround for ADK limitation)
    print("\n📋 Running Custom Rubric Evaluation...")
    
    # Run agent for each test case and capture responses
    eval_results = await run_eval_cases(test_cases_json)
    
    # Evaluate each captured response against its rubrics
    all_metrics_results = []
    for eval_result in eval_results:
        result_data = eval_result["result"]
        raw_rubrics = eval_result["rubric_criteria"]
        
        # Convert raw rubric dict to Rubric objects
        rubrics = [
            Rubric(rubric_id=r_id, rubric_content=RubricContent(text_property=r_text))
            for r_id, r_text in raw_rubrics.items()
        ]
        # Evaluate rubrics manually
        rubric_results = await evaluate_rubrics_manually(
            agent_response=result_data.get("script", ""),
            rubrics=rubrics,
            intermediate_data={
                "context": result_data.get("context", ""),
                "ner_results": result_data.get("ner_results", "")
            }
        )

        #Append Manual Rubric Results to all_metrics_results
        all_metrics_results.append(rubric_results)

        # Evaluate Hallucinations Manually 
        hl_results = await evaluate_hallucinations_direct(
            evaluator=hl_evaluator,
            agent_response=result_data.get("script", ""),
            intermediate_data={
                "context": result_data.get("context", ""),
                "ner_results": result_data.get("ner_results", "")
            }
        )

        #Append Manual Hallucinations Results to all_metrics_results
        all_metrics_results.append(hl_results)

        # Print results for this case
        print(f"\n--- Rubric Results for: {eval_result['input'][:50]}... ---")
        for rubric_id, result in rubric_results.items():
            score = result.get('score', 0)
            status = '✓' if score >= 0.7 else '✗'
            print(f"  {status} {rubric_id}: {score:.2f}")
        # Print results for Hallucinations Case
        print(f"\n--- Hallucinations Results for: {eval_result['input'][:50]}... ---")
        for metric_id, result in hl_results.items():
            score = result.get('score', 0)
            status = '✓' if score >= 0.7 else '✗'
            print(f"  {status} {metric_id}: {score:.2f}")
        
        # Tool Trajectory Evaluation (IN_ORDER match - allows extras in between)
        actual_trajectory = result_data.get("tool_trajectory", [])
        expected_trajectory = eval_result.get("expected_actions", [])
        
        # IN_ORDER: check if expected tools appear in actual in order (allows extras)
        def trajectory_in_order(actual: list, expected: list) -> bool:
            actual_iter = iter(actual)
            return all(tool in actual_iter for tool in expected)
        
        trajectory_score = 1.0 if trajectory_in_order(actual_trajectory, expected_trajectory) else 0.0
        trajectory_status = '✓' if trajectory_score >= 1.0 else '✗'
        print(f"\n--- Tool Trajectory for: {eval_result['input'][:50]}... ---")
        print(f"  Expected: {expected_trajectory}")
        print(f"  Actual:   {actual_trajectory}")
        print(f"  {trajectory_status} tool_trajectory_in_order: {trajectory_score:.2f}")
        
        # Add trajectory to all_metrics_results
        all_metrics_results.append({"tool_trajectory_in_order": {"score": trajectory_score, "reasoning": f"Expected: {expected_trajectory}, Actual: {actual_trajectory}"}})

    # Compute aggregate from all results (list of dicts)
    all_scores = []
    for result_dict in all_metrics_results:
        for metric_id, metric_result in result_dict.items():
            if isinstance(metric_result, dict) and 'score' in metric_result:
                all_scores.append(metric_result['score'] or 0.0)
    avg_score = sum(all_scores) / len(all_scores) if all_scores else 0.0
    print(f"\n📊 Aggregate: {avg_score:.2f} ({'PASS' if avg_score >= 0.7 else 'FAIL'})")
    
    print("\n✅ Agent Manual Evaluation Complete.")
if __name__ == "__main__":
    asyncio.run(run_evaluation())