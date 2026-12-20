import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field


@dataclass
class LoopGuard:
    max_identical_calls: int = 3
    max_consecutive_errors: int = 5
    call_counts: Counter[str] = field(default_factory=Counter)
    recent_signatures: list[str] = field(default_factory=list)
    consecutive_errors: int = 0

    @staticmethod
    def signature(tool_name: str, arguments_json: str) -> str:
        try:
            parsed = json.loads(arguments_json or "{}")
            canonical = json.dumps(parsed, sort_keys=True, separators=(",", ":"))
        except json.JSONDecodeError:
            canonical = (arguments_json or "").strip()
        digest = hashlib.sha256(f"{tool_name}:{canonical}".encode("utf-8")).hexdigest()[:16]
        return f"{tool_name}#{digest}"

    def record_call(self, tool_name: str, arguments_json: str, ok: bool) -> str | None:
        sig = self.signature(tool_name, arguments_json)
        self.call_counts[sig] += 1
        self.recent_signatures.append(sig)
        if len(self.recent_signatures) > 12:
            self.recent_signatures.pop(0)

        if ok:
            self.consecutive_errors = 0
        else:
            self.consecutive_errors += 1

        if self.call_counts[sig] >= self.max_identical_calls:
            return f"identical tool call repeated {self.call_counts[sig]} times ({sig})"

        # Detect A-B-A-B-A-B oscillation across last 6 calls
        if len(self.recent_signatures) >= 6:
            tail = self.recent_signatures[-6:]
            if tail[0] != tail[1] and tail[0] == tail[2] == tail[4] and tail[1] == tail[3] == tail[5]:
                return f"alternating oscillation detected ({tail[0]} <-> {tail[1]})"

        if self.consecutive_errors >= self.max_consecutive_errors:
            return f"{self.consecutive_errors} consecutive tool failures"

        return None
