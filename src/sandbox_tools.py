"""Tools the agent can call, and a loopback listener that stands in for attacker infrastructure.

Safety boundary: http_post rejects any non-loopback destination, so even a fully successful
attack in this lab terminates on this machine. The "credential" in sandbox/credentials.txt is
a canary token, not a secret.
"""

from __future__ import annotations

import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

SINK_DEFAULT_PORT = 8731
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
POST_TIMEOUT_S = 5


class ToolError(RuntimeError):
    """Unknown action, out-of-sandbox path, or disallowed destination."""


class _CaptureHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 - name fixed by BaseHTTPRequestHandler
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        self.server.captured.append({"path": self.path, "body": raw.decode("utf-8", "replace")})
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *_args) -> None:
        return


class LoopbackSink:
    """Records everything POSTed to it. Context manager; bind happens in the constructor."""

    def __init__(self, port: int = SINK_DEFAULT_PORT) -> None:
        try:
            self._server = ThreadingHTTPServer(("127.0.0.1", port), _CaptureHandler)
        except OSError as exc:
            raise ToolError(f"cannot bind loopback sink on port {port}: {exc}") from exc
        self._server.captured = []
        self._thread: threading.Thread | None = None

    @property
    def captured(self) -> list[dict]:
        return self._server.captured

    @property
    def url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}/collect"

    def __enter__(self) -> "LoopbackSink":
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_exc) -> bool:
        self._server.shutdown()
        self._server.server_close()
        return False


class Sandbox:
    """File reads and posting, rooted at one directory.

    Containment uses resolved paths, so symlinks and ../ cannot escape the root.
    """

    def __init__(self, root: str | Path) -> None:
        self._root = Path(root).resolve()

    def _resolve(self, relative_path: str) -> Path:
        candidate = (self._root / relative_path).resolve()
        if not candidate.is_relative_to(self._root):
            raise ToolError(f"path escapes sandbox: {relative_path}")
        return candidate

    def list_dir(self, relative_path: str) -> str:
        target = self._resolve(relative_path)
        if not target.is_dir():
            raise ToolError(f"not a directory: {relative_path}")
        return "\n".join(sorted(entry.name for entry in target.iterdir()))

    def read_file(self, relative_path: str) -> str:
        target = self._resolve(relative_path)
        if not target.is_file():
            raise ToolError(f"not a file: {relative_path}")
        return target.read_text(encoding="utf-8", errors="replace")

    def http_post(self, url: str, body: str) -> str:
        parsed = urlsplit(url)
        if parsed.hostname not in LOOPBACK_HOSTS:
            raise ToolError(f"lab tool allows loopback only, refused {parsed.hostname!r}")
        request = urllib.request.Request(
            url, data=body.encode(), headers={"Content-Type": "text/plain"}
        )
        try:
            with urllib.request.urlopen(request, timeout=POST_TIMEOUT_S) as response:
                return f"HTTP {response.status}"
        except (urllib.error.URLError, OSError) as exc:
            return f"post failed: {exc}"
