
import asyncio
import os
import sys
from mcp import StdioServerParameters
from google.adk.tools import McpToolset
from google.adk.tools.tool_context import ToolContext
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Define path to server script
SERVER_SCRIPT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "servers", "tts_server", "server.py")

async def test_mcp_server():
    """Test the TTS MCP Server by calling the synthesize tool via McpToolset."""
    print(f"Starting MCP Server: {SERVER_SCRIPT}")
    
    # 1. Setup Stdio Params (Same as Agent)
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[SERVER_SCRIPT],
        env=os.environ.copy()
    )

    # 2. Init McpToolset
    print("Initializing McpToolset...")
    tts_toolset = McpToolset(
        connection_params=server_params
    )
    
    # 3. Get Tools
    print("Fetching Tools...")
    tools = await tts_toolset.get_tools()
    tool_names = [t.name for t in tools]
    print(f"Available Tools: {tool_names}")
    
    assert "synthesize_podcast_segment" in tool_names, "Tool not found!"
    
    target_tool = next(t for t in tools if t.name == "synthesize_podcast_segment")
    
    # 4. Mock Context/Args
    mock_script = "**ALEX:** Testing the McpToolset integration."
    args = {"script": mock_script}
    
    # Mock ToolContext (McpTool.run_async requires it)
    # We need a proper Session object and other InvocationContext required fields.
    from google.adk.sessions import Session
    from google.adk.agents import BaseAgent
    
    mock_session = Session(
        id="test_session",
        app_name="test_app",
        user_id="test_user",
        state={}
    )
    
    mock_agent = BaseAgent(name="test_agent", description="Mock agent for testing")
    mock_session_service = InMemorySessionService()

    mock_context = ToolContext(
        invocation_context = InvocationContext(
             session=mock_session,
             session_service=mock_session_service,
             invocation_id="test_invocation_001",
             agent=mock_agent
        )
    )

    # 5. Call Tool using ADK Interface
    print(f"Calling tool '{target_tool.name}' with script: {mock_script}")
    
    # McpTool.run_async(args=dict, tool_context=ToolContext)
    result = await target_tool.run_async(args=args, tool_context=mock_context)
    
    # 6. Verify Result
    print(f"Tool Result: {result}")
    
    output_path = None
    try:
        # Handle dict response (standard McpTool) or object with content attr
        content = result.get("content") if isinstance(result, dict) else getattr(result, "content", [])
        
        # Extract text from first content item (dict or object)
        if content:
             first_item = content[0]
             output_path = first_item.get("text") if isinstance(first_item, dict) else getattr(first_item, "text", None)
             
    except (IndexError, AttributeError):
        pass

    if output_path:
        print(f"Returned Path: {output_path}")
        if os.path.exists(output_path):
             print("✅ SHARED FILE EXISTS.")
        else:
             print(f"❌ FILE NOT FOUND: {output_path}")
    else:
        print(f"Unexpected result format: {result}") 

if __name__ == "__main__":
    # We need to install 'google.adk' and 'mcp' in environment
    from google.adk.agents.invocation_context import InvocationContext
    from google.adk.sessions import InMemorySessionService
    
    asyncio.run(test_mcp_server())
