import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class TestCliE2E(unittest.TestCase):
    def test_cli_subprocess_json_and_log_file(self) -> None:
        class Handler(BaseHTTPRequestHandler):
            step = 0
            def do_POST(self):
                Handler.step += 1
                _ = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                if Handler.step == 1:
                    msg = {"role": "assistant", "tool_calls": [
                        {"id": "1", "type": "function", "function": {"name": "search", "arguments": '{"pattern":"BUG"}'}}
                    ]}
                else:
                    msg = {"role": "assistant", "content": "Inspected workspace via CLI"}
                raw = json.dumps({"usage": {"prompt_tokens": 30, "completion_tokens": 12}, "choices": [{"message": msg}]}).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
            def log_message(self, *a):
                return

        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                ws = Path(tmp)
                (ws / "main.py").write_text("# BUG here\n", encoding="utf-8")
                log_p = ws / "trace.jsonl"
                out = subprocess.check_output(
                    [
                        sys.executable, "-m", "zero_agent.cli",
                        "--workdir", str(ws),
                        "--task", "Find BUG",
                        "--base-url", f"http://127.0.0.1:{srv.server_address[1]}/v1",
                        "--log-file", str(log_p),
                        "--json",
                    ],
                    text=True,
                )
                summary = json.loads(out)
                self.assertEqual(summary["status"], "completed")
                self.assertEqual(summary["tool_calls_total"], 1)
                self.assertTrue(log_p.exists())
        finally:
            srv.shutdown(); srv.server_close()
