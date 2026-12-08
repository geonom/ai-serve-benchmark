"""The same model, the same task -- asked directly, or through a coding harness that reads the files, edits them
and runs commands itself. Does the harness make a difference, and what does it cost?

The task is the Java dimension's three hard hand-written cases (cases/java/schwer-*): the warehouse program as a
folder of files and its reports as MELDUNGEN.md; run k takes case k (in turn). A harness works on that folder inside the agent box (agentbox.py: no network but
a filtered door to the model server, no home, no project). Afterwards the folder's Java files are compiled and run
against the same hidden tests as a direct answer. Per run: solved or not, the tests passed, the seconds it took,
how many requests went to the model, the tokens they cost (prompt with the cached part, and written; counted at the
box's door from each answer), how often it compacted its history (seen at the door: agentbox.History; and as the harness itself reports it,
agentbox.reported_compactions), and whether the
harness ended by itself.

A harness is a program somebody else wrote; each needs its own command line and settings (HARNESSES). One that is
not installed is left out. `direct` is no harness: the model gets the files in one prompt and answers once."""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from ai_serve_benchmark import agentbox, device, item as I, runner, sampling
from ai_serve_benchmark.dimensions import java
from ai_serve_benchmark.world import World

RUNS = 6
TIME_LIMIT_S = 900
DOOR = f"http://127.0.0.1:{agentbox.DOOR_PORT}/v1"
TOOLS = Path(os.environ.get("AI_SERVE_BENCHMARK_TOOLS", Path(__file__).resolve().parent.parent.parent
                            / "ai-serve-benchmark-tools"))
ASK = ("In diesem Ordner liegt das Lagerprogramm von Kernweiß, geschrieben in Java. In MELDUNGEN.md steht, was die "
       "Leute melden, die damit arbeiten. Behebe, was gemeldet wird, indem du die Java-Dateien änderst. Lege keine "
       "Tests an und ändere nichts außer den Quelldateien.")


def _opencode(model: str) -> Optional[Dict[str, Any]]:
    home = TOOLS / "opencode-2.4.5"
    if not (home / "opencode").exists():
        return None
    config = {"model": "local/coder", "update": "disable", "snapshots": False, "providers": {"local": {
        "package": "@opencode/ai/providers/openai-compatible", "settings": {"baseURL": DOOR, "apiKey": "none"},
        "models": {"coder": {"modelID": model, "capabilities": {"tools": True, "input": ["text"], "output": ["text"]},
                             "limit": {"context": 32000, "output": 8192}}}}}}
    return {"version": "2.4.5", "tools": {"/tool/opencode": str(home)}, "files": {"opencode.json": json.dumps(config)},
            "env": {}, "command": ["/tool/opencode/opencode", "run", "--standalone", "--auto", "--format", "json",
                                   "--model", "local/coder", ASK]}


def _kilo(model: str) -> Optional[Dict[str, Any]]:
    home = TOOLS / "kilo-7.8.40"
    if not (home / "kilo").exists():
        return None
    config = {"model": "local/coder", "provider": {"local": {
        "npm": "@ai-sdk/openai-compatible", "options": {"apiKey": "none", "baseURL": DOOR},
        "models": {"coder": {"id": model, "name": "coder", "tool_call": True,
                             "limit": {"context": 32000, "output": 8192}}}}}}
    return {"version": "7.8.40", "tools": {"/tool/kilo": str(home)}, "files": {"kilo.json": json.dumps(config)},
            "env": {"KILO_TELEMETRY_LEVEL": "off", "KILO_DISABLE_AUTOUPDATE": "1", "KILO_DISABLE_MODELS_FETCH": "1",
                    "KILO_DISABLE_LSP_DOWNLOAD": "1", "KILO_DISABLE_CLAUDE_CODE": "1"},
            "command": ["/tool/kilo/kilo", "run", "--auto", "--format", "json", "--dir", "/work", "-m", "local/coder",
                        ASK]}


