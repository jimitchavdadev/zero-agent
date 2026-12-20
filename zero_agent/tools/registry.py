import json
import time
from pathlib import Path
from typing import Any

from zero_agent.tools.fs_tools import edit_file, read_file
from zero_agent.tools.search_shell import run_shell, search_workspace
from zero_agent.types import ToolCall, ToolResult

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a workspace file with line numbers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "start_line": {"type": "integer", "default": 1},
                    "end_line": {"type": "integer"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace exact target text in a file, or create a new file when target is empty.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "target": {"type": "string"},
                    "replacement": {"type": "string"},
                    "replace_all": {"type": "boolean", "default": False},
                },
                "required": ["path", "target", "replacement"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search",
            "description": "Search workspace files with a regex pattern.",
            "parameters": {
                "type": "object",
                "properties": {
                    "pattern": {"type": "string"},
                    "path": {"type": "string", "default": "."},
                },
                "required": ["pattern"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "shell",
            "description": "Run a shell command inside the workspace root.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string"},
                    "timeout_sec": {"type": "integer", "default": 15},
                },
                "required": ["command"],
            },
        },
    },
]


def dispatch_tool(call: ToolCall, workdir: Path, shell_timeout_sec: int = 15) -> ToolResult:
    t0 = time.monotonic()
    try:
        args = json.loads(call.arguments_json or "{}")
        if not isinstance(args, dict):
            raise ValueError("tool arguments must be a JSON object")
    except (json.JSONDecodeError, ValueError) as exc:
        return ToolResult(
            tool_call_id=call.id,
            name=call.name,
            ok=False,
            output=f"Tool argument error for '{call.name}': {exc}",
            duration_ms=(time.monotonic() - t0) * 1000.0,
        )

    try:
        if call.name == "read_file":
            ok, output = read_file(
                workdir,
                path=str(args.get("path", "")),
                start_line=int(args.get("start_line", 1)),
                end_line=int(args["end_line"]) if args.get("end_line") is not None else None,
            )
        elif call.name == "edit_file":
            ok, output = edit_file(
                workdir,
                path=str(args.get("path", "")),
                target=str(args.get("target", "")),
                replacement=str(args.get("replacement", "")),
                replace_all=bool(args.get("replace_all", False)),
            )
        elif call.name == "search":
            ok, output = search_workspace(
                workdir,
                pattern=str(args.get("pattern", "")),
                path=str(args.get("path", ".")),
            )
        elif call.name == "shell":
            ok, output = run_shell(
                workdir,
                command=str(args.get("command", "")),
                timeout_sec=int(args.get("timeout_sec", shell_timeout_sec)),
            )
        else:
            ok, output = False, f"Error: unknown tool '{call.name}'. Available: read_file, edit_file, search, shell"
    except Exception as exc:  # defensive tool boundary
        ok, output = False, f"Tool execution exception in '{call.name}': {exc}"

    return ToolResult(
        tool_call_id=call.id,
        name=call.name,
        ok=ok,
        output=output,
        duration_ms=(time.monotonic() - t0) * 1000.0,
    )
