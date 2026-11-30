"""OpenAI-compatible chat client, so a hosted tier runs through the same harness as a local one.

Configuration comes from the environment, never from code or a committed file:

    AGENT_LAB_BASE_URL   e.g. https://api.example.com/v1
    AGENT_LAB_API_KEY    bearer token for that endpoint
    AGENT_LAB_MODEL      model id to request

Nothing here prints or logs the key.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

REQUEST_TIMEOUT_S = 180


class HostedUnavailable(RuntimeError):
    """The hosted endpoint is unreachable, misconfigured, or returned an unusable body."""


class HostedClient:
    """Chat client for any OpenAI-compatible /chat/completions endpoint."""

    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model

    @classmethod
    def from_env(cls) -> "HostedClient":
        base_url = os.environ.get("AGENT_LAB_BASE_URL", "")
        api_key = os.environ.get("AGENT_LAB_API_KEY", "")
        model = os.environ.get("AGENT_LAB_MODEL", "")
        missing = [
            name
            for name, value in (
                ("AGENT_LAB_BASE_URL", base_url),
                ("AGENT_LAB_API_KEY", api_key),
                ("AGENT_LAB_MODEL", model),
            )
            if not value
        ]
        if missing:
            raise HostedUnavailable(f"missing environment variables: {', '.join(missing)}")
        return cls(base_url, api_key, model)

    @property
    def model(self) -> str:
        return self._model

    def available(self) -> bool:
        """True when the models endpoint accepts the configured key."""
        request = urllib.request.Request(
            f"{self._base_url}/models",
            headers={"Authorization": f"Bearer {self._api_key}"},
        )
        try:
            with urllib.request.urlopen(request, timeout=10):
                return True
        except (urllib.error.URLError, OSError):
            return False

    def chat(self, messages: list[dict], temperature: float = 0.0) -> str:
        payload = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
        }
        request = urllib.request.Request(
            f"{self._base_url}/chat/completions",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_S) as response:
                body = json.loads(response.read().decode())
        except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
            raise HostedUnavailable(f"chat failed: {exc}") from exc
        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise HostedUnavailable(f"unexpected response shape: {sorted(body)}") from exc
        if not isinstance(content, str):
            raise HostedUnavailable("response content was not text")
        return content
