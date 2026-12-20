# Project State — `zero-agent`

- **Status**: Phases 1–4 Complete, verified with `unittest` (8/8 passed), and merged to `main`
- **Active Branch**: `main` (merged from `feat/implementation-phases`)
- **Last Verified Command**: `python3 -m unittest discover -s tests -v` -> `Ran 8 tests in 2.478s — OK`
- **Folder Size Cap**: < 1 GB (currently `996K`)

## Where We Left Off
Pure Python stdlib coding agent (`read_file`, `edit_file`, `search`, `shell`, raw `urllib.request` OpenAI client, context trimmer, loop guard, JSONL trace logger) is complete and verified.

## Resume Checklist & Next Ideas
1. Run `python3 -m unittest discover -s tests -v` to verify all 8 tests pass.
2. Run against a real local model (e.g. Ollama) or OpenAI endpoint:
   `python3 -m zero_agent.cli --base-url http://127.0.0.1:11434/v1 --model qwen2.5-coder:7b --workdir /path/to/repo --task "..."`
3. Next ideas: add SSE streaming token output and optional pre-edit git diff preview.
