import json
import time
from pathlib import Path
from typing import Any

from zero_agent.context import trim_messages
from zero_agent.llm_client import LLMClientError, RawOpenAIClient
from zero_agent.loop_guard import LoopGuard
from zero_agent.tools.registry import TOOL_SCHEMAS, dispatch_tool
from zero_agent.types import AgentConfig, RunSummary, ToolCall

SYSTEM_PROMPT = (
    "You are a focused software engineering agent inside a workspace. "
    "You have 4 tools: read_file, edit_file, search, shell. "
    "Always inspect code and run tests via shell before claiming a fix works. "
    "When finished, summarize what changed and the exact verification result."
)


def _append_jsonl(log_path: str | None, record: dict[str, Any]) -> None:
    if not log_path:
        return
    p = Path(log_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def run_agent(
    task: str,
    workdir: Path,
    cfg: AgentConfig,
    client: RawOpenAIClient | None = None,
) -> RunSummary:
    llm = client or RawOpenAIClient(
        base_url=cfg.base_url,
        api_key=cfg.api_key,
        model=cfg.model,
        temperature=cfg.temperature,
    )
    guard = LoopGuard(
        max_identical_calls=cfg.max_identical_calls,
        max_consecutive_errors=cfg.max_consecutive_errors,
    )
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task},
    ]

    trace: list[dict[str, Any]] = []
    prompt_tokens = 0
    completion_tokens = 0
    tool_calls_total = 0
    tool_errors_total = 0

    for turn in range(1, cfg.max_turns + 1):
        trimmed, dropped = trim_messages(
            messages, cfg.context_char_budget, cfg.max_tool_output_chars
        )
        t0 = time.monotonic()
        try:
            resp = llm.chat(trimmed, TOOL_SCHEMAS)
        except LLMClientError as exc:
            return RunSummary(
                status="llm_error",
                final_answer=str(exc),
                turns=turn - 1,
                tool_calls_total=tool_calls_total,
                tool_errors_total=tool_errors_total,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                stop_reason=str(exc),
                trace=trace,
            )

        llm_ms = (time.monotonic() - t0) * 1000.0
        usage = resp.get("usage") or {}
        prompt_tokens += int(usage.get("prompt_tokens", 0))
        completion_tokens += int(usage.get("completion_tokens", 0))

        choice = (resp.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        raw_tcs = msg.get("tool_calls") or []
        content = msg.get("content") or ""

        assistant_record: dict[str, Any] = {"role": "assistant", "content": content}
        if raw_tcs:
            assistant_record["tool_calls"] = raw_tcs
        messages.append(assistant_record)

        if not raw_tcs:
            step = {"turn": turn, "event": "final", "llm_ms": round(llm_ms, 2), "trimmed_groups": dropped}
            trace.append(step)
            _append_jsonl(cfg.log_path, step)
            return RunSummary(
                status="completed",
                final_answer=content,
                turns=turn,
                tool_calls_total=tool_calls_total,
                tool_errors_total=tool_errors_total,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                stop_reason="stop",
                trace=trace,
            )

        for tc in raw_tcs:
            fn = tc.get("function") or {}
            call = ToolCall(
                id=str(tc.get("id") or f"call_{turn}_{tool_calls_total}"),
                name=str(fn.get("name") or ""),
                arguments_json=str(fn.get("arguments") or "{}"),
            )
            res = dispatch_tool(call, workdir, shell_timeout_sec=cfg.shell_timeout_sec)
            tool_calls_total += 1
            if not res.ok:
                tool_errors_total += 1

            messages.append({"role": "tool", "tool_call_id": call.id, "content": res.output})
            step = {
                "turn": turn,
                "event": "tool",
                "tool": call.name,
                "ok": res.ok,
                "duration_ms": round(res.duration_ms, 2),
                "trimmed_groups": dropped,
            }
            trace.append(step)
            _append_jsonl(cfg.log_path, step)

            loop_reason = guard.record_call(call.name, call.arguments_json, res.ok)
            if loop_reason:
                return RunSummary(
                    status="loop_detected",
                    final_answer=f"Aborted due to loop guard: {loop_reason}",
                    turns=turn,
                    tool_calls_total=tool_calls_total,
                    tool_errors_total=tool_errors_total,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    stop_reason=loop_reason,
                    trace=trace,
                )

    return RunSummary(
        status="max_turns",
        final_answer=f"Stopped after reaching max_turns={cfg.max_turns}",
        turns=cfg.max_turns,
        tool_calls_total=tool_calls_total,
        tool_errors_total=tool_errors_total,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        stop_reason="max_turns",
        trace=trace,
    )
