import argparse
import json
import os
import sys
from pathlib import Path

from zero_agent.agent import run_agent
from zero_agent.types import AgentConfig


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Zero-framework coding agent with 4 raw tools")
    parser.add_argument("--workdir", default=".", help="Workspace directory")
    parser.add_argument("--task", required=True, help="Task or bug to solve")
    parser.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"))
    parser.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY", ""))
    parser.add_argument("--model", default=os.environ.get("ZERO_AGENT_MODEL", "gpt-4o-mini"))
    parser.add_argument("--max-turns", type=int, default=20)
    parser.add_argument("--context-chars", type=int, default=24000)
    parser.add_argument("--log-file", default=None, help="Optional JSONL trajectory log path")
    parser.add_argument("--json", action="store_true", help="Print JSON summary")
    args = parser.parse_args(argv)

    cfg = AgentConfig(
        model=args.model,
        base_url=args.base_url,
        api_key=args.api_key,
        max_turns=args.max_turns,
        context_char_budget=args.context_chars,
        log_path=args.log_file,
    )
    summary = run_agent(args.task, Path(args.workdir), cfg)
    if args.json:
        print(
            json.dumps(
                {
                    "status": summary.status,
                    "turns": summary.turns,
                    "tool_calls_total": summary.tool_calls_total,
                    "tool_errors_total": summary.tool_errors_total,
                    "prompt_tokens": summary.prompt_tokens,
                    "completion_tokens": summary.completion_tokens,
                    "stop_reason": summary.stop_reason,
                    "final_answer": summary.final_answer,
                },
                indent=2,
            )
        )
    else:
        print(f"[{summary.status}] turns={summary.turns} calls={summary.tool_calls_total} errors={summary.tool_errors_total}")
        print(summary.final_answer)
    return 0 if summary.status == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
