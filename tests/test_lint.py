from mcp.types import Tool, ToolAnnotations

from mcp_probe.lint import lint_tools


def tool(name, description, schema, annotations=None):
    return Tool(name=name, description=description, inputSchema=schema, annotations=annotations)


def test_every_lint_check():
    good = tool("good_tool", "Return a short reply for a safe tool call.", {"type": "object", "properties": {}, "required": []}, ToolAnnotations(readOnlyHint=True))
    bad = tool("BadName", "", {"type": "object", "properties": {
        "plain": {}, "nested": {"type": "object", "properties": {}},
    }, "required": ["missing"]})
    short = tool("short", "Short", {"type": "object", "properties": {"x": {"type": "string", "description": "A value."}}})
    long = tool("long", "x" * 1501, {"type": "object", "properties": {}})
    duplicate = tool("short", "A clear description for this duplicate.", {"type": "object", "properties": {}})
    issues, _ = lint_tools([good, bad, short, long, duplicate])
    assert issues["good_tool"] == []
    ids = {item["id"] for findings in issues.values() for item in findings}
    assert ids >= {
        "missing-description", "short-description", "long-description", "missing-param-description",
        "missing-param-type", "untyped-object", "no-required-list", "required-param-not-in-properties",
        "duplicate-tool-name", "name-style", "no-annotations",
    }


def test_tool_list_size():
    huge = tool("huge", "x" * 33000, {"type": "object", "properties": {}})
    issues, size = lint_tools([huge])
    assert size > 8000
    assert issues["__all__"][0]["id"] == "tool-list-size"


def test_optional_params_with_defaults_need_no_required_list():
    tool = Tool(
        name="recent", description="List recently changed notes in the vault.",
        annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False),
        inputSchema={"type": "object", "properties": {
            "days": {"type": "integer", "default": 7, "description": "Days back."}}},
    )
    issues, _ = lint_tools([tool])
    assert not any(i["id"] == "no-required-list" for i in issues.get("recent", []))
