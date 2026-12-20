import json
import time
import urllib.error
import urllib.request
from typing import Any


class LLMClientError(RuntimeError):
    pass


class RawOpenAIClient:
    """Zero-SDK OpenAI-compatible HTTP chat completions client using urllib.request."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        temperature: float = 0.0,
        timeout_sec: int = 60,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.timeout_sec = timeout_sec
        self.max_retries = max_retries

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> dict[str, Any]:
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
            "temperature": self.temperature,
        }
        data = json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        last_err = ""
        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                    raw = resp.read().decode("utf-8")
                    return json.loads(raw)
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                headers_obj = exc.headers
                code = exc.code
                exc.close()
                last_err = f"HTTP {code}: {body[:400]}"
                if code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    retry_after = headers_obj.get("Retry-After") if headers_obj else None
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else (0.25 * (2**attempt))
                    time.sleep(min(delay, 5.0))
                    continue
                raise LLMClientError(last_err) from exc
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                last_err = str(exc)
                if attempt < self.max_retries:
                    time.sleep(0.25 * (2**attempt))
                    continue
                raise LLMClientError(f"LLM transport failed: {last_err}") from exc

        raise LLMClientError(f"LLM request exhausted retries: {last_err}")
