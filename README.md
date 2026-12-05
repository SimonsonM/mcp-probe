# mcp-probe

`mcp-probe` checks the tools exposed by an MCP server. It lists tools and checks their descriptions, parameter schemas, names, annotations, and total list size. It calls tools only in `call` mode.

Requires Python 3.11 or newer. The package uses the official MCP Python SDK 1.x.

## Install

```sh
python -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

For a regular install, use `pip install .`.

## Check a server

```sh
mcp-probe lint -- python server.py
mcp-probe lint --url http://localhost:8765/mcp
mcp-probe lint --env API_KEY=value -- python server.py
```

The command after `--` starts a stdio server. `--url` connects to a streamable HTTP server. `--timeout` sets the per-request limit in seconds; the default is 20. Use `--only name1,name2` or `--skip name1,name2` to narrow the tool list. A stdio server's own log output is hidden; add `--server-log` to see it.

`lint` is the default mode and never calls a tool. It exits with code 0 if there are no errors, 1 if a lint error is found, and 2 if it cannot connect or the command is invalid. `--strict` also counts warnings as failures. Info findings do not affect the exit code.

## Try tool calls

```sh
mcp-probe call --only lookup_user -- python server.py
mcp-probe call --inputs samples.json --url http://localhost:8765/mcp
```

Call mode prints the exact tool names it will call before the first call. It skips tools with no annotations unless `--allow-unannotated` is set. It skips tools marked as destructive or as writes unless `--allow-writes` is set. Review the server and the selected tool names before using those flags. A failed call exits with code 1.

If a call crashes the server, mcp-probe reports that call as an `exception`, starts the stdio server again, and carries on with the next tool, so one bad tool doesn't fail the rest of the run.

The probe builds arguments from each tool's schema. It includes required fields only: `"test"` for strings, the schema minimum or `1` for numbers, `false` for booleans, and empty arrays unless `minItems` needs entries. It uses the first enum value and recurses into required object fields. For tools that need real values, pass a JSON file such as:

```json
{"lookup_user": {"name": "example"}}
```

Each call records its status, time in milliseconds, output size in characters and approximate tokens, `isError`, and the first 200 output characters. Output over `--max-output-tokens` gets a warning; the default is 4000. The token estimate is character count divided by four.

## CI output

Use `--format json` to write a JSON report for CI. The report has `mode`, `tools`, and `summary` fields. Each tool has `name`, `findings`, and `call` fields. A finding has an `id`, `severity`, and one-line `hint`. A call has `status`, `latency_ms`, `output_chars`, `output_tokens`, `isError`, `preview`, and `output_warning`; skipped calls have `status` and `reason`.

```sh
mcp-probe lint --format json --strict -- python server.py > report.json
```

The repository CI runs Ruff and pytest on Python 3.11, 3.12, and 3.13.

## Example: a real server

Linting [Synapse](https://github.com/SimonsonM/synapse), a GraphRAG MCP server:

```text
$ mcp-probe lint -- synapse serve

search_vault
  info: no-annotations — Mark whether this tool reads or writes data.

get_note
  info: no-annotations — Mark whether this tool reads or writes data.

get_neighbors
  info: no-annotations — Mark whether this tool reads or writes data.

find_path
  info: no-annotations — Mark whether this tool reads or writes data.

recent_activity
  info: no-annotations — Mark whether this tool reads or writes data.
  warning: no-required-list — Add a required list, even if it is empty.

cluster_summary
  info: no-annotations — Mark whether this tool reads or writes data.

Summary: 6 tools, 7 findings, 0 failures, ~1301 tool-list tokens
```

Nothing broken, but none of the tools say they're read-only, so `call` mode skips all of them unless you pass `--allow-unannotated`. That's the safe default doing its job.

The test fixture in `tests/fixture_server.py` has deliberately broken tools if you want to see every check fire. Calling it shows the crash handling:

```text
$ mcp-probe call --allow-unannotated --timeout 3 -- python tests/fixture_server.py
...
failing_tool
  call: tool-error; 1 ms; 50 chars; ~12 tokens; isError=true; preview: 'Error executing tool failing_tool: fixture failure'

exception_tool
  call: exception; 354 ms; 17 chars; ~4 tokens; isError=false; preview: 'Connection closed'

destructive_tool
  call: skipped (write or destructive tool)
...
```
