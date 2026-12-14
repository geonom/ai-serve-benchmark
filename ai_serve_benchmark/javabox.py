"""The only place where Java written by a model is compiled and run. Rules (tests/test_javabox.py holds them):

- Both the compiler and the program run inside bubblewrap (`bwrap`): every namespace unshared -- no network, not
  even localhost; an own process table; an own user. The file system is the system's program directories, read
  only, a private /tmp, and one work directory made for this run and removed afterwards. The home directory, the
  project and every other disk are not there.
- The compiler runs with `-proc:none`: no annotation processor, so no code of the model runs while compiling.
- Limits: wall time (the whole process group is killed), CPU time, the Java heap, the size of a written file, and
  -- where a systemd user session is there -- memory and the number of processes and threads of the whole box
  (a `systemd-run --scope`). Without systemd the heap and time limits still hold; a thread bomb then ends at the
  time limit.
- The environment is emptied; only a bounded amount of output is read (MAX_OUT), the rest is discarded.
- The sources are written by Python as data into the work directory; their names are checked (plain relative
  paths ending in .java, or a META-INF service file), their number and size are bounded. Python never compiles,
  imports or executes them itself and never hands them to a shell.
- Where the box cannot be built (not Linux, no bubblewrap, no JDK) `available()` says why and `run` refuses.

What the program prints is all that comes back. Whether it is right is decided outside, from values the program
cannot know in advance.

Threat: a model (or a tampered model file) that writes hostile code instead of the class it was asked for."""
from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
try:
    import resource              # Unix only; the box itself runs on Linux alone (available() says so elsewhere)
except ImportError:              # pragma: no cover -- Windows
    resource = None
from typing import Any, Callable, Dict, List, Optional

MAX_FILES, MAX_SOURCE = 20, 60_000
MAX_OUT = 64_000
TIME_LIMIT_S, COMPILE_LIMIT_S = 10, 60
HEAP_MB, BOX_MEMORY_MB, BOX_TASKS = 256, 1024, 256
FILE_LIMIT_MB = 32
COMPILE = ["-proc:none", "-nowarn", "-encoding", "UTF-8", "-d", "classes"]
_NAME = re.compile(r"^(?:[A-Za-z_][A-Za-z0-9_]*/)*[A-Za-z_][A-Za-z0-9_]*\.java$")
_SERVICE = re.compile(r"^META-INF/services/[A-Za-z0-9_.]+$")


class Refused(Exception):
    """Nothing was compiled or run."""


def _jdk() -> Optional[Path]:
    javac = shutil.which("javac")
    if not javac:
        return None
    home = Path(javac).resolve().parent.parent
    return home if (home / "bin" / "java").exists() else None


def available() -> str:
    """'' when Java can be boxed here, else the reason."""
    if not sys.platform.startswith("linux"):
        return "the Java box needs Linux (bubblewrap)"
    if not shutil.which("bwrap"):
        return "the Java box needs bubblewrap (bwrap)"
    if not _jdk():
        return "no Java development kit (javac) found"
    return ""


def _limits() -> None:           # runs in the child before bwrap starts; inherited by everything inside
    os.setsid()
    assert resource is not None, "the Java box needs Linux"
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT_MB << 20, FILE_LIMIT_MB << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _box(work: Path, jdk: Path, command: List[str], cpu_s: int) -> List[str]:
    args = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
            "--setenv", "PATH", "/usr/bin:/bin", "--setenv", "HOME", "/work", "--setenv", "LANG", "C.UTF-8",
            "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
            "--symlink", "usr/bin", "/bin", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--bind", str(work), "/work", "--chdir", "/work"]
    if "/usr" not in str(jdk):                       # a JDK installed elsewhere: only it, read only
        args += ["--ro-bind", str(jdk), str(jdk)]
    if Path("/etc/java-17-openjdk").exists() or Path("/etc/alternatives").exists():
        for extra in sorted(p for p in Path("/etc").glob("java*") if p.is_dir()):      # the JDK's own settings
            args += ["--ro-bind", str(extra), str(extra)]
    inner = ["/usr/bin/prlimit", f"--cpu={cpu_s}", "--"] + command if Path("/usr/bin/prlimit").exists() else command
    args += inner
    if shutil.which("systemd-run"):                  # memory and tasks of the whole box
        probe = subprocess.run(["systemd-run", "--user", "--scope", "-q", "true"], capture_output=True)
        if probe.returncode == 0:
            args = ["systemd-run", "--user", "--scope", "-q", "-p", f"MemoryMax={BOX_MEMORY_MB}M",
                    "-p", "MemorySwapMax=0", "-p", f"TasksMax={BOX_TASKS}"] + args
    return args


