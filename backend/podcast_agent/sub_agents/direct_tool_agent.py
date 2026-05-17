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

logger = logging.getLogger(__name__)

class DirectToolAgent(BaseAgent):
    """
    A high-performance ADK agent that executes a Python tool directly.
    Bypasses LLM reasoning to save latency (~7s) and tokens.
    """
    tool: Callable = Field(exclude=True)

    def __init__(self, name: str, description: str, tool: Callable, **kwargs):
        super().__init__(name=name, description=description, tool=tool, **kwargs)

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        """
        Executes the tool directly and emits standard ADK events for UI feedback.
        """
        logger.info(f"[{self.name}] Starting direct execution...")

        # 1. Signal start
        yield Event(
            invocation_id=ctx.invocation_id,
            author=self.name,
            content=Content(role="agent", parts=[])
        )

        # 2. Prepare context and arguments
        call_id = f"call_{self.name}_{int(time.time())}"
        tool_context = ToolContext(invocation_context=ctx, function_call_id=call_id)
        
        query = ctx.session.state.get("query")
        if not query and ctx.user_content and ctx.user_content.parts:
            query = ctx.user_content.parts[0].text
        script = ctx.session.state.get("script", "")

        # 3. Emit FunctionCall for UI visibility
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

        # 4. Build arguments and execute
        sig = inspect.signature(self.tool)
        kwargs = {"tool_context": tool_context}
        if "query" in sig.parameters: kwargs["query"] = query
        if "script" in sig.parameters: kwargs["script"] = script

        try:
            result = await self.tool(**kwargs)
        except Exception as e:
            logger.exception(f"[{self.name}] Tool execution failed")
            result = {"error": str(e)}
        
        # 5. Emit FunctionResponse
        yield Event(
            invocation_id=ctx.invocation_id,
            author=self.name,
            content=Content(role="user", parts=[
                Part(function_response=FunctionResponse(
                    name=self.name,
                    id=call_id,
                    response=result if isinstance(result, dict) else {"result": str(result)}
                ))
            ])
        )

        # 6. Finalize the turn
        yield Event(
            invocation_id=ctx.invocation_id,
            author=self.name,
            actions=EventActions(end_of_agent=True)
        )

        logger.info(f"[{self.name}] Direct execution complete.")
