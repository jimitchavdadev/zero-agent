# System architecture

`zero-agent` runs a synchronous ReAct loop around four workspace-confined tools, a raw HTTP client, a turn-aware context trimmer, and a three-rule loop detector.

## Execution loop and failure handling

```
[system + user task]
        |
        v
trim_messages(messages, char_budget, max_tool_output_chars)
        |
        v
RawOpenAIClient.chat(trimmed, TOOL_SCHEMAS)  <-- retries 429/5xx with Retry-After or exp backoff
        |
        +-- no tool_calls --> return RunSummary(status="completed")
        |
        +-- tool_calls -----> for each call:
                                dispatch_tool(call, workdir)
                                  |-- JSON parse / path escape / ambiguous edit / non-zero exit
                                  |     -> returned as ok=False tool message (never crashes loop)
                                  v
                                append tool message + write JSONL log
                                  v
                                LoopGuard.record_call(name, args_json, ok)
                                  |-- repeat >= 3 OR A-B-A-B-A-B OR errors >= 5
                                  |     -> return RunSummary(status="loop_detected")
                                  v
                                next turn
```

## Code architecture

| File | Responsibility | Key symbols |
|---|---|---|
| `zero_agent/types.py` | Immutable call/result records and run configuration | `ToolCall`, `ToolResult`, `AgentConfig`, `RunSummary` |
| `zero_agent/tools/fs_tools.py` | Workspace path containment, bounded line reader, exact-match editor | `resolve_safe_path`, `read_file`, `edit_file` |
| `zero_agent/tools/search_shell.py` | Regex file search (skipping `.git`, `target`, `.venv`) and bounded shell | `search_workspace`, `run_shell` |
| `zero_agent/tools/registry.py` | OpenAI function schemas and defensive tool dispatch | `TOOL_SCHEMAS`, `dispatch_tool` |
| `zero_agent/llm_client.py` | `urllib.request` client with `429`/`5xx` retry and `HTTPError` cleanup | `RawOpenAIClient`, `LLMClientError` |
| `zero_agent/context.py` | Middle-out tool output truncation and atomic turn-group eviction | `trim_messages`, `truncate_tool_output` |
| `zero_agent/loop_guard.py` | Canonical JSON hashing, oscillation check, error-streak counter | `LoopGuard` |
| `zero_agent/agent.py` | Main turn loop, token accumulation, JSONL trace writer | `run_agent`, `SYSTEM_PROMPT` |
| `zero_agent/cli.py` | CLI parser and status/JSON formatter | `main` |

## Context trimming invariants

Naively slicing old messages by index breaks OpenAI chat API invariants if an `assistant` message with `tool_calls` is dropped while its trailing `tool` response remains, or vice versa. `zero_agent/context.py` prevents orphaned tool messages in three steps:

1. Truncates individual `tool` message bodies exceeding `max_tool_output_chars` (default `6,000`) by keeping head and tail halves and inserting a omitted-character marker.
2. Pins index `0` (`system`) and index `1` (the initial `user` task) so the goal never scrolls out of context.
3. Groups messages from index `2` onward into atomic `(assistant + tool...)` turn units via `_group_turns` and pops the oldest complete group until the total character length fits `context_char_budget`.

## Loop detection rules

`LoopGuard` inspects every executed tool call against three conditions:

- **Identical repeats**: normalizes JSON keys via `json.dumps(parsed, sort_keys=True, separators=(",", ":"))`, hashes `tool_name:canonical_json` with SHA-256, and aborts when the same signature occurs `max_identical_calls` times (default `3`).
- **Oscillation**: stores the last 12 signatures and aborts when the trailing 6 calls form an alternating `A -> B -> A -> B -> A -> B` cycle.
- **Consecutive failures**: resets on any `ok=True` tool result and aborts after `max_consecutive_errors` failures in a row (default `5`).

## Design choices and known limits

- **Character budget instead of model-specific BPE counting**: Avoiding `tiktoken` keeps runtime dependencies at zero at the cost of approximate token sizing (`~4` chars/token).
- **Host subprocess execution**: `shell` executes commands directly inside `--workdir` via `subprocess.run(shell=True)` with timeout enforcement rather than isolating syscalls; pair `zero-agent` with `agent-sandbox` when running untrusted repositories.
- **Exact-string replacement in `edit_file`**: Rejecting targets that match zero or multiple locations prevents silent mis-edits, though models must include enough surrounding lines to disambiguate repeated blocks.
