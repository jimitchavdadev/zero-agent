import tempfile
import unittest
from pathlib import Path

from zero_agent.context import trim_messages
from zero_agent.loop_guard import LoopGuard
from zero_agent.tools.fs_tools import edit_file, read_file
from zero_agent.tools.registry import dispatch_tool
from zero_agent.tools.search_shell import run_shell, search_workspace
from zero_agent.types import ToolCall


class TestToolsAndGuard(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "app.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_path_escape_blocked(self) -> None:
        ok, msg = read_file(self.root, "../../etc/passwd")
        self.assertFalse(ok)
        self.assertIn("escapes workspace", msg)

    def test_edit_file_unique_ambiguous_and_create(self) -> None:
        ok, _ = edit_file(self.root, "app.py", "a - b", "a + b")
        self.assertTrue(ok)
        self.assertIn("a + b", (self.root / "app.py").read_text())

        (self.root / "dup.txt").write_text("foo\nfoo\n", encoding="utf-8")
        ok, msg = edit_file(self.root, "dup.txt", "foo", "bar")
        self.assertFalse(ok)
        self.assertIn("matched 2 times", msg)

        ok, _ = edit_file(self.root, "sub/new.txt", "", "hello")
        self.assertTrue(ok)
        self.assertEqual((self.root / "sub/new.txt").read_text(), "hello")

    def test_search_and_shell_timeout(self) -> None:
        ok, out = search_workspace(self.root, r"def add")
        self.assertTrue(ok)
        self.assertIn("app.py:1:", out)

        ok, out = run_shell(self.root, "sleep 3", timeout_sec=1)
        self.assertFalse(ok)
        self.assertIn("timed out", out)

    def test_dispatch_malformed_json_returns_structured_error(self) -> None:
        res = dispatch_tool(ToolCall("1", "read_file", "{bad json"), self.root)
        self.assertFalse(res.ok)
        self.assertIn("Tool argument error", res.output)

    def test_context_trimming_preserves_pinned_and_pairs(self) -> None:
        msgs = [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "initial task"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "1", "function": {"name": "read_file", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": "1", "content": "A" * 800},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "2", "function": {"name": "shell", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": "2", "content": "latest result"},
        ]
        trimmed, dropped = trim_messages(msgs, char_budget=320, max_tool_output_chars=150)
        self.assertGreaterEqual(dropped, 1)
        self.assertEqual(trimmed[0]["content"], "sys")
        self.assertEqual(trimmed[1]["content"], "initial task")
        # Ensure no orphaned tool message at start of remaining tail
        roles = [m["role"] for m in trimmed]
        for i, role in enumerate(roles):
            if role == "tool":
                self.assertEqual(roles[i - 1], "assistant")

    def test_loop_guard_repeat_oscillation_and_error_streak(self) -> None:
        g1 = LoopGuard(max_identical_calls=3)
        self.assertIsNone(g1.record_call("read_file", '{"path":"a"}', True))
        self.assertIsNone(g1.record_call("read_file", '{"path": "a"}', True))
        self.assertIn("repeated 3 times", g1.record_call("read_file", '{"path":"a"}', True) or "")

        g2 = LoopGuard(max_identical_calls=10)
        for _ in range(2):
            self.assertIsNone(g2.record_call("read_file", '{"path":"a"}', True))
            self.assertIsNone(g2.record_call("edit_file", '{"path":"a"}', True))
        self.assertIsNone(g2.record_call("read_file", '{"path":"a"}', True))
        self.assertIn("oscillation", g2.record_call("edit_file", '{"path":"a"}', True) or "")

        g3 = LoopGuard(max_identical_calls=10, max_consecutive_errors=3)
        self.assertIsNone(g3.record_call("shell", '{"command":"x1"}', False))
        self.assertIsNone(g3.record_call("shell", '{"command":"x2"}', False))
        self.assertIn("3 consecutive", g3.record_call("shell", '{"command":"x3"}', False) or "")
