"""What a run records about the hardware (owner, 2026-12-03: "the device with its innards, so we can compare later
with the machines we run it on"): the server's machine and how the model was loaded there (from ai-serve), and the
machine the benchmark ran on. Volatile readings (memory in use) are left out, so two runs compare by their hardware.
Paths, host names, GPU UUIDs and addresses stay local: `shareable()` is what may leave the machine."""
import json

from ai_serve_benchmark import device

VERSION = {
    "version": 29, "changed": "long text", "os": "Linux", "os_release": "7.1.5-generic", "os_version": "#1 SMP",
    "ram_total_mb": 96434, "ram_architecture": "discrete",
    "gpus": [{"index": 0, "name": "NVIDIA GeForce RTX 3090", "driver_version": "580.1", "total": 24576, "used": 6064,
              "free": 18061, "usage_percent": 24.7, "uuid": "GPU-ec71", "runtime": {"vendor": "nvidia", "kind": "cuda",
                                                                                       "version": "13.0"}}],
    "components": {"llamacpp": {"binary": "/home/someone/llama.cpp/llama-server", "build_number": 12818,
                                "commit": "a386950", "raw": "version: 1 (build 12818)\nbuilt with GNU 13.3.0 for Linux x86_64"}},
}
STATUS = {"instances": [
    {"port": 45175, "model": "/home/someone/models/gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf", "pid": 1, "n_gpu_layers": -1,
     "gpu_id": 0, "gpu_ids": None, "ctx_size": 32000, "parallel": 1, "draft_model": "/m/mtp-gemma-4-E4B-it.gguf",
     "mtp_active": True, "mmproj_path": "/m/gemma-4-E4B-it-mmproj-F32.gguf", "tps": 219.9},
    {"port": 45176, "model": "/m/other.gguf", "gpu_id": 1}],
    "devices": []}
CATALOG = {"models": [{"id": "gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf", "quant": "Q4_K_XL", "arch": "gemma4",
                       "size_mb": 4600, "context_length": 131072, "vision": True, "mtp": True, "thinking": True}]}


def test_server_machine_without_volatile_readings():
    s = device.server(VERSION)
    gpu = s["gpus"][0]
    assert gpu["name"] == "NVIDIA GeForce RTX 3090" and gpu["memory_mb"] == 24576 and gpu["runtime"]["kind"] == "cuda"
    assert not {"used", "free", "usage_percent"} & set(gpu)
    assert s["llamacpp"] == {"build": 12818, "commit": "a386950", "built_with": "built with GNU 13.3.0 for Linux x86_64"}
    assert s["ram_total_mb"] == 96434 and s["ram_architecture"] == "discrete" and s["backend"] == 29
    assert "changed" not in s


def test_how_the_model_was_loaded():
    inst = device.instance(STATUS, "gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf", CATALOG)
    assert inst["gpu_ids"] == [0] and inst["ctx_size"] == 32000 and inst["parallel"] == 1
    assert inst["draft_model"] == "mtp-gemma-4-E4B-it.gguf" and inst["mtp_active"] is True
    assert inst["file"] == "gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf" and inst["quant"] == "Q4_K_XL" and inst["arch"] == "gemma4"
    assert device.instance(STATUS, "not-running.gguf", CATALOG) is None


def test_this_machine_is_described_on_every_os():
    me = device.local()
    assert me["os"] and me["machine"] and me["python"] and me["cpu_count"] >= 1
    assert "ram_total_mb" in me and "cpu" in me and "gpus" in me


def test_shareable_drops_what_identifies_the_owner():
    record = {"server": dict(device.server(VERSION), uuid_like="GPU-ec71"),
              "client": {"os": "Linux", "hostname": "my-box", "cpu": "AMD Ryzen 9", "node": "my-box"},
              "instance": {"file": "m.gguf", "path": "/home/someone/m.gguf"},
              "base_url": "http://100.64.1.2:8030"}
    out = json.dumps(device.shareable(record))
    for secret in ("my-box", "/home/someone", "GPU-ec71", "100.64.1.2"):
        assert secret not in out
    assert "AMD Ryzen 9" in out and "RTX 3090" in out
