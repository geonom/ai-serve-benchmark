"""The hardware a run was measured on, so runs can be compared across machines later:

- `server(version)`: the server's machine from ai-serve's /api/version (OS, RAM and its kind, GPUs with driver and
  runtime, llama.cpp build) -- without readings that change by the minute (memory in use);
- `instance(status, model, catalog)`: how the model was loaded there (GPUs, context, slots, MTP/draft, quantization);
- `local()`: the machine the benchmark itself ran on (the same one when the server is on loopback), on any OS;
- `shareable(record)`: what may leave the machine (a donated result) -- no paths, host names, GPU UUIDs or addresses.
"""
from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
from typing import Any, Dict, List, Optional


def _base(path: Optional[str]) -> Optional[str]:
    return re.split(r"[\\/]", path)[-1] if path else None


def server(version: Dict[str, Any]) -> Dict[str, Any]:
    llama = (version.get("components") or {}).get("llamacpp") or {}
    raw_lines = (llama.get("raw") or "").splitlines()
    return {
        "backend": version.get("version"),
        "os": version.get("os"), "os_release": version.get("os_release"),
        "ram_total_mb": version.get("ram_total_mb"), "ram_architecture": version.get("ram_architecture"),
        "gpus": [{"index": g.get("index"), "name": g.get("name"), "memory_mb": g.get("total"),
                  "driver": g.get("driver_version"), "runtime": g.get("runtime"),
                  "memory_source": g.get("memory_source")} for g in version.get("gpus") or []],
        "llamacpp": {"build": llama.get("build_number"), "commit": llama.get("commit"),
                     "built_with": next((x for x in raw_lines if x.startswith("built with")), None)} if llama else None,
    }


def instance(status: Dict[str, Any], model: str, catalog: Optional[Dict[str, Any]] = None) -> Optional[Dict]:
    want = _base(model)
    row = next((m for m in (catalog or {}).get("models", []) if m.get("id") == model), {})
    facts = {k: row.get(k) for k in ("quant", "arch", "size_mb", "context_length", "vision", "mtp", "thinking")}
    for i in status.get("instances") or []:
        if _base(i.get("model")) == want:
            ids = i.get("gpu_ids") or ([i["gpu_id"]] if i.get("gpu_id") is not None else [])
            return {"where": "local", "file": want, "gpu_ids": ids, "n_gpu_layers": i.get("n_gpu_layers"),
                    "ctx_size": i.get("ctx_size"), "parallel": i.get("parallel"),
                    "draft_model": _base(i.get("draft_model")), "mtp_active": i.get("mtp_active"),
                    "mmproj": _base(i.get("mmproj_path")), **facts}
    for d in status.get("devices") or []:          # an enrolled device of ai-serve's cluster served it
        if _base(d.get("model") or d.get("model_path")) == want:
            return {"where": "device", "device": d.get("node") or d.get("node_id"), "file": want,
                    "ctx_size": d.get("ctx_size"), **facts}
    return None


def _run(cmd: List[str]) -> str:
    if not shutil.which(cmd[0]):
        return ""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _ram_mb() -> Optional[int]:
    try:
        if sys.platform.startswith("linux"):
            with open("/proc/meminfo") as f:
                kb = int(next(line for line in f if line.startswith("MemTotal")).split()[1])
            return kb // 1024
        if sys.platform == "darwin":
            return int(_run(["sysctl", "-n", "hw.memsize"]) or 0) // 2 ** 20 or None
        if sys.platform == "win32":
            import ctypes

            class MemoryStatus(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MemoryStatus()
            m.dwLength = ctypes.sizeof(MemoryStatus)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.ullTotalPhys // 2 ** 20
    except (OSError, ValueError, StopIteration, AttributeError):
        pass
    return None


def _cpu() -> str:
    if sys.platform.startswith("linux"):
        try:
            with open("/proc/cpuinfo") as f:
                for line in f:
                    if line.startswith(("model name", "Model")):
                        return line.split(":", 1)[1].strip()
        except OSError:
            pass
    if sys.platform == "darwin":
        return _run(["sysctl", "-n", "machdep.cpu.brand_string"]) or platform.processor()
    return platform.processor() or platform.machine()


def _gpus() -> List[Dict[str, Any]]:
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"])
    gpus = []
    for line in out.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 3:
            gpus.append({"name": parts[0], "memory_mb": int(float(parts[1])), "driver": parts[2]})
    if not gpus and sys.platform == "darwin" and platform.machine() == "arm64":
        gpus.append({"name": f"{_cpu()} (unified memory)", "memory_mb": None, "driver": None})
    return gpus


def local() -> Dict[str, Any]:
    return {"os": platform.system(), "os_release": platform.release(), "machine": platform.machine(),
            "cpu": _cpu(), "cpu_count": os.cpu_count() or 1, "ram_total_mb": _ram_mb(), "gpus": _gpus(),
            "python": platform.python_version()}


# --- what may leave the machine ----------------------------------------------------------------------------------

_PRIVATE_KEYS = {"hostname", "node", "uuid", "binary", "path", "pid", "port"}
_ADDRESS = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b|\[[0-9a-fA-F:]+\]")
_HOME = re.compile(r"(?:/home/|/Users/|[A-Za-z]:\\Users\\)[^\s\"']*")


def _clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items() if k.lower() not in _PRIVATE_KEYS and _clean(v) is not _DROP}
    if isinstance(value, list):
        return [x for x in (_clean(v) for v in value) if x is not _DROP]
    if isinstance(value, str):
        if value.startswith(("GPU-", "MIG-")):
            return _DROP
        value = _HOME.sub(lambda m: _base(m.group(0)) or "", value)
        return _ADDRESS.sub("<address>", value)
    return value


_DROP = object()


def shareable(record: Dict[str, Any]) -> Dict[str, Any]:
    out = _clean(record)
    if "base_url" in record:
        host = re.sub(r"^\w+://", "", str(record["base_url"])).split("/")[0].rsplit(":", 1)[0]
        out["base_url"] = "loopback" if host in ("127.0.0.1", "localhost", "[::1]", "::1") else "remote"
    return out
