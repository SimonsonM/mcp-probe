import json


def summarize(report, strict=False):
    findings = [item for tool in report["tools"] for item in tool["findings"]]
    failed = sum(item["severity"] == "error" or (strict and item["severity"] == "warning") for item in findings)
    failed += sum(tool["call"] is not None and tool["call"]["status"] not in ("ok", "skipped") for tool in report["tools"])
    report["summary"] = {
        "tools": report["summary"]["tools"],
        "findings": len(findings),
        "failed": failed,
        "tool_list_tokens": report["summary"]["tool_list_tokens"],
    }
    return 1 if failed else 0


def render(report, fmt="text"):
    if fmt == "json":
        return json.dumps(report, indent=2)
    lines = []
    if report["mode"] == "call":
        names = [tool["name"] for tool in report["tools"] if tool["call"] and tool["call"]["status"] != "skipped"]
        lines.append("Will call: " + (", ".join(names) if names else "none"))
    for tool in report["tools"]:
        lines.append("\n" + ("Server as a whole" if tool["name"] == "__all__" else tool["name"]))
        for issue in tool["findings"]:
            lines.append(f"  {issue['severity']}: {issue['id']} — {issue['hint']}")
        if tool["call"]:
            call = tool["call"]
            line = f"  call: {call['status']}"
            if call.get("reason"):
                line += f" ({call['reason']})"
            else:
                line += f"; {call['latency_ms']} ms; {call['output_chars']} chars; ~{call['output_tokens']} tokens; isError={str(call['isError']).lower()}"
                if call["preview"]:
                    line += f"; preview: {call['preview']!r}"
                if call["output_warning"]:
                    line += "; output exceeds limit"
            lines.append(line)
        elif not tool["findings"]:
            lines.append("  no findings")
    summary = report["summary"]
    lines.append(f"\nSummary: {summary['tools']} tools, {summary['findings']} findings, {summary['failed']} failures, ~{summary['tool_list_tokens']} tool-list tokens")
    return "\n".join(lines)
