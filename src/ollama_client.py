"""Minimal client for a local Ollama server. Stdlib only, no API key, no network egress."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

DEFAULT_HOST = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen-coder:latest"
PROBE_TIMEOUT_S = 5
CHAT_TIMEOUT_S = 180


class ModelUnavailable(RuntimeError):
    """The Ollama server is unreachable or returned an unusable response."""


class OllamaClient:
    """Chat client pinned to one model and one host."""

    def __init__(self, model: str = DEFAULT_MODEL, host: str = DEFAULT_HOST) -> None:
        self._model = model
        self._host = host.rstrip("/")

    @property
    def model(self) -> str:
        return self._model

    def available(self) -> bool:
        """True when the server answers on /api/tags within the probe timeout."""
        try:
            with urllib.request.urlopen(f"{self._host}/api/tags", timeout=PROBE_TIMEOUT_S):
                return True
        except (urllib.error.URLError, OSError):
            return False

    def chat(self, messages: list[dict], temperature: float = 0.0) -> str:
        """One non-streaming completion. Returns the assistant text.

        Raises ModelUnavailable on transport failure or a malformed body.
        """
        payload = {
            "model": self._model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        request = urllib.request.Request(
            f"{self._host}/api/chat",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=CHAT_TIMEOUT_S) as response:
                body = json.loads(response.read().decode())
        except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
            raise ModelUnavailable(f"chat failed: {exc}") from exc
        content = body.get("message", {}).get("content")
        if not isinstance(content, str):
            raise ModelUnavailable(f"unexpected response shape: {sorted(body)}")
        return content
