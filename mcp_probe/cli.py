import argparse
import asyncio
import contextlib
import json
import sys
from pathlib import Path

from .caller import call_tools, skip_reason
from .connect import connect
from .lint import lint_tools
from .report import render, summarize


def parser():
    p = argparse.ArgumentParser(prog="mcp-probe", description="Check MCP tools and their schemas.")
    p.add_argument("mode", nargs="?", choices=("lint", "call"), default="lint")
    p.add_argument("--url", help="Streamable HTTP server URL.")
    p.add_argument("--timeout", type=float, default=20, help="Seconds allowed per request. Default: 20.")
    p.add_argument("--env", action="append", default=[], metavar="KEY=VALUE", help="Set a variable for the stdio server. Repeat as needed.")
    p.add_argument("--only", help="Comma-separated tool names to include.")
    p.add_argument("--skip", help="Comma-separated tool names to exclude.")
    p.add_argument("--allow-writes", action="store_true", help="Call tools marked as writes or destructive.")
    p.add_argument("--allow-unannotated", action="store_true", help="Call tools with no annotations.")
    p.add_argument("--inputs", help="JSON file with arguments keyed by tool name.")
    p.add_argument("--max-output-tokens", type=int, default=4000, help="Warn above this output size. Default: 4000.")
    p.add_argument("--format", choices=("text", "json"), default="text")
    p.add_argument("--strict", action="store_true", help="Count warnings as failures.")
    p.add_argument("--server-log", action="store_true", help="Show the stdio server's own stderr output.")
    return p


async def run(args):
    command = args.server
    if bool(command) == bool(args.url):
        raise ValueError("Give either --url or a server command after --.")
    if args.timeout <= 0 or args.max_output_tokens < 0:
        raise ValueError("Timeout must be positive and output limit cannot be negative.")
    if args.env and args.url:
        raise ValueError("--env works only with a stdio server.")
    env = {}
    for entry in args.env:
        if "=" not in entry or not entry.split("=", 1)[0]:
            raise ValueError("Use KEY=VALUE for --env.")
        key, value = entry.split("=", 1)
        env[key] = value
    inputs = {}
    if args.inputs:
        inputs = json.loads(Path(args.inputs).read_text(encoding="utf-8"))
        if not isinstance(inputs, dict) or any(not isinstance(value, dict) for value in inputs.values()):
            raise ValueError("Inputs must be an object of tool names mapped to argument objects.")
    async with connect(command or None, args.url, env, args.timeout, args.server_log) as session:
        tools = []
        cursor = None
        while True:
            page = await asyncio.wait_for(session.list_tools(cursor=cursor), args.timeout)
            tools.extend(page.tools)
            cursor = page.nextCursor
            if not cursor:
                break
        only = set(args.only.split(",")) if args.only else None
        skip = set(args.skip.split(",")) if args.skip else set()
        tools = [tool for tool in tools if (only is None or tool.name in only) and tool.name not in skip]
        issues, size = lint_tools(tools)
        calls = {}
        if args.mode == "call":
            selected = []
            for tool in tools:
                reason = skip_reason(tool, args.allow_writes, args.allow_unannotated)
                if reason:
                    calls[tool.name] = {"status": "skipped", "reason": reason}
                else:
                    selected.append(tool)
            print(
                "Will call: " + (", ".join(tool.name for tool in selected) if selected else "none"),
                file=sys.stdout if args.format == "text" else sys.stderr,
                flush=True,
            )
            async with contextlib.AsyncExitStack() as stack:

                async def reconnect():
                    if not command:
                        return session  # HTTP servers keep running; reuse the session
                    fresh = await stack.enter_async_context(
                        connect(command, None, env, args.timeout, args.server_log))
                    return fresh

                calls.update(await call_tools(
                    session, selected, args.timeout, inputs, args.max_output_tokens, reconnect))
    report = {"mode": args.mode, "tools": [
        {"name": name, "findings": findings, "call": calls.get(name)} for name, findings in issues.items()
    ], "summary": {"tools": len(tools), "tool_list_tokens": size}}
    code = summarize(report, args.strict)
    return report, code


def main(argv=None):
    try:
        argv = list(sys.argv[1:] if argv is None else argv)
        command = []
        if "--" in argv:
            index = argv.index("--")
            command = argv[index + 1:]
            argv = argv[:index]
        args = parser().parse_args(argv)
        args.server = command
        report, code = asyncio.run(run(args))
        output = render(report, args.format)
        if args.mode == "call" and args.format == "text":
            output = output.split("\n", 1)[1] if "\n" in output else ""
        print(output)
        return code
    except Exception as exc:  # noqa: BLE001
        print(f"Could not run probe: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
