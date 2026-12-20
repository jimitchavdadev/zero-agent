# Implementation Plan — `zero-agent`

## Phase 1: Scaffold, Docs & Skills
- [x] Initialize standalone git repo and GitHub remote
- [x] Install project-local skills from `skills.sh`
- [x] Write `README.md`, `PLAN.md`, `STATE.md`, `AGENTS.md`

## Phase 2: 4 Raw Tools & Workspace Guardrails
- [x] Workspace-scoped `read_file`, `edit_file`, `search`, `shell` with strict path containment & output truncation
- [x] Tool registry & JSON schema definitions (`zero_agent/tools/registry.py`)

## Phase 3: Raw HTTP LLM Client, Context Trimming & Loop Detector
- [x] Zero-SDK HTTP client for OpenAI-compatible tool-calling API (`urllib.request`, 429/5xx retry + `Retry-After`)
- [x] Token/char-budget context trimmer preserving system + initial prompt and atomic assistant/tool turn pairs
- [x] Infinite loop detector (identical call hash repeat, A-B oscillation, consecutive tool-error breaker)

## Phase 4: CLI & Real Bug-Fix Verification
- [x] CLI (`zero_agent/cli.py`) with JSONL trajectory logging
- [x] End-to-end bug-fix test over real local HTTP server + unit tests for tools, trimming, and loop guards