def _call(args: List[str], limit_s: float, watch: Optional[Callable[[bytes], None]] = None) -> Dict[str, Any]:
    """Run `args` with the limits; keep MAX_OUT of the output. `watch` (if given) sees every piece of it, also what
    is not kept."""
    t0 = time.monotonic()
    proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            preexec_fn=_limits, env={"PATH": "/usr/bin:/bin",
                                                     **{k: v for k, v in os.environ.items()
                                                        if k in ("XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS")}})
    out, timed_out = b"", False
    os.set_blocking(proc.stdout.fileno(), False)
    while True:
        try:
            chunk = proc.stdout.read(65536)
        except BlockingIOError:
            chunk = None
        if chunk:
            if watch is not None:
                watch(chunk)
            if len(out) < MAX_OUT:
                out += chunk[:MAX_OUT - len(out)]
        elif chunk == b"" and proc.poll() is not None:
            break
        elif proc.poll() is not None and chunk is None:
            break
        else:
            time.sleep(0.02)
        if time.monotonic() - t0 > limit_s:
            timed_out = True
            break
    if proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    return {"out": out.decode("utf-8", "replace"), "exit": proc.returncode, "timed_out": timed_out,
            "seconds": round(time.monotonic() - t0, 2)}


def run(files: Dict[str, str], main: str = "Main", args: Optional[List[str]] = None,
        time_limit: float = TIME_LIMIT_S) -> Dict[str, Any]:
    """Compiles `files` (name -> source) and runs class `main`.
    {"compiled", "compile_error", "out", "exit", "timed_out", "seconds"}"""
    why = available()
    if why:
        raise Refused(why)
    if not isinstance(files, dict) or not files or len(files) > MAX_FILES:
        raise Refused("too many files" if isinstance(files, dict) and files else "no files")
    for name, text in files.items():
        if not isinstance(name, str) or not (_NAME.match(name) or _SERVICE.match(name)) or ".." in name:
            raise Refused(f"file name not allowed: {name!r}"[:120])
        if not isinstance(text, str) or len(text) > MAX_SOURCE:
            raise Refused(f"{name}: too long or not text")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", main) or any(not isinstance(a, str) or len(a) > 200
                                                                  for a in args or []):
        raise Refused("main class or arguments not allowed")
    jdk = _jdk()
    with tempfile.TemporaryDirectory(prefix="kernweiss-java-") as tmp:
        work = Path(tmp)
        for name, text in files.items():
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            (work / name).write_text(text, encoding="utf-8")
        (work / "classes").mkdir()
        sources = sorted(n for n in files if n.endswith(".java"))
        compiled = _call(_box(work, jdk, [str(jdk / "bin" / "javac"), *COMPILE, *sources], COMPILE_LIMIT_S),
                         COMPILE_LIMIT_S)
        if compiled["exit"] != 0 or compiled["timed_out"]:
            return {"compiled": False, "compile_error": compiled["out"][:2000] or "the compiler was stopped",
                    "out": "", "exit": None, "timed_out": compiled["timed_out"], "seconds": compiled["seconds"]}
        ran = _call(_box(work, jdk, [str(jdk / "bin" / "java"), f"-Xmx{HEAP_MB}m", "-Xss512k", "-XX:+UseSerialGC",
                                     "-XX:TieredStopAtLevel=1", "-cp", "classes", main, *(args or [])],
                         int(time_limit) + 5), time_limit)
        return {"compiled": True, "compile_error": "", **ran}
