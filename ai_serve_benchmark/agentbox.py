"""The only place where a coding harness runs -- a program that reads files, edits them and runs commands as a
model tells it. Rules (tests/test_agentbox.py holds them):

- It runs inside bubblewrap like model-written Java (javabox.py): every namespace unshared, an own process table,
  the system's program directories read only, a private /tmp, a throw-away home, and one work directory that is
  made for this run. The real home directory, the project and every other disk are not there.
- No network of its own. One door leads out: inside the box `MODEL_SERVER` (http://127.0.0.1:DOOR_PORT) is a
  small forwarder to a unix socket; outside, a proxy answers on that socket and passes on only what a chat needs
  -- ALLOWED, exact method and path -- to the model server on this machine. Everything else gets 403 and never
  reaches the server: its management API trusts every caller from this machine, and a harness must not be one.
  The model server must be a loopback address.
- The harness's own program folder(s) are bound read only (`tools`).
- Limits: wall time (the whole process group is killed), memory and number of processes of the whole box where a
  systemd user session is there, the size of a written file, the amount of output read.
- The environment is what the caller gives, plus PATH, HOME and MODEL_SERVER. Nothing of ours is inherited.
- What comes back: the harness's output (bounded) and the work directory's regular files -- at most MAX_FILES
  files of at most MAX_FILE bytes, no links. File names given to the box are checked.
- Where the box cannot be built (not Linux, no bubblewrap) `available()` says why and `run` refuses.

Threat: a model that makes the harness run hostile commands, and a harness that does more than it was asked."""
from __future__ import annotations

import http.client
import json
import http.server
import os
import re
import shutil
import socketserver
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

from ai_serve_benchmark import javabox

DOOR_PORT = 18030
ALLOWED = (("POST", "/v1/chat/completions"), ("POST", "/v1/responses"), ("GET", "/v1/models"))
MAX_FILES, MAX_FILE = 200, 400_000
MAX_BODY = 8_000_000
TIME_LIMIT_S = 600
BOX_MEMORY_MB, BOX_TASKS = 6144, 1024
_NAME = re.compile(r"^(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+$")
Refused = javabox.Refused

# Runs inside the box: listens on the door's port and passes every connection on to the unix socket, then runs the
# command and ends with its exit code.
_INSIDE = r'''
import os, socket, subprocess, sys, threading
port, sock_path = int(sys.argv[1]), sys.argv[2]
def pump(a, b):
    try:
        while True:
            data = a.recv(65536)
            if not data:
                break
            b.sendall(data)
    except OSError:
        pass
    finally:
        for s in (a, b):
            try: s.shutdown(socket.SHUT_RDWR)
            except OSError: pass
def serve():
    srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port)); srv.listen(64)
    while True:
        conn, _ = srv.accept()
        out = socket.socket(socket.AF_UNIX)
        try: out.connect(sock_path)
        except OSError:
            conn.close(); continue
        threading.Thread(target=pump, args=(conn, out), daemon=True).start()
        threading.Thread(target=pump, args=(out, conn), daemon=True).start()
threading.Thread(target=serve, daemon=True).start()
sys.exit(subprocess.call(sys.argv[3:]))
'''


def available() -> str:
    """'' when a harness can be boxed here, else the reason."""
    if not sys.platform.startswith("linux"):
        return "the agent box needs Linux (bubblewrap)"
    if not shutil.which("bwrap"):
        return "the agent box needs bubblewrap (bwrap)"
    if not Path("/usr/bin/python3").exists():
        return "the agent box needs /usr/bin/python3"
    return ""


if hasattr(socketserver, "UnixStreamServer"):
    class _UnixServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
        daemon_threads = True
else:                            # pragma: no cover -- Windows has no Unix sockets; the box runs on Linux alone
    _UnixServer = None           # (available() says so before anything would use it)