def _aider(model: str) -> Optional[Dict[str, Any]]:
    venv = Path.home() / ".local/share/uv/tools/aider-chat"
    python = (venv / "bin" / "python").resolve() if (venv / "bin" / "python").exists() else None
    site = next(iter(sorted((venv / "lib").glob("python3*/site-packages"))), None) if venv.exists() else None
    if not python or not site:
        return None
    inside_site = "/tool/aider/" + str(site.relative_to(venv))
    return {"version": "installed", "tools": {"/tool/aider": str(venv), "/tool/py": str(python.parent.parent)},
            "files": {},
            "env": {"PYTHONPATH": inside_site, "OPENAI_API_BASE": DOOR, "OPENAI_API_KEY": "none",
                    "LITELLM_LOCAL_MODEL_COST_MAP": "True"},
            "command": ["/tool/py/bin/" + python.name, "-m", "aider", "--model", "openai/" + model, "--message", ASK,
                        "--yes-always", "--no-git", "--no-auto-commits", "--no-gitignore", "--no-check-update",
                        "--no-show-release-notes", "--no-analytics", "--no-show-model-warnings", "--no-pretty",
                        "--no-fancy-input", "--no-suggest-shell-commands", "--no-detect-urls", "--no-auto-lint",
                        "--chat-history-file", "/tmp/chat.md", "--input-history-file", "/tmp/in.hist",
                        *_names()]}


def _fake(model: str) -> Optional[Dict[str, Any]]:
    """For the tests: a 'harness' that asks the model once and writes the files of its answer."""
    script = ("import json,os,re,urllib.request\n"
              "files={n:open(n).read() for n in sorted(os.listdir('.')) if n.endswith(('.java','.md'))}\n"
              "body=json.dumps({'model':os.environ['MODEL'],'messages':[{'role':'user','content':json.dumps(files)}]}).encode()\n"
              "r=urllib.request.urlopen(urllib.request.Request(os.environ['MODEL_SERVER']+'/v1/chat/completions',data=body,"
              "headers={'Content-Type':'application/json'}),timeout=60)\n"
              "text=json.load(r)['choices'][0]['message']['content']\n"
              "for m in re.finditer(r'```java\\n// Datei: (\\w+\\.java)\\n(.*?)```',text,re.S): open(m.group(1),'w').write(m.group(2))\n"
              "print('fertig')\n")
    return {"version": "test", "tools": {}, "files": {"fake_harness.py": script}, "env": {"MODEL": model},
            "command": ["/usr/bin/python3", "fake_harness.py"]}


HARNESSES: Dict[str, Callable[[str], Optional[Dict[str, Any]]]] = {
    "aider": _aider, "opencode": _opencode, "kilo": _kilo}


def hard_cases() -> List[I.Item]:
    """The Java dimension's hard hand-written cases, in file order."""
    from ai_serve_benchmark import cases
    return [it for it in cases.load(java.ID) if it.level == 3]


def _names() -> List[str]:
    return sorted(folder(hard_cases()[0]))


def folder(item: I.Item) -> Dict[str, str]:
    """The task as a folder: the program's files (from the case's message) and the reports."""
    reports = item.user.split("Das wird gemeldet:\n", 1)[1]
    return {**(java.changed(item.user) or {}), "MELDUNGEN.md": "# Was gemeldet wird\n\n" + reports.strip() + "\n"}


def _score(files: Dict[str, str], item: I.Item) -> Dict[str, Any]:
    changed = {n: t for n, t in files.items() if n.endswith(".java") and "/" not in n and n != java.HARNESS}
    out = java.run_case(java.changed(item.user) or {}, changed, item.tests)
    return {"passed": all(out["results"]), "tests": out["results"], "code_error": out["error"]}


