# AGENTS.md — `zero-agent`

## Resume Protocol
When opening this repository in a new session:
1. Read `STATE.md` and `PLAN.md` immediately to resume from the exact checkpoint.
2. Check `git status` and `git branch -a`.

## Rules
- **Zero Frameworks / Zero SDKs**: Strictly Python stdlib only for runtime (`urllib`, `json`, `subprocess`, `pathlib`, `re`). Do not add `langchain`, `openai`, `anthropic`, `litellm`, or any agent framework.
- **Branching**: Never commit directly to `main`. Implement phases on a feature branch, test, then merge into `main`.
- **Self-Contained Isolation**: Keep everything strictly inside this directory.
- **Size Cap**: Keep total directory size strictly under **1 GB** (`du -sh .`).

## Installed Local Skills (`.agents/skills/`)
- `python-testing-patterns`
- `agent-architecture`
- `parse-dont-validate`
- `e2e-testing-patterns`
- `technical-writing`
