"""Does a model find one row in a long text -- and does it matter where the row stands?

Apart from the dimensions, and short: one size only, a context of 32 000 tokens filled with the company's delivery
log (about 30 000 tokens, some 700 rows of one kind). A question describes a delivery by four things every row has
-- pastry shop, flavour, size, tour -- and asks for its order number and the number of cakes. Exactly one row fits
all four; six more fit three of them -- three before the asked row and three after it, wherever it stands. Four
settings, each run several times with a new log:

- start, middle, end: the asked row stands at that place;
- all three: three deliveries are asked, one row at each place.

Two earlier versions measured nothing (2026-12-05): a sentence of another kind in the log ("note of the shift
lead: the code is ...") was found by every model from 4B up in every run, and so was a row asked for by its order
number, even with six numbers one digit apart around it. Finding a word that is given is not what is hard.

The answer is structured data and compared exactly, like everywhere in this benchmark. "All three" is solved when
all three rows are right; which place was missed is kept as well. Thinking is off; sampling is the maker's
recommendation, never greedy. One request at a time.
"""
from __future__ import annotations

import datetime as dt
import json
import random
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from ai_serve_benchmark import device, runner, sampling, speed

CONTEXT = 32000
TOOL_ROOM = 16000               # with the search: the window is this much larger, the text stays the same
FILL = 30000                    # prompt tokens aimed at
RUNS = 6
PLACES = ("start", "middle", "end")
SETTINGS = PLACES + ("all",)
WHERE = {"start": 0.03, "middle": 0.5, "end": 0.97}      # share of the log's lines in front of the note

SHOPS = ["Silberlöffel", "Blütenzucker", "Sandmann & Töchter", "Morgenrot", "Zuckerwerk", "Kranz & Krume",
         "Tortenhimmel", "Feinschnitt", "Mandelhof", "Süße Ecke"]
SORTS = ["Klassik", "Blaubeere", "Zitrone-Mohn", "Mango-Maracuja", "Schoko-Haselnuss"]
REMARKS = ["ohne Beanstandung", "Kühlbox zurückgenommen", "Annahme durch die Backstube", "Lieferschein fehlt, "
           "nachgereicht", "Temperatur bei Übergabe 4 °C", "Wunschtermin bestätigt", "ein Karton nachgeliefert"]
SYSTEM = ("Du arbeitest in der Disposition von Kernweiß, einer Manufaktur für vegane Käsekuchen. Beantworte die "
          "Frage ausschließlich aus dem Lieferprotokoll. Antworte nur mit dem JSON-Objekt.")
TOLD = ("Die Antwort ist ein JSON-Objekt mit genau diesem Feld:\n"
        "- lieferungen (Liste): je gefragter Lieferung ein Eintrag, in der Reihenfolge der Frage\n"
        "  - bestellung (Text): die Bestellnummer der Lieferung, z. B. KW-12345\n"
        "  - stueck (ganze Zahl): wie viele Kuchen es waren")
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["lieferungen"], "properties": {
    "lieferungen": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["bestellung", "stueck"],
        "properties": {"bestellung": {"type": "string"}, "stueck": {"type": "integer"}}}}}}
KEYS = ("shop", "sort", "size", "tour")         # what a question names; together they fit one row only
NEAR = 6                # rows that fit three of the four things: three before the asked row, three after it


def _row(rnd: random.Random, number: int) -> Dict[str, Any]:
    return {"number": number, "shop": rnd.choice(SHOPS), "amount": rnd.randrange(1, 25), "sort": rnd.choice(SORTS),
            "size": rnd.choice((16, 20, 26)), "tour": rnd.randrange(1, 9), "remark": rnd.choice(REMARKS)}


def _line(n: int, r: Dict[str, Any]) -> str:
    return (f"{n:05d} | KW-{r['number']} | Konditorei {r['shop']} | {r['amount']} × {r['sort']} {r['size']} cm | "
            f"Tour {r['tour']} | {r['remark']}")


