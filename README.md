# zero-agent

`zero-agent` is a minimal coding agent built in Python 3 using only the standard library (`urllib.request`, `json`, `subprocess`, `pathlib`, `re`). It connects directly to any OpenAI-compatible `/v1/chat/completions` endpoint and gives the model four raw tools: `read_file`, `edit_file`, `search`, and `shell`.

Read [ARCHITECTURE.md](ARCHITECTURE.md) for the agent control loop, context trimming rules, loop detection logic, and error boundary design.

## Purpose and scope

Agent frameworks wrap tool schemas, HTTP transport, message compaction, and retry logic in deep abstractions that make failures hard to trace. `zero-agent` keeps the entire runtime transparent in roughly 750 lines of Python so every JSON payload, tool error, trimmed turn, and retry backoff is directly inspectable.

It targets single-workspace bug-fixing and code-editing tasks over OpenAI-compatible servers (hosted APIs or local Ollama/vLLM servers). It omits multi-agent orchestration, vector memory stores, and third-party SDK dependencies.

## Quickstart

Requirements: Python 3.12+ (tested on Python 3.14.10). No `pip install` step is needed.

```bash
python3 -m unittest discover -s tests -v
python3 -m zero_agent.cli --workdir /path/to/repo --base-url http://127.0.0.1:11434/v1 --model qwen2.5-coder:7b --task "Fix failing tests in calc.py" --log-file runs/trace.jsonl
```

## CLI reference

| Flag | Default | Description |
|---|---|---|
| `--workdir` | `.` | Workspace root; file tools reject paths escaping this directory |
| `--task` | required | User instruction passed to the model |
| `--base-url` | `$OPENAI_BASE_URL` or `https://api.openai.com/v1` | Base URL for `/chat/completions` |
| `--api-key` | `$OPENAI_API_KEY` or `""` | Bearer token sent in `Authorization` header |
| `--model` | `$ZERO_AGENT_MODEL` or `gpt-4o-mini` | Model identifier sent in request payload |
| `--max-turns` | `20` | Maximum LLM round-trips before stopping with `max_turns` |
| `--context-chars` | `24000` | Character budget enforced by `trim_messages` before each request |
| `--log-file` | none | Optional JSONL file recording turn events and tool durations |
| `--json` | off | Print final `RunSummary` as JSON to stdout |

## Verification

Run all unit, loop-guard, HTTP bug-fix, and CLI subprocess tests:

```bash
python3 -m unittest discover -s tests -v
```

All 9 tests pass in `3.1 s`, covering workspace escape rejection, exact/ambiguous/create edits, regex search and shell timeouts, malformed tool-argument recovery, atomic turn-pair context trimming, repeat/oscillation/consecutive-error loop aborts, `429` retry recovery, and end-to-end fixing of an off-by-one bug over HTTP.