def tokens_in(data: bytes) -> Dict[str, int]:
    """The tokens one answer cost, from a plain JSON answer or a stream of `data:` events: OpenAI's `usage`
    (prompt tokens counted whole, cached ones included), else llama.cpp's `timings` (prompt_n read now + cache_n
    taken from the cache). The last event that carries them wins; nothing readable counts as nothing."""
    out = {"prompt": 0, "completion": 0, "cached": 0}
    text = data.decode("utf-8", "replace")
    pieces = [line[5:].strip() for line in text.splitlines() if line.startswith("data:")] or [text]
    for piece in pieces:
        try:
            event = json.loads(piece)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        usage, timings = event.get("usage") or {}, event.get("timings") or {}
        if not isinstance(usage, dict) or not isinstance(timings, dict):
            continue
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens") if usage else None
        if cached is None:
            cached = timings.get("cache_n")
        if usage.get("prompt_tokens") is not None or usage.get("completion_tokens") is not None:
            out = {"prompt": int(usage.get("prompt_tokens") or 0), "completion": int(usage.get("completion_tokens") or 0),
                   "cached": int(cached or 0)}
        elif timings.get("prompt_n") is not None or timings.get("predicted_n") is not None:
            out = {"prompt": int(timings.get("prompt_n") or 0) + int(timings.get("cache_n") or 0),
                   "completion": int(timings.get("predicted_n") or 0), "cached": int(timings.get("cache_n") or 0)}
    return out


class History:
    """Compactions as the door sees them, for any harness. A conversation is known by its first system and first user
    message; its message list normally only grows. When a later request of a known conversation carries fewer
    messages than the one before, the history was compacted. Each conversation is followed on its own, so a harness
    talking in several at once is counted right. (Not seen: a compaction that also rewrites the first task -- that
    looks like a new conversation; the harness's own count, reported_compactions(), covers it where there is one.)"""

    def __init__(self) -> None:
        self._last: Dict[str, int] = {}
        self.compactions = 0
        self._lock = threading.Lock()

    @property
    def conversations(self) -> int:
        return len(self._last)

    def see(self, body: Optional[bytes]) -> None:
        try:
            msgs = json.loads(body or b"").get("messages")
        except (ValueError, AttributeError):
            return
        if not isinstance(msgs, list) or not msgs:
            return
        first = lambda role: next((json.dumps(m.get("content"), sort_keys=True) for m in msgs        # noqa: E731
                                   if isinstance(m, dict) and m.get("role") == role), "")
        key = first("system") + "\x00" + first("user")
        with self._lock:
            before = self._last.get(key)
            if before is not None and len(msgs) < before:
                self.compactions += 1
            self._last[key] = len(msgs)


_COMPACTION_EVENT = re.compile(r"compact", re.I)


class ReportedCompactions:
    """The harness's own count, from its JSON-lines output (kilo, opencode `--format json`), read piece by piece as
    it comes (feed()), so nothing past the kept output is missed: events whose type names a compaction starting
    (`compaction.started`), else the ones saying it happened (`session.compacted`), plus parts of type `compaction`.
    Lines that are not JSON are left out; a line longer than MAX_LINE is skipped."""
    MAX_LINE = 4_000_000

    def __init__(self) -> None:
        self.started = self.done = self.parts = 0
        self._rest = b""
        self._skip = False

    def feed(self, chunk: bytes) -> None:
        data = self._rest + chunk
        lines = data.split(b"\n")
        self._rest = lines.pop()
        for line in lines:
            if self._skip:
                self._skip = False
                continue
            self._line(line)
        if len(self._rest) > self.MAX_LINE:
            self._rest, self._skip = b"", True

    def _line(self, line: bytes) -> None:
        if b"ompact" not in line:
            return
        try:
            e = json.loads(line)
        except ValueError:
            return
        if not isinstance(e, dict):
            return
        kind = str(e.get("type") or "")
        part = e.get("part") if isinstance(e.get("part"), dict) else {}
        if kind.endswith("compaction.started"):
            self.started += 1
        elif _COMPACTION_EVENT.search(kind):
            self.done += 1
        if str(part.get("type") or "") == "compaction":
            self.parts += 1

    @property
    def count(self) -> int:
        if self._rest and not self._skip:
            self._line(self._rest)
            self._rest = b""
        return (self.started or self.done) + self.parts


