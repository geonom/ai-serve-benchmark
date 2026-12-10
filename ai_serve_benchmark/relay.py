"""The relay (owner 2026-12-10, after a comment that three fresh sessions did better than one): the same case asked
directly, and handed through three fresh sessions --

  1. handover: the task with its documents -> handover.md (every fact, figure, rule and every later change; no result);
  2. plan: handover.md alone -> plan.md and data.csv (the steps, the figures as a table; no result);
  3. work: the case's own system prompt (its rules and answer form) with handover.md, plan.md and data.csv instead of
     the documents -> the answer, scored exactly like a direct one.

Every stage is a fresh chat of two messages: what reaches the next one is only what the last one wrote. In the
comment a person talks the task through in stage 1; here nobody does, the model writes the handover alone -- the
weakest point of the transfer, and the place to look when a relay fails (a late change that never made it into
handover.md). Cases: the quick test's (cases/quick.json) of tasks answered as one JSON object without pictures or
tools -- by default the four where changes and amendments matter most."""
from __future__ import annotations

import datetime as dt
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from ai_serve_benchmark import cases, item as I, lang, runner, sampling

TASKS = ("documents", "tables", "matching", "planning")
RUNS = 5
MAX_TOKENS = 8192

TEXTS = {
    "handover_system": (
        "Du gibst eine Aufgabe an eine Kollegin ab, die sie in einer neuen Sitzung erledigt. Sie sieht die Unterlagen "
        "unten nicht -- nur, was du schreibst. Schreib handover.md: zuerst den Auftrag selbst, wörtlich und vollständig "
        "(was genau gefragt oder zu tun ist, mit allen Angaben dazu), dann jede Tatsache, Zahl, jedes Datum, "
        "jeden Namen, jede Regel und Bedingung, die die Arbeit braucht, und jede spätere Änderung, Korrektur oder "
        "Ergänzung mit dem, was sie ersetzt, und welche Fassung gilt. Übernimm Zahlen genau. Erledige die Aufgabe "
        "nicht selbst und nenne kein Ergebnis.",
        "You are handing a task over to a colleague who will do it in a new session. They will not see the documents "
        "below -- only what you write. Write handover.md: first the request itself, word for word and complete (what "
        "exactly is asked or to be done, with everything said about it), then every fact, figure, date, name, rule and "
        "condition the work needs, and every later change, correction or amendment with what it replaces and which "
        "version applies. Copy figures exactly. Do not do the task yourself and give no result."),
    "handover_user": ("Die Aufgabe und ihre Regeln:\n\n{system}\n\nDie Unterlagen:\n\n{user}",
                      "The task and its rules:\n\n{system}\n\nThe documents:\n\n{user}"),
    "check_system": (
        "Du bekommst Unterlagen zu einer Aufgabe und den Entwurf einer Übergabenotiz für eine Kollegin, die die "
        "Unterlagen nie sehen wird. Geh die Unterlagen Abschnitt für Abschnitt durch und vergleiche mit dem Entwurf: "
        "ergänze, was ihr fehlen würde, und berichtige, was nicht stimmt. Gib die vollständige, verbesserte "
        "handover.md zurück -- nur sie. Erledige die Aufgabe nicht und nenne kein Ergebnis.",
        "You get the documents of a task and the draft of a handover note for a colleague who will never see the "
        "documents. Go through the documents section by section and compare them with the draft: add what they would "
        "be missing and correct what is wrong. Return the complete, improved handover.md -- only that. Do not do the "
        "task and give no result."),
    "check_user": ("Die Aufgabe und ihre Regeln:\n\n{system}\n\nDie Unterlagen:\n\n{user}\n\n# Entwurf: handover.md\n\n{draft}",
                   "The task and its rules:\n\n{system}\n\nThe documents:\n\n{user}\n\n# Draft: handover.md\n\n{draft}"),
    "plan_system": (
        "Du bekommst eine Übergabenotiz zu einer Aufgabe. Plane die Arbeit und trag die Zahlen, die sie braucht, in eine "
        "Tabelle ein. Antworte mit genau zwei Blöcken: einem ```markdown-Block mit plan.md (die Schritte der Reihe nach "
        "und worauf zu achten ist) und einem ```csv-Block mit data.csv (eine Zeile je Posten, die Spalten, die die "
        "Arbeit braucht). Erledige die Arbeit nicht und nenne kein Ergebnis.",
        "You get a handover note for a task. Plan the work and put the figures it needs into a table. Answer with "
        "exactly two blocks: a ```markdown block with plan.md (the steps in order and what to watch for) and a ```csv "
        "block with data.csv (one row per item, the columns the work needs). Do not do the work and give no result."),
    "work_user": ("Alles, was du für diese Aufgabe hast, haben Kolleginnen vorbereitet:\n\n"
                  "# handover.md\n\n{handover}\n\n# plan.md\n\n{plan}\n\n# data.csv\n\n```csv\n{csv}\n```",
                  "Everything you have for this task was prepared by colleagues:\n\n"
                  "# handover.md\n\n{handover}\n\n# plan.md\n\n{plan}\n\n# data.csv\n\n```csv\n{csv}\n```"),
}


