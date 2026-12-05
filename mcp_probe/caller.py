import asyncio
import time

from .samples import sample


def skip_reason(tool, allow_writes=False, allow_unannotated=False):
    annotations = tool.annotations
    if annotations is None:
        return None if allow_unannotated else "no annotations"
    if not allow_writes and (annotations.destructiveHint is True or annotations.readOnlyHint is False):
        return "write or destructive tool"
    return None


async def call_tools(session, tools, timeout, inputs, max_output_tokens, reconnect=None):
    """Call each tool once. If a call kills the connection (the server crashed or
    exited), reconnect before the next tool so one bad tool doesn't fail the rest."""
    results = {}
    for tool in tools:
        if session is None:
            results[tool.name] = {"status": "skipped", "reason": "server connection lost"}
            continue
        started = time.perf_counter()
        try:
            result = await asyncio.wait_for(
                session.call_tool(tool.name, inputs.get(tool.name, sample(tool.inputSchema))), timeout
            )
            output = "\n".join(str(item.text) if hasattr(item, "text") else str(item) for item in result.content)
            status = "tool-error" if result.isError else "ok"
            is_error = bool(result.isError)
        except TimeoutError:
            output, status, is_error = "", "timeout", False
        except Exception as exc:  # noqa: BLE001
            output, status, is_error = str(exc) or type(exc).__name__, "exception", False
            if reconnect is not None:
                try:
                    session = await reconnect()
                except Exception:  # noqa: BLE001
                    session = None
        chars = len(output)
        results[tool.name] = {
            "status": status,
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "output_chars": chars,
            "output_tokens": chars // 4,
            "isError": is_error,
            "preview": output[:200],
            "output_warning": chars // 4 > max_output_tokens,
        }
    return results