def case(setting: str, run: int, chars: int) -> Dict[str, Any]:
    """One request's text, question, schema and expected answer.

    The log is rows of one kind; nothing marks the asked ones. A question describes a delivery by four things every
    row has -- the pastry shop, the flavour, the size, the tour -- and asks for its order number and the number of
    cakes. Exactly one row fits all four; many fit three of them (the same shop, flavour and size on another tour,
    the same tour, flavour and size for another shop ...), so the row is found only by reading rows whole."""
    rnd = random.Random(f"needle4-{setting}-{run}")
    places = [setting] if setting != "all" else list(PLACES)
    numbers = rnd.sample(range(10000, 100000), 3000)
    head = "LIEFERPROTOKOLL Kernweiß – Auszug " + f"{rnd.randrange(10 ** 9):09d}"
    rows: List[Dict[str, Any]] = []
    size = len(head)
    while size < chars:
        rows.append(_row(rnd, numbers.pop()))
        size += len(_line(len(rows), rows[-1])) + 1
    key = lambda r: tuple(r[k] for k in KEYS)       # noqa: E731
    asked: Dict[str, Dict[str, Any]] = {}
    for place in places:
        at = max(2, min(len(rows) - 3, round(len(rows) * WHERE[place])))
        while key(rows[at]) in {key(r) for r in asked.values()}:
            rows[at] = _row(rnd, numbers.pop())
        asked[place] = rows[at]
    fits = lambda r, a: sum(r[k] == a[k] for k in KEYS)       # noqa: E731
    for r in rows:                                  # by chance no row fits more than two things of an asked one
        while any(r is not a and fits(r, a) >= 3 for a in asked.values()) and not any(r is a for a in asked.values()):
            r["shop"], r["tour"] = rnd.choice(SHOPS), rnd.randrange(1, 9)
    # look-alikes are put there on purpose: NEAR rows that fit three of the four things, half of them before the
    # asked row and half after it -- at every place, so that "takes the first row that nearly fits" costs the same
    # wherever the row stands
    for place, a in asked.items():
        at = next(i for i, r in enumerate(rows) if r is a)
        free = lambda i: not any(rows[i] is x for x in asked.values()) and all(   # noqa: E731
            fits(rows[i], x) < 3 for x in asked.values())
        before = rnd.sample([i for i in range(at) if free(i)], NEAR // 2)
        after = rnd.sample([i for i in range(at + 1, len(rows)) if free(i)], NEAR // 2)
        for i in before + after:
            other = rnd.choice(KEYS)
            rows[i].update({k: a[k] for k in KEYS if k != other})
            while rows[i][other] == a[other]:
                rows[i][other] = _row(rnd, 0)[other]
    near = {place: sum(fits(r, a) == 3 for r in rows) for place, a in asked.items()}
    lines = [head] + [_line(i + 1, r) for i, r in enumerate(rows)]
    order = rnd.sample(places, len(places))         # asked in another order than they stand
    question = ("FRAGE: Welche Bestellnummer hat die Lieferung, und wie viele Kuchen waren es?\n" + "\n".join(
        f"{i}. Konditorei {asked[p]['shop']}, {asked[p]['sort']} {asked[p]['size']} cm, Tour {asked[p]['tour']}"
        for i, p in enumerate(order, start=1)))
    return {"system": SYSTEM + "\n\n" + TOLD, "user": "\n".join(lines) + "\n\n" + question, "schema": SCHEMA,
            "expected": [{"bestellung": f"KW-{asked[p]['number']}", "stueck": asked[p]["amount"]} for p in order],
            "where": order, "near": [near[p] for p in order],
            "rows": [next(i + 2 for i, r in enumerate(rows) if r is asked[p]) for p in order]}


def judge(expected: List[Dict[str, Any]], where: List[str], answer: Optional[str]) -> Dict[str, Any]:
    try:
        got = json.loads(answer or "")
    except ValueError:
        got = None
    entries = got.get("lieferungen") if isinstance(got, dict) else None
    entries = entries if isinstance(entries, list) else []
    hits = {}
    for i, (want, place) in enumerate(zip(expected, where)):
        e = entries[i] if i < len(entries) and isinstance(entries[i], dict) else {}
        number = e.get("bestellung").strip().upper() if isinstance(e.get("bestellung"), str) else None
        hits[place] = (number == want["bestellung"] and e.get("stueck") == want["stueck"]
                       and not isinstance(e.get("stueck"), bool))
    return {"passed": all(hits.values()) and len(entries) == len(expected), "hits": hits}


def measure(base_url: str, model: str, out_dir: Path = Path("results/needle"), runs: int = RUNS,
            gpu: Optional[str] = None, transport: runner.Transport = runner.http, api_key: Optional[str] = None,
            progress: Callable[[str], None] = lambda _: None, fill: int = FILL, context: int = CONTEXT,
            tools: bool = False, lenient: bool = False) -> Dict[str, Any]:
    """`tools`: the same questions, and the model may search the text it was given (toolkit.TextSearch: find a
    string, read lines) in up to six rounds before it answers. The search knows nothing about the log."""
    base = base_url.rstrip("/")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    started = dt.datetime.now()
    if tools:           # the same 30 000-token text, and room for what the searches bring back
        context += TOOL_ROOM
    version = runner._get(base, "/api/version", headers, transport)
    catalog = runner._get(base, "/v1/llm/models", headers, transport) if version else None
    row = next((m for m in (catalog or {}).get("models", []) if m.get("id") == model), {})
    rec = sampling.recommended(model, False, "reasoning")
    result: Dict[str, Any] = {
        "kind": "needle", "model": model, "started": started.isoformat(timespec="seconds"), "base_url": base,
        "gpu_asked": gpu, "context": context, "runs": runs, "tools": tools,
        **({"lenient_tool_calls": True} if lenient else {}), "sampling": {"params": rec.params, "source": rec.source},
        "server": device.server(version) if version else None, "instance": None, "settings": {}}
    limit = row.get("context_length")
    if limit and limit < context:
        result["error"] = f"the model's context ({limit} tokens) is smaller than {context}"
    ratio = speed.CHARS_PER_TOKEN
    if "error" not in result:       # how many characters a token of this log is for this model: one short request
        probe = speed.log_text(0, 12000)
        status, answer = runner.patient(transport, base + "/v1/chat/completions", {
            "model": model, "max_tokens": 1, "ctx_size": context, "parallel": 1,
            "chat_template_kwargs": {"enable_thinking": False}, **({"gpu_id": int(gpu) if str(gpu).isdigit() else gpu}
                                                                   if gpu is not None else {}),
            "messages": [{"role": "user", "content": probe}]}, headers)
        counted = (answer.get("usage") or {}).get("prompt_tokens") if status == 200 else None
        if counted:
            ratio = len(probe) / counted
        else:
            result["error"] = "no answer to the first, short request: " + runner._error_text(answer, status)[:300]
    for setting in SETTINGS if "error" not in result else ():
        attempts: List[Dict[str, Any]] = []
        for run in range(1, runs + 1):
            c = case(setting, run, int(fill * ratio))
            body: Dict[str, Any] = {
                "model": model, "max_tokens": 200, "seed": run, "ctx_size": context, "parallel": 1,
                "chat_template_kwargs": {"enable_thinking": False}, **rec.params,
                "messages": [{"role": "system", "content": c["system"]}, {"role": "user", "content": c["user"]}],
                "response_format": {"type": "json_schema", "json_schema": {
                    "name": "lieferungen", "strict": True, "schema": c["schema"]}}}
            if gpu is not None:
                body["gpu_id"] = int(gpu) if str(gpu).isdigit() else gpu
            calls: List[Dict[str, Any]] = []
            if tools:
                status, answer, calls = _with_search(c, body, lambda b: runner.patient(
                    transport, base + "/v1/chat/completions", b, headers), lenient)
            else:
                status, answer = runner.patient(transport, base + "/v1/chat/completions", body, headers)
            attempt: Dict[str, Any] = {"run": run, **({"calls": calls} if tools else {}), "expected": c["expected"], "where": c["where"], "rows": c["rows"], "near": c["near"],
                                       "system": c["system"], "question": c["user"].rsplit("\n\n", 1)[1]}
            choice = ((answer.get("choices") or [{}])[0] or {}) if status == 200 else {}
            if not choice.get("message"):
                attempt.update(passed=False, hits={}, error=runner._error_text(answer, status)[:300])
                attempts.append(attempt)
                continue
            usage, t = answer.get("usage") or {}, answer.get("timings") or {}
            tokens = usage.get("prompt_tokens") or ((t.get("prompt_n") or 0) + (t.get("cache_n") or 0)) or None
            if tokens:
                ratio = (len(c["system"]) + len(c["user"])) / tokens
            attempt.update(answer=choice["message"].get("content"), prompt_tokens=tokens,
                           **judge(c["expected"], c["where"], choice["message"].get("content")))
            attempts.append(attempt)
            if result["instance"] is None and version:
                page = runner._get(base, "/api/status", headers, transport)
                if page:
                    result["instance"] = device.instance(page, model, catalog)
        result["settings"][setting] = {"passed": sum(a["passed"] for a in attempts), "runs": len(attempts),
                                       "errors": sum("error" in a for a in attempts), "attempts": attempts}
        progress(f"{model} {setting}: {result['settings'][setting]['passed']}/{len(attempts)}")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"needle-{'tools-' if tools else ''}{started:%Y%m%d-%H%M%S}-{runner._slug(model)}.json"
    (out_dir / name).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    result["file"] = str(out_dir / name)
    return result


def _with_search(c: Dict[str, Any], body: Dict[str, Any], send: Callable[[Dict[str, Any]], Tuple[int, Any]],
                 lenient: bool = False) -> Tuple[int, Any, List[Dict[str, Any]]]:
    """The question asked with the text search beside it: (status, the answer to the closing request, the calls)."""
    from ai_serve_benchmark import episode, toolkit
    from ai_serve_benchmark.item import Item
    how = toolkit.HOW_WORK.format(tools="die Suche im Text (suchen, lesen)")
    # the answer's form only comes with the closing question, as in tables_tools / planning_tools
    work, form = SYSTEM.replace(" " + toolkit.FORM_START, ""), toolkit.FORM_START + "\n\n" + TOLD
    assert c["system"] == SYSTEM + "\n\n" + TOLD and work != SYSTEM
    it = Item("needle/tools", "needle", "", work + "\n\n" + how, c["user"], c["schema"], {},
              tools=toolkit.SEARCH_TOOLS, new_world=lambda: toolkit.TextSearch(c["user"]),
              max_rounds=toolkit.ROUNDS, answer_form=form)
    plain = {k: v for k, v in body.items() if k not in ("messages", "response_format")}
    last: List[Any] = [0, {}]

    class Failed(Exception):
        pass

    def ask(extra: Dict[str, Any]) -> Dict[str, Any]:
        last[0], last[1] = send({**plain, "max_tokens": 600, **extra})
        message = ((last[1].get("choices") or [{}])[0] or {}).get("message") if last[0] == 200 else None
        if not message:
            raise Failed()
        if lenient and extra.get("tools") and not message.get("tool_calls"):    # toolread.py, as in runner.py
            from ai_serve_benchmark import toolread
            found, rest = toolread.find(message.get("content"), [t["function"]["name"] for t in extra["tools"]])
            if found:
                message = {**message, "content": rest or None, "tool_calls": toolread.as_tool_calls(found)}
        return message
    try:
        played = episode.play(
            it, lambda messages, tools_: ask({"messages": messages, "tools": tools_, "tool_choice": "auto"}),
            lambda messages: ask({"messages": messages + [{"role": "user", "content": form}],
                                  "max_tokens": body["max_tokens"],
                                  "response_format": body["response_format"]}))
    except Failed:
        return last[0], last[1], []
    return last[0], last[1], played["calls"]


def place_hits(result: Dict[str, Any]) -> Dict[str, Tuple[int, int]]:
    """In the setting with all three notes: how often the note at each place was right, (hits, runs)."""
    attempts = (result.get("settings") or {}).get("all", {}).get("attempts") or []
    return {p: (sum(bool(a.get("hits", {}).get(p)) for a in attempts), len(attempts)) for p in PLACES}


def load(folder: Path, tools: bool = False) -> List[Dict[str, Any]]:
    """Needle files of a results folder (its `needle` subfolder), the newest per model -- those asked without a
    search, or with `tools` those asked with one."""
    newest: Dict[Any, Dict[str, Any]] = {}
    for p in sorted(Path(folder).glob("needle/needle-*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if d.get("kind") == "needle" and bool(d.get("tools")) == tools:
            newest[d.get("model")] = d
    return list(newest.values())


def words() -> Dict[str, str]:
    return {"start": "the row stands at the start", "middle": "the row stands in the middle",
            "end": "the row stands at the end", "all": "three rows, one at each place, all three asked"}
