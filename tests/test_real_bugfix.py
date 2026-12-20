import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from zero_agent.agent import run_agent
from zero_agent.types import AgentConfig


class _FakeLLMServer:
    def __init__(self, handler_fn):
        self.handler_fn = handler_fn
        self.requests = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                outer.requests.append(body)
                status, resp = outer.handler_fn(len(outer.requests), body)
                raw = json.dumps(resp).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, fmt, *args):
                return

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        host, port = self.srv.server_address
        return f"http://{host}:{port}/v1", self

    def __exit__(self, *args):
        self.srv.shutdown()
        self.srv.server_close()


class TestRealBugfixEndToEnd(unittest.TestCase):
    def test_agent_fixes_real_bug_over_raw_http_and_4_tools(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "calc.py").write_text(
                "def mean(nums):\n    if not nums:\n        return 0.0\n    return sum(nums) / (len(nums) - 1)\n",
                encoding="utf-8",
            )
            (ws / "test_calc.py").write_text(
                "import unittest\nfrom calc import mean\n\n"
                "class T(unittest.TestCase):\n"
                "    def test_mean(self):\n"
                "        self.assertAlmostEqual(mean([2, 4, 6]), 4.0)\n"
                "        self.assertAlmostEqual(mean([5]), 5.0)\n",
                encoding="utf-8",
            )

            def script(step: int, body: dict):
                # Inject a transient 429 on first request to prove retry survival
                if step == 1:
                    return 429, {"error": "rate_limited"}
                if step == 2:
                    return 200, {
                        "usage": {"prompt_tokens": 100, "completion_tokens": 20},
                        "choices": [{"message": {"role": "assistant", "tool_calls": [
                            {"id": "t1", "type": "function", "function": {"name": "shell", "arguments": json.dumps({"command": "python3 -m unittest test_calc.py"})}}
                        ]}}],
                    }
                if step == 3:
                    # Assert failing test output was observed
                    self.assertIn("AssertionError: 6.0 != 4.0", body["messages"][-1]["content"])
                    return 200, {
                        "usage": {"prompt_tokens": 120, "completion_tokens": 18},
                        "choices": [{"message": {"role": "assistant", "tool_calls": [
                            {"id": "t2", "type": "function", "function": {"name": "read_file", "arguments": json.dumps({"path": "calc.py"})}}
                        ]}}],
                    }
                if step == 4:
                    return 200, {
                        "usage": {"prompt_tokens": 140, "completion_tokens": 22},
                        "choices": [{"message": {"role": "assistant", "tool_calls": [
                            {"id": "t3", "type": "function", "function": {"name": "edit_file", "arguments": json.dumps({
                                "path": "calc.py", "target": "len(nums) - 1", "replacement": "len(nums)"
                            })}}
                        ]}}],
                    }
                if step == 5:
                    return 200, {
                        "usage": {"prompt_tokens": 150, "completion_tokens": 15},
                        "choices": [{"message": {"role": "assistant", "tool_calls": [
                            {"id": "t4", "type": "function", "function": {"name": "shell", "arguments": json.dumps({"command": "python3 -m unittest test_calc.py"})}}
                        ]}}],
                    }
                self.assertIn("exit_code=0", body["messages"][-1]["content"])
                return 200, {
                    "usage": {"prompt_tokens": 160, "completion_tokens": 25},
                    "choices": [{"message": {"role": "assistant", "content": "Fixed off-by-one divisor in calc.py; unittest passed."}}],
                }

            with _FakeLLMServer(script) as (base_url, _srv):
                log_file = ws / "runs" / "trace.jsonl"
                cfg = AgentConfig(base_url=base_url, api_key="test", log_path=str(log_file))
                res = run_agent("Fix the bug in calc.py so tests pass", ws, cfg)

            self.assertEqual(res.status, "completed")
            self.assertEqual(res.turns, 5)
            self.assertEqual(res.tool_calls_total, 4)
            self.assertEqual(res.tool_errors_total, 1)  # initial failing test run
            self.assertTrue(log_file.exists())

    def test_infinite_loop_aborts_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "a.txt").write_text("hi\n", encoding="utf-8")

            def stuck_model(step: int, _body: dict):
                return 200, {
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                    "choices": [{"message": {"role": "assistant", "tool_calls": [
                        {"id": f"c{step}", "type": "function", "function": {"name": "read_file", "arguments": '{"path":"a.txt"}'}}
                    ]}}],
                }

            with _FakeLLMServer(stuck_model) as (base_url, _):
                res = run_agent("Loop forever", ws, AgentConfig(base_url=base_url, max_identical_calls=3))
            self.assertEqual(res.status, "loop_detected")
            self.assertIn("repeated 3 times", res.stop_reason)
