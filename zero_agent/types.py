from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments_json: str


@dataclass(frozen=True)
class ToolResult:
    tool_call_id: str
    name: str
    ok: bool
    output: str
    duration_ms: float


@dataclass
class AgentConfig:
    model: str = "gpt-4o-mini"
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    max_turns: int = 20
    context_char_budget: int = 24_000
    max_tool_output_chars: int = 6_000
    max_identical_calls: int = 3
    max_consecutive_errors: int = 5
    shell_timeout_sec: int = 15
    temperature: float = 0.0
    log_path: str | None = None


@dataclass
class RunSummary:
    status: str  # "completed" | "loop_detected" | "max_turns" | "llm_error"
    final_answer: str
    turns: int
    tool_calls_total: int
    tool_errors_total: int
    prompt_tokens: int
    completion_tokens: int
    stop_reason: str
    trace: list[dict[str, Any]] = field(default_factory=list)
