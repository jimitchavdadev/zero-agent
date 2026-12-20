import json
from typing import Any


def message_char_len(msg: dict[str, Any]) -> int:
    content = msg.get("content") or ""
    if not isinstance(content, str):
        content = json.dumps(content)
    tc = msg.get("tool_calls")
    extra = len(json.dumps(tc)) if tc else 0
    return len(content) + extra + 32


def truncate_tool_output(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    head = max_chars // 2
    tail = max_chars - head
    omitted = len(text) - max_chars
    return f"{text[:head]}\n... [trimmed {omitted} chars from middle] ...\n{text[-tail:]}"


def _group_turns(messages: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Group messages into atomic turn units so tool responses stay paired with their assistant tool_calls."""
    groups: list[list[dict[str, Any]]] = []
    i = 0
    while i < len(messages):
        msg = messages[i]
        if msg.get("role") == "assistant" and msg.get("tool_calls"):
            grp = [msg]
            i += 1
            while i < len(messages) and messages[i].get("role") == "tool":
                grp.append(messages[i])
                i += 1
            groups.append(grp)
        else:
            groups.append([msg])
            i += 1
    return groups


def trim_messages(
    messages: list[dict[str, Any]],
    char_budget: int,
    max_tool_output_chars: int,
) -> tuple[list[dict[str, Any]], int]:
    """Trim oldest middle turns under char_budget while pinning system + initial user task and recent turns."""
    compacted: list[dict[str, Any]] = []
    for m in messages:
        copied = dict(m)
        if copied.get("role") == "tool" and isinstance(copied.get("content"), str):
            copied["content"] = truncate_tool_output(copied["content"], max_tool_output_chars)
        compacted.append(copied)

    total = sum(message_char_len(m) for m in compacted)
    if total <= char_budget or len(compacted) <= 3:
        return compacted, 0

    pinned_head = compacted[:2]  # system + original user goal
    tail_groups = _group_turns(compacted[2:])
    dropped_groups = 0

    while len(tail_groups) > 1:
        cur_len = sum(message_char_len(m) for m in pinned_head) + sum(
            message_char_len(m) for grp in tail_groups for m in grp
        )
        if cur_len <= char_budget:
            break
        tail_groups.pop(0)
        dropped_groups += 1

    result = list(pinned_head)
    if dropped_groups > 0:
        result.append(
            {
                "role": "system",
                "content": f"[Context notice: omitted {dropped_groups} earlier turn group(s) to stay within budget.]",
            }
        )
    for grp in tail_groups:
        result.extend(grp)
    return result, dropped_groups
