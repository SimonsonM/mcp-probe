import os
import time

from mcp.server.fastmcp import FastMCP
from mcp.types import Tool, ToolAnnotations

server = FastMCP("probe fixture")


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def good_tool() -> str:
    """Return a short reply for a safe tool call."""
    return "ready"


@server.tool(description="Bad")
def badly_described_tool(value: str) -> str:
    return value


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def slow_tool() -> str:
    """Wait long enough to test a call timeout."""
    time.sleep(1)
    return "late"


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def failing_tool() -> str:
    """Raise an error to test tool error reporting."""
    raise ValueError("fixture failure")


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
def exception_tool() -> str:
    """Close the server to test connection failures."""
    os._exit(1)


@server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
def destructive_tool() -> str:
    """Stand in for a tool that changes stored data."""
    return "changed"


@server._mcp_server.list_tools()
async def list_fixture_tools():
    tools = await server.list_tools()
    tools.extend([
        Tool(name="BadName", description="", inputSchema={"type": "object", "properties": {
            "plain": {}, "nested": {"type": "object", "properties": {}},
        }, "required": ["missing"]}),
        Tool(name="duplicate", description="A duplicate tool for schema checks.", inputSchema={"type": "object", "properties": {}}),
        Tool(name="duplicate", description="A duplicate tool for schema checks.", inputSchema={"type": "object", "properties": {}}),
        Tool(name="large_tool", description="x" * 33000, inputSchema={"type": "object", "properties": {
            "value": {"type": "string", "description": "A sample value."},
        }}),
    ])
    return tools


if __name__ == "__main__":
    server.run()
