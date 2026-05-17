import logging
import time
import inspect
from typing import AsyncGenerator, Callable
from pydantic import Field
from google.adk.agents import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.tools.tool_context import ToolContext
from google.genai.types import Content, Part, FunctionResponse, FunctionCall

# --- Added for Google Trace / ADK Web Trace Tab ---
from opentelemetry import trace


tracer = trace.get_tracer(__name__)
print("Tracer: ", tracer)
logger = logging.getLogger(__name__)

class DirectToolAgent(BaseAgent):
    tool: Callable = Field(exclude=True)

    def __init__(self, name: str, description: str, tool: Callable, **kwargs):
        super().__init__(name=name, description=description, tool=tool, **kwargs)

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        # 1. Start an OpenTelemetry span. This removes the "0us" latency issue.
        # Everything inside this 'with' block will be timed and visible in the waterfall.
        with tracer.start_as_current_span(f"Agent:{self.name}") as agent_span:
            agent_span.set_attribute("agent.name", self.name)
            
            logger.info(f"[{self.name}] Starting direct execution...")

            # 2. Signal start for UI
            yield Event(
                invocation_id=ctx.invocation_id,
                author=self.name,
                content=Content(role="agent", parts=[])
            )

            call_id = f"call_{self.name}_{int(time.time())}"
            tool_context = ToolContext(invocation_context=ctx, function_call_id=call_id)
            
            query = ctx.session.state.get("query")
            if not query and ctx.user_content and ctx.user_content.parts:
                query = ctx.user_content.parts[0].text
            
            # 3. Emit FunctionCall for UI "Trajectory" visibility
            yield Event(
                invocation_id=ctx.invocation_id,
                author=self.name,
                content=Content(role="agent", parts=[
                    Part(function_call=FunctionCall(
                        name=self.name,
                        args={"query": query} if query else {},
                        id=call_id
                    ))
                ])
            )

            # 4. Build arguments and execute inside a nested Tool span
            sig = inspect.signature(self.tool)
            kwargs = {"tool_context": tool_context}
            if "query" in sig.parameters: kwargs["query"] = query
            if "script" in sig.parameters: kwargs["script"] = ctx.session.state.get("script", "")

            try:
                # Nested span for the specific tool call
                with tracer.start_as_current_span(f"Tool:{self.name}") as tool_span:
                    result = await self.tool(**kwargs)
                    tool_span.set_attribute("tool.output_len", len(str(result)))
            except Exception as e:
                logger.exception(f"[{self.name}] Tool execution failed")
                result = {"error": str(e)}
                agent_span.record_exception(e)
            
            # 5. Finalize with state_delta for Session Traceability
            # This ensures the 'State' tab shows what data was generated.
            result_payload = result if isinstance(result, dict) else {"result": str(result)}
            
            yield Event(
                invocation_id=ctx.invocation_id,
                author=self.name,
                content=Content(role="agent", parts=[
                    Part(function_response=FunctionResponse(
                        name=self.name,
                        id=call_id,
                        response=result_payload
                    ))
                ]),
                actions=EventActions(
                    end_of_agent=True,
                    state_delta={f"{self.name}_output": result_payload}
                )
            )

        logger.info(f"[{self.name}] Direct execution complete.")