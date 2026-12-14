"""The benchmark's own small web server for its results pages, so that ai-serve can list it under Apps & Services
like any other app (`llama-serve.service.json`). Rules (tests/test_serve.py holds them):

- It listens on loopback only. Who else may reach it is ai-serve's decision, never this app's.
- It only reads: GET and HEAD.
- It serves only files of the built site, looked up by name in a list made at build time. No path is ever joined
  from the request, so there is nothing to traverse; there are no directory listings.
- The `Host` must name this machine, so a page of another site cannot read the results through a rebound name.
  More names only through BENCHMARK_ALLOWED_HOSTS (comma-separated), e.g. the machine's name in the owner's network.
- Every answer carries a Content-Security-Policy without outside content and without scripts -- except the front
  page (overview.py, at `/`), which may run its one inline script, allowed by that script's hash and nothing else;
  everything it shows from the results it sets as text.
- The site is rebuilt when a result file was added or changed.

Threat: a web page open in the owner's browser, or another program on this machine, asking this port."""
from __future__ import annotations

import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, Optional, Tuple

BIND = "127.0.0.1"
PORT = 8097
MAX_PATH = 1024
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8"}
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; img-src data:; style-src 'self' 'unsafe-inline'; "
                               "base-uri 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}
OWN_NAMES = ("localhost", "127.0.0.1", "::1")
FRONT = "overview.html"         # what `/` shows; the site's own index.html stays at /index.html


def host_allowed(header: Optional[str]) -> bool:
    """Whether a Host header names this machine: loopback names, plus those of BENCHMARK_ALLOWED_HOSTS."""
    value = (header or "").strip().lower()
    if not value:
        return False
    if value.startswith("["):                       # [::1]:8097
        name = value[1:].split("]", 1)[0]
    else:
        name = value.rsplit(":", 1)[0] if value.count(":") == 1 else value
    more = [h.strip().lower() for h in os.environ.get("BENCHMARK_ALLOWED_HOSTS", "").split(",") if h.strip()]
    return name in OWN_NAMES or name in more


class Site:
    """The built pages, by name. Rebuilt when the result files changed."""

    def __init__(self, results: Path, out: Path) -> None:
        self.results, self.out = Path(results), Path(out)
        self._lock = threading.Lock()
        self._seen: Optional[Tuple] = None
        self._files: Dict[str, Path] = {}

    def _signature(self) -> Tuple:
        try:
            files = [*self.results.glob("*.json"), *self.results.glob("engines/*/full.log"),
                     *self.results.glob("engines/*/*/speed-*.json")]
            return tuple(sorted((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in files))
        except OSError:
            return ()

    def get(self, name: str) -> Optional[bytes]:
        """The content of a page of the site, or None: `name` is only ever compared with the list of built files."""
        with self._lock:
            now = self._signature()
            if now != self._seen:
                from ai_serve_benchmark import engines, needle, overview, report, site, speed
                site.build(report.load(self.results.glob("*.json")), self.out, speed.load(self.results),
                           needle.load(self.results), engines.load(self.results / "engines"))
                overview.write(self.results, self.out / FRONT, detail_href="index.html")
                self._files = {p.name: p for p in self.out.iterdir() if p.is_file() and p.suffix in TYPES}
                self._seen = now
            path = self._files.get(name)
        try:
            return path.read_bytes() if path else None
        except OSError:
            return None


def make(results: Path, out: Path, port: int = PORT, bind: str = BIND) -> ThreadingHTTPServer:
    if bind != BIND:
        raise ValueError("the results server listens on 127.0.0.1 only; reachability is set in ai-serve")
    pages = Site(results, out)

    class Handler(BaseHTTPRequestHandler):
        server_version = "ai-serve-benchmark"

        def log_message(self, *args) -> None:       # quiet: nothing of a request is written anywhere
            pass

        def _send(self, status: int, body: bytes, kind: str = "text/plain; charset=utf-8", front: bool = False) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            for k, v in HEADERS.items():
                if front and k == "Content-Security-Policy":
                    from ai_serve_benchmark import overview
                    v = overview.csp()
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def do_GET(self) -> None:
            if len(self.path) > MAX_PATH:
                return self._send(414, b"address too long")
            if not host_allowed(self.headers.get("Host")):
                return self._send(403, b"this address does not name this machine")
            name = self.path.split("?", 1)[0][1:] if self.path.startswith("/") else None
            if name == "health":
                return self._send(200, b'{"status": "ok"}', "application/json")
            page = FRONT if name == "" else name
            body = pages.get(page) if page is not None else None
            if body is None:
                return self._send(404, b"no such page")
            self._send(200, body, TYPES[Path(page).suffix], front=page == FRONT)

        do_HEAD = do_GET

    return ThreadingHTTPServer((bind, port), Handler)


def run(results: Path, out: Path, port: int = PORT) -> None:
    srv = make(results, out, port)
    print(f"results pages on http://{BIND}:{srv.server_address[1]}/", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