def compare(base_url: str, model: str, harnesses: List[str], out_dir: Path = Path("results/harness"),
            runs: int = RUNS, world_seed: int = 1, transport: runner.Transport = runner.http,
            api_key: Optional[str] = None, extra: Optional[Dict[str, Callable]] = None,
            progress: Callable[[str], None] = lambda _: None, time_limit: float = TIME_LIMIT_S) -> Dict[str, Any]:
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    w = World(world_seed)
    started = dt.datetime.now()
    version = runner._get(base, "/api/version", headers, transport)
    known = {**HARNESSES, **(extra or {})}
    result: Dict[str, Any] = {"kind": "harness", "model": model, "world_seed": world_seed, "runs": runs,
                              "started": started.isoformat(timespec="seconds"), "cases": [],
                              "server": device.server(version) if version else None, "ask": ASK, "ways": {}}
    hard = hard_cases()
    result["cases"] = [hard[(k - 1) % len(hard)].id for k in range(1, runs + 1)]
    for name in harnesses:
        attempts: List[Dict[str, Any]] = []
        way: Dict[str, Any] = {"attempts": attempts}
        result["ways"][name] = way
        for seed in range(1, runs + 1):
            item = hard[(seed - 1) % len(hard)]
            if name == "direct":
                v = item
                rec = sampling.recommended(model, False, java.SAMPLING_TASK)
                body = {"model": model, "seed": seed, "max_tokens": runner.MAX_TOKENS[False], **rec.params,
                        "chat_template_kwargs": {"enable_thinking": False},
                        "messages": [{"role": "system", "content": v.system}, {"role": "user", "content": v.user}]}
                import time
                t0 = time.monotonic()
                status, answer = transport(base + "/v1/chat/completions", body, headers, runner.TIMEOUT_S)
                choice = ((answer.get("choices") or [{}])[0] or {}) if status == 200 else {}
                text = (choice.get("message") or {}).get("content")
                a: Dict[str, Any] = {"seed": seed, "seconds": round(time.monotonic() - t0, 1), "requests": 1,
                                     "tokens": agentbox.tokens_in(json.dumps(answer).encode()) if status == 200
                                     else {"prompt": 0, "completion": 0, "cached": 0}, "compactions": 0}
                if text is None:
                    a.update(passed=False, error=runner._error_text(answer, status)[:300])
                else:
                    a.update(_score(java.changed(text) or {}, item), answer=text)
            else:
                spec = known[name](model) if name in known else None
                if spec is None:
                    way["skipped"] = "not installed"
                    break
                way["version"] = spec["version"]
                try:
                    ran = agentbox.run(spec["command"], {**folder(item), **spec["files"]}, model_server=base,
                                       tools=spec["tools"], env=spec["env"], time_limit=time_limit)
                except agentbox.Refused as e:
                    way["skipped"] = str(e)[:200]
                    break
                asked = sum(n for path, n in ran["requests"].items() if path != "refused")
                a = {"seed": seed, "seconds": ran["seconds"], "requests": asked,
                     "refused_requests": ran["requests"].get("refused", 0), "exit": ran["exit"],
                     "timed_out": ran["timed_out"], "output": ran["out"][-4000:],
                     "tokens": ran["tokens"], "compactions": ran["compactions"], "calls": ran["calls"],
                     "reported_compactions": ran["reported_compactions"], "conversations": ran["conversations"],
                     "changed": sorted(n for n, t in ran["files"].items()
                                       if n.endswith(".java") and n in folder(item) and t != folder(item)[n]),
                     "files": {n: t for n, t in ran["files"].items() if n.endswith(".java") and "/" not in n},
                     **_score(ran["files"], item)}
            attempts.append(a)
            progress(f"{name} run {seed}: {'solved' if a['passed'] else 'not solved'}, "
                     f"{sum(a.get('tests') or [])} tests, {a['seconds']} s, {a.get('requests')} requests")
        way["passed"] = sum(a["passed"] for a in attempts)
        way["runs"] = len(attempts)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"harness-{started:%Y%m%d-%H%M%S}-{runner._slug(model)}.json"
    (out_dir / name).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    result["file"] = str(out_dir / name)
    return result


def report(result: Dict[str, Any]) -> str:
    lines = [f"{result['model']}: the hardest Java level, {result['runs']} runs each way"]
    for name, way in result["ways"].items():
        if way.get("skipped"):
            lines.append(f"  {name:10} skipped: {way['skipped']}")
            continue
        a = way["attempts"]
        mean = lambda k: sum(x.get(k) or 0 for x in a) / len(a) if a else 0      # noqa: E731
        tok = sum((x.get("tokens") or {}).get("prompt", 0) + (x.get("tokens") or {}).get("completion", 0)
                  for x in a) / len(a) if a else 0
        lines.append(f"  {name:10} solved {way['passed']}/{way['runs']}   {mean('seconds'):6.0f} s   "
                     f"{mean('requests'):5.1f} requests   {tok:.0f} tokens   {mean('compactions'):.1f} compactions "
                     f"(harness says {mean('reported_compactions'):.1f})   "
                     + (f"timed out {sum(bool(x.get('timed_out')) for x in a)}" if name != "direct" else ""))
    return "\n".join(lines)
