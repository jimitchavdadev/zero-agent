# zero-agent

A coding agent built with **zero frameworks and zero wrapper SDKs** — pure **Python 3.14 standard library** (`urllib.request`, `json`, `subprocess`, `pathlib`, `re`).

## Why Pure Python Stdlib?
- Zero LangChain, zero LlamaIndex, zero OpenAI/Anthropic SDKs: every HTTP payload, tool schema, SSE/JSON parser, retry, and loop guard is 100% transparent and inspectable.
- Near-zero disk footprint (< 1 MB), well under the 1 GB folder cap.
- Runs out-of-the-box on Python 3.14 with zero `pip install` requirements.

## Architecture
- **4 Raw Tools**:
  1. `read_file(path, start_line?, end_line?)` — bounded file reader with line numbers
  2. `edit_file(path, target, replacement)` — exact-match single/safe surgical replacement (or create new file when `target == ""` on non-existent file)
  3. `search(pattern, path?)` — regex/ripgrep-style workspace search with result & byte caps
  4. `shell(command, timeout_sec?)` — subprocess execution inside workspace root with output & timeout caps
- **Reliability & Agent Loop Controls**:
  - **Context Trimming**: Preserves system prompt + initial user task, summarizes/truncates oversized tool outputs, and prunes oldest middle turns under a configurable token/char budget.
  - **Tool Failure Handling**: Converts malformed JSON args, missing files, ambiguous edit targets, non-zero shell exit codes, and timeouts into structured error observations so the model can recover instead of crashing.
  - **Infinite Loop Detection**: Tracks canonical `(tool_name, args_hash)` signatures + alternating A-B-A-B oscillation detection + repeated error streak limits + max turn ceiling.
  - **Model Transport**: Raw HTTP client supporting OpenAI-compatible (`/v1/chat/completions`, including local Ollama/vLLM/LM Studio) + deterministic local mock/scripted provider mode for offline CI tests.

## Quickstart
```bash
python3 -m unittest discover -s tests -v
python3 -m zero_agent.cli --workdir /path/to/repo --task "Fix failing unit test in math_utils.py"
```

## Git Workflow
- Never commit directly to `main`.
- Implement phases on a feature branch, verify tests on real bugs, then merge into `main`.
