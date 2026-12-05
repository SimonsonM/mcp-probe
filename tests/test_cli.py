import json
import subprocess
import sys
from pathlib import Path

import pytest

from mcp_probe.caller import call_tools, skip_reason
from mcp_probe.connect import connect

FIXTURE = Path(__file__).with_name("fixture_server.py")
COMMAND = [sys.executable, str(FIXTURE)]


def probe(*args):
    return subprocess.run([sys.executable, "-m", "mcp_probe.cli", *args, "--", *COMMAND], check=False, capture_output=True, text=True, timeout=15)


def test_exit_codes_and_json_shape():
    result = probe("lint", "--format", "json")
    assert result.returncode == 1
    report = json.loads(result.stdout)
    assert set(report) == {"mode", "tools", "summary"}
    assert set(report["tools"][0]) == {"name", "findings", "call"}
    assert set(report["summary"]) == {"tools", "findings", "failed", "tool_list_tokens"}
    findings = {tool["name"]: {item["id"] for item in tool["findings"]} for tool in report["tools"]}
    assert not findings["good_tool"]
    assert {"missing-description", "missing-param-description", "missing-param-type", "untyped-object", "required-param-not-in-properties", "name-style", "no-annotations"} <= findings["BadName"]
    assert "duplicate-tool-name" in findings["duplicate"]
    assert {"long-description", "no-required-list"} <= findings["large_tool"]
    assert "tool-list-size" in findings["__all__"]
    assert probe("lint", "--only", "good_tool").returncode == 0
    assert probe("lint", "--only", "badly_described_tool").returncode == 0
    assert probe("lint", "--strict", "--only", "badly_described_tool").returncode == 1
    assert subprocess.run([sys.executable, "-m", "mcp_probe.cli", "lint"], check=False, capture_output=True).returncode == 2


def test_call_safety_and_flags():
    default = json.loads(probe("call", "--format", "json", "--only", "good_tool,badly_described_tool,destructive_tool").stdout)
    calls = {tool["name"]: tool["call"] for tool in default["tools"]}
    assert calls["good_tool"]["status"] == "ok"
    assert calls["badly_described_tool"]["status"] == "skipped"
    assert calls["destructive_tool"]["status"] == "skipped"
    allowed = json.loads(probe("call", "--format", "json", "--allow-writes", "--allow-unannotated", "--only", "badly_described_tool,destructive_tool").stdout)
    assert all(tool["call"]["status"] == "ok" for tool in allowed["tools"])


@pytest.mark.asyncio
async def test_timeout_tool_error_and_exception_over_stdio():
    async with connect(COMMAND) as session:
        tools = {tool.name: tool for tool in (await session.list_tools()).tools}
        assert skip_reason(tools["destructive_tool"]) == "write or destructive tool"
        results = await call_tools(session, [tools["slow_tool"], tools["failing_tool"]], 0.05, {}, 4000)
        assert results["slow_tool"]["status"] == "timeout"
        assert results["failing_tool"]["status"] == "tool-error"
        assert results["failing_tool"]["isError"] is True
    async with connect(COMMAND) as session:
        tools = {tool.name: tool for tool in (await session.list_tools()).tools}
        results = await call_tools(session, [tools["exception_tool"]], 2, {}, 4000)
        assert results["exception_tool"]["status"] == "exception"


def test_crashing_tool_does_not_fail_the_rest():
    # exception_tool kills the server; destructive_tool is listed after it.
    out = probe("call", "--allow-writes", "--only", "exception_tool,destructive_tool", "--format", "json")
    calls = {t["name"]: t["call"] for t in json.loads(out.stdout)["tools"]}
    assert calls["exception_tool"]["status"] == "exception"
    assert calls["destructive_tool"]["status"] == "ok"
