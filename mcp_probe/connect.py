import os
import sys
from contextlib import asynccontextmanager

from anyio import BrokenResourceError
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client


@asynccontextmanager
async def connect(command=None, url=None, env=None, timeout=20, server_log=False):
    if command:
        settings = StdioServerParameters(
            command=command[0], args=command[1:], env={**os.environ, **(env or {})}
        )
        try:
            # Server stderr is noise in a report unless asked for.
            errlog = sys.stderr if server_log else open(os.devnull, "w")  # noqa: ASYNC230, SIM115 (devnull, instant)
            try:
                async with stdio_client(settings, errlog=errlog) as streams, ClientSession(*streams) as session:
                    await session.initialize()
                    yield session
            finally:
                if errlog is not sys.stderr:
                    errlog.close()
        except* BrokenResourceError:
            pass
    else:
        async with streamablehttp_client(url, timeout=timeout) as (read, write, _), ClientSession(read, write) as session:
            await session.initialize()
            yield session