def text(key: str) -> str:
    de, en = TEXTS[key]
    return lang.pick(de, en)


def blocks(answer: str) -> Tuple[str, str]:
    """Stage 2's answer -> (plan.md, data.csv). Without fences the whole answer is the plan and the table is empty."""
    found = re.findall(r"```([a-zA-Z]*)\s*\n(.*?)```", answer or "", flags=re.S)
    plan = next((b for kind, b in found if kind.lower() in ("markdown", "md")), None)
    csv = next((b for kind, b in found if kind.lower() == "csv"), None)
    if plan is None:
        plan = next((b for kind, b in found if kind.lower() not in ("csv",)), None)
    return (plan if plan is not None else (answer or "")).strip(), (csv or "").strip()


def quick(dims=TASKS) -> Dict[str, List[I.Item]]:
    """The quick test's cases of these tasks (cases/quick.json)."""
    chosen = runner.quick_cases()
    out = {}
    for d in dims:
        names = set(chosen.get(d) or [])
        items = [it for it in cases.load(d) if it.id.split("/", 1)[1] in names]
        out[d] = [it for it in items if it.schema and not it.images and not it.tools]
    return out


def run(base_url: str, model: str, cases_by_dim: Optional[Dict[str, List[I.Item]]] = None, runs: int = RUNS,
        out_dir: Path = Path("results/relay"), transport=runner.http, api_key: Optional[str] = None,
        language: str = "de", gpu: Optional[str] = None, parallel: int = 2, variant: str = "plain", direct: bool = True,
        progress: Callable[[str], None] = lambda _: None) -> Dict[str, Any]:
    lang.use(language)
    cases_by_dim = cases_by_dim if cases_by_dim is not None else quick()
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    url = base_url.rstrip("/") + "/v1/chat/completions"
    started = dt.datetime.now()
    result: Dict[str, Any] = {"model": model, "lang": language, "runs": runs, "started": started.isoformat(timespec="seconds"),
                              "base_url": base_url, "cases": {}, "summary": {}, "partial": True,
                              # plain: handover, plan, work; check: a fresh session completes the handover against the
                              # documents before the plan (variant 2, a general second look)
                              "variant": variant}
    out_dir = Path(out_dir)
    path = out_dir / f"{started:%Y%m%d-%H%M%S}-{re.sub(r'[^A-Za-z0-9._-]+', '_', model)}-relay{'' if variant == 'plain' else '-' + variant}-{language}.json"

    def save():
        out_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    def ask(system: str, user: str, seed: int, dim: str, schema: Optional[Dict[str, Any]] = None,
            name: str = "x", note: bool = False) -> Dict[str, Any]:
        # the answer (direct, and the relay's work) thinks where the quick test thinks; the notes never: they are
        # written, not solved (with thinking on, Qwen3.8 thought through the limit while writing the handover)
        thinking = dim in runner.THINK_HELPS and not note
        body = {"model": model, "seed": seed, "max_tokens": MAX_TOKENS, "parallel": parallel,
                "chat_template_kwargs": {"enable_thinking": thinking},
                **sampling.recommended(model, thinking, next((getattr(x, "SAMPLING_TASK", "general") for x in runner.ALL
                                                              if x.ID == dim), "general")).params,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if gpu is not None:
            body["gpu_id"] = int(gpu) if str(gpu).isdigit() else gpu
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}}
        t0 = time.monotonic()
        status, answer = transport(url, body, headers, runner.TIMEOUT_S)
        out = {"seconds": round(time.monotonic() - t0, 2)}
        choice = ((answer.get("choices") or [{}])[0] or {}) if status == 200 else {}
        if not choice.get("message"):
            out["error"] = f"HTTP {status}: {json.dumps(answer)[:300]}"
            return out
        usage = answer.get("usage") or {}
        out.update(content=choice["message"].get("content") or "", finish_reason=choice.get("finish_reason"),
                   tokens=usage.get("completion_tokens") or 0, prompt_tokens=usage.get("prompt_tokens") or 0)
        return out

    def one(it: I.Item, seed: int) -> Dict[str, Any]:
        dim, name = it.dimension, it.id.replace("/", "_")
        direct_out = None           # not asked again when the direct answers are measured already (direct=False)
        if direct:
            d = ask(it.system, it.user, seed, dim, it.schema, name)
            direct_out = {"passed": False, **{k: d[k] for k in ("seconds", "tokens", "finish_reason", "error") if d.get(k) is not None}}
            if "error" not in d:
                direct_out.update(answer=d["content"], **I.check(it, d["content"]))
        stages: Dict[str, Any] = {}
        relay_out: Dict[str, Any] = {"passed": False, "files": {}, "stages": stages}
        h = ask(text("handover_system"), text("handover_user").format(system=it.system, user=it.user), seed, dim, note=True)
        stages["handover"] = {k: h[k] for k in ("seconds", "tokens", "prompt_tokens", "finish_reason", "error") if h.get(k) is not None}
        if "error" in h:
            relay_out["error"] = "handover: " + h["error"]
            return {"seed": seed, "direct": direct_out, "relay": relay_out}
        relay_out["files"]["handover.md"] = h["content"]
        if variant == "check":
            c = ask(text("check_system"), text("check_user").format(system=it.system, user=it.user, draft=h["content"]),
                    seed, dim, note=True)
            stages["check"] = {k: c[k] for k in ("seconds", "tokens", "prompt_tokens", "finish_reason", "error") if c.get(k) is not None}
            if "error" in c:
                relay_out["error"] = "check: " + c["error"]
                return {"seed": seed, "direct": direct_out, "relay": relay_out}
            relay_out["files"]["draft.md"] = h["content"]
            relay_out["files"]["handover.md"] = c["content"]
            h = dict(h, content=c["content"])
        p = ask(text("plan_system"), h["content"], seed, dim, note=True)
        stages["plan"] = {k: p[k] for k in ("seconds", "tokens", "prompt_tokens", "finish_reason", "error") if p.get(k) is not None}
        if "error" in p:
            relay_out["error"] = "plan: " + p["error"]
            return {"seed": seed, "direct": direct_out, "relay": relay_out}
        plan, csv = blocks(p["content"])
        relay_out["files"].update({"plan.md": plan, "data.csv": csv})
        w = ask(it.system, text("work_user").format(handover=h["content"], plan=plan, csv=csv), seed, dim, it.schema, name)
        stages["work"] = {k: w[k] for k in ("seconds", "tokens", "prompt_tokens", "finish_reason", "error") if w.get(k) is not None}
        if "error" in w:
            relay_out["error"] = "work: " + w["error"]
        else:
            relay_out.update(answer=w["content"], **I.check(it, w["content"]))
        cut = [k for k, v in stages.items() if v.get("finish_reason") == "length"]
        if cut:
            relay_out["cut"] = cut          # a stage ran into the limit: read its file before blaming the relay
        return {"seed": seed, "direct": direct_out, "relay": relay_out}

    try:
        for dim, items in cases_by_dim.items():
            tally = {"direct": [0, 0], "relay": [0, 0]}
            for it in items:
                with ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
                    done = list(pool.map(lambda s: one(it, s), range(1, runs + 1)))
                result["cases"][it.id] = {"title": it.title, "level": it.level, "runs": done}
                for r in done:
                    for way in ("direct", "relay"):
                        if r[way] is not None and "error" not in r[way]:
                            tally[way][1] += 1
                            tally[way][0] += bool(r[way].get("passed"))
                result["summary"][dim] = tally
                save()
                progress(f"{it.id}: direct {sum(bool((r['direct'] or {}).get('passed')) for r in done)}/{runs if direct else 0}, "
                         f"relay {sum(bool(r['relay'].get('passed')) for r in done)}/{runs}")
    finally:
        result["partial"] = False if len(result["cases"]) == sum(len(v) for v in cases_by_dim.values()) else True
        save()
        result["file"] = str(path)
        lang.use("de")
    return result


def report(result: Dict[str, Any]) -> str:
    lines = [f"{result['model']} ({result.get('lang', 'de')}), {result['runs']} runs a case: solved directly / by relay"]
    for dim, t in result["summary"].items():
        lines.append(f"  {dim:12} direct {t['direct'][0]}/{t['direct'][1]}   relay {t['relay'][0]}/{t['relay'][1]}")
    for cid, c in result["cases"].items():
        d = sum(bool((r["direct"] or {}).get("passed")) for r in c["runs"])
        r_ = sum(bool(r["relay"].get("passed")) for r in c["runs"])
        tok = [sum((s or {}).get("tokens") or 0 for s in r["relay"].get("stages", {}).values()) for r in c["runs"]]
        dtok = [(r["direct"] or {}).get("tokens") or 0 for r in c["runs"]]
        cut = sum(bool(r["relay"].get("cut")) for r in c["runs"])
        lines.append(f"    {cid:52} {d}/{len(c['runs'])} vs {r_}/{len(c['runs'])}   tokens written "
                     f"{sum(dtok)} vs {sum(tok)}" + (f"   {cut} relay(s) with a stage cut off" if cut else ""))
    return "\n".join(lines)
