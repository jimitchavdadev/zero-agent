# Implementation Plan — `zero-agent`

## Phase 1: Scaffold, Docs & Skills
- [x] Initialize standalone git repo and GitHub remote
- [x] Install project-local skills from `skills.sh`
- [x] Write `README.md`, `PLAN.md`, `STATE.md`, `AGENTS.md`

## Phase 2: 4 Raw Tools & Workspace Guardrails
- [ ] Workspace-scoped `read_file`, `edit_file`, `search`, `shell` with strict path containment & output truncation
- [ ] Tool registry & JSON schema definitions

## Phase 3: Raw HTTP LLM Client, Context Trimming & Loop Detector
- [ ] Zero-SDK HTTP client for OpenAI-compatible tool-calling API (with retry/backoff on 429/5xx)
- [ ] Token-budget context trimmer (pinned system + initial prompt, middle-turn pruning, tool output compaction)
- [ ] Infinite loop detector (repeat call hash, oscillation pattern, consecutive tool-error breaker)

## Phase 4: CLI & Real Bug-Fix Verification
- [ ] Interactive/headless CLI with JSONL trajectory logging
- [ ] Real bug-fix regression suite (run agent end-to-end against real buggy Python/C repos in isolated temp dirs and verify tests pass)