def reported_compactions(output: str) -> int:
    r = ReportedCompactions()
    r.feed(output.encode())
    return r.count


def _door(sock_path: str, host: str, port: int, seen: Dict[str, int],
          tokens: Optional[Dict[str, int]] = None, calls: Optional[List[Dict[str, int]]] = None,
          history: Optional[History] = None) -> _UnixServer:
    """The proxy outside the box: only ALLOWED reaches the model server. `seen` counts what came to the door,
    `tokens` adds up what the answers cost (tokens_in)."""
    lock = threading.Lock()

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def address_string(self) -> str:
            return "box"

        def log_message(self, *args: Any) -> None:
            pass

        def _refuse(self) -> None:
            self.send_response(403)
            self.send_header("Content-Length", "0")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True

        def _pass(self) -> None:
            if (self.command, self.path) not in ALLOWED:
                seen["refused"] = seen.get("refused", 0) + 1
                return self._refuse()
            seen[self.path] = seen.get(self.path, 0) + 1
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return self._refuse()
            if length > MAX_BODY or self.headers.get("Transfer-Encoding"):
                return self._refuse()
            body = self.rfile.read(length) if length else None
            if history is not None and self.path != "/v1/models":
                history.see(body)
            up = http.client.HTTPConnection(host, port, timeout=TIME_LIMIT_S)
            try:
                keep = {k: v for k, v in self.headers.items()
                        if k.lower() in ("content-type", "accept", "authorization", "x-request-id")}
                up.request(self.command, self.path, body=body, headers=keep)
                answer = up.getresponse()
                self.send_response(answer.status)
                for k, v in answer.getheaders():
                    if k.lower() in ("content-type", "cache-control"):
                        self.send_header(k, v)
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
                kept, size = [], 0
                while True:
                    chunk = answer.read1(65536)
                    if not chunk:
                        break
                    if size < MAX_BODY:
                        kept.append(chunk)
                        size += len(chunk)
                    else:                          # very long: keep the end, where a stream's usage comes
                        kept = kept[-8:] + [chunk]
                    self.wfile.write(chunk)
                    self.wfile.flush()
                if tokens is not None:
                    cost = tokens_in(b"".join(kept))
                    with lock:
                        for k, v in cost.items():
                            tokens[k] = tokens.get(k, 0) + v
                        if calls is not None:
                            calls.append(cost)
            except OSError:
                self.close_connection = True
            finally:
                up.close()
        do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = do_OPTIONS = _pass

    srv = _UnixServer(sock_path, Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def _collect(work: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for root, dirs, names in os.walk(work, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not (Path(root) / d).is_symlink())
        for name in sorted(names):
            p = Path(root) / name
            if p.is_symlink() or not p.is_file():
                continue
            try:
                if p.stat().st_size > MAX_FILE:
                    continue
                text = p.read_bytes().decode("utf-8", "replace")
            except OSError:
                continue
            out[str(p.relative_to(work))] = text
            if len(out) >= MAX_FILES:
                return out
    return out


def run(command: List[str], files: Dict[str, str], model_server: str, tools: Optional[Dict[str, str]] = None,
        env: Optional[Dict[str, str]] = None, time_limit: float = TIME_LIMIT_S) -> Dict[str, Any]:
    """Runs `command` in a fresh work directory holding `files`.
    {"out", "exit", "timed_out", "seconds", "files": the work directory afterwards,
     "requests": how often each allowed path was asked, and "refused", "tokens": what the answers cost together,
     "calls": each answer's cost in order, "compactions": how often a conversation's history was rewritten (History), "conversations": how many,
     "reported_compactions": the harness's own count where its output has one (reported_compactions())}"""
    why = available()
    if why:
        raise Refused(why)
    url = urlsplit(model_server)
    if url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost", "::1") or not url.port:
        raise Refused("the model server must be an http address of this machine with a port")
    if not isinstance(files, dict) or len(files) > MAX_FILES:
        raise Refused("too many files")
    for name, text in files.items():
        if not isinstance(name, str) or not _NAME.match(name) or ".." in name.split("/") or name.startswith("."):
            raise Refused(f"file name not allowed: {name!r}"[:120])
        if not isinstance(text, str) or len(text) > MAX_FILE:
            raise Refused(f"{name}: too long or not text")
    for inside, outside in (tools or {}).items():
        if not re.fullmatch(r"/tool[A-Za-z0-9_./-]*", inside) or ".." in inside or not Path(outside).is_dir():
            raise Refused(f"tools folder not allowed: {inside!r}")
    if not command or any(not isinstance(a, str) for a in command):
        raise Refused("no command")
    with tempfile.TemporaryDirectory(prefix="kernweiss-agent-") as tmp:
        work, door = Path(tmp) / "work", Path(tmp) / "door"
        work.mkdir()
        door.mkdir()
        for name, text in files.items():
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            (work / name).write_text(text, encoding="utf-8")
        (door / "inside.py").write_text(_INSIDE, encoding="utf-8")
        seen: Dict[str, int] = {}
        tokens: Dict[str, int] = {"prompt": 0, "completion": 0, "cached": 0}
        calls: List[Dict[str, int]] = []
        history = History()
        srv = _door(str(door / "sock"), url.hostname, url.port, seen, tokens, calls, history)
        given = {"PATH": "/usr/bin:/bin", "HOME": "/home/agent", "LANG": "C.UTF-8", **(env or {}),
                 "MODEL_SERVER": f"http://127.0.0.1:{DOOR_PORT}"}
        args = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv"]
        for k, v in given.items():
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k) or not isinstance(v, str):
                raise Refused(f"environment name not allowed: {k!r}")
            args += ["--setenv", k, v]
        args += ["--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
                 "--symlink", "usr/bin", "/bin", "--symlink", "usr/sbin", "/sbin", "--proc", "/proc", "--dev", "/dev",
                 "--tmpfs", "/tmp", "--tmpfs", "/home/agent", "--dir", "/etc",
                 "--ro-bind", str(door), "/door", "--bind", str(work), "/work", "--chdir", "/work"]
        for extra in ("/etc/ssl", "/etc/alternatives", "/etc/passwd", "/etc/group", "/etc/nsswitch.conf"):
            if Path(extra).exists():           # certificates and names: programs expect them; nothing secret
                args += ["--ro-bind", extra, extra]
        for extra in sorted(p for p in Path("/etc").glob("java*") if p.is_dir()):
            args += ["--ro-bind", str(extra), str(extra)]
        for inside, outside in (tools or {}).items():
            args += ["--ro-bind", outside, inside]
        args += ["/usr/bin/python3", "/door/inside.py", str(DOOR_PORT), "/door/sock", *command]
        if shutil.which("systemd-run"):
            import subprocess
            if subprocess.run(["systemd-run", "--user", "--scope", "-q", "true"], capture_output=True).returncode == 0:
                args = ["systemd-run", "--user", "--scope", "-q", "-p", f"MemoryMax={BOX_MEMORY_MB}M",
                        "-p", "MemorySwapMax=0", "-p", f"TasksMax={BOX_TASKS}"] + args
        try:
            reported = ReportedCompactions()
            ran = javabox._call(args, time_limit, watch=reported.feed)
        finally:
            srv.shutdown()
            srv.server_close()
        return {**ran, "files": _collect(work), "requests": seen, "tokens": tokens,
                "calls": calls, "compactions": history.compactions,
                "conversations": history.conversations, "reported_compactions": reported.count}
