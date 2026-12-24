"""An item: one short task whose answer is structured by nature. The model answers in JSON (the item's schema); each
expected field is compared exactly. No prose is judged, no pattern is matched against free text.

Comparison rules, all of them: strings ignore case and whitespace; numbers allow half a cent (and are never strings
or booleans); null, true and false exactly; lists without order; objects by the expected keys. In an answer, a
line of a list whose numbers are all 0 counts as no line (without_lines_of_nothing)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

MISSING = "<missing>"


@dataclass
class Item:
    id: str                 # "<dimension>/<name>"
    dimension: str
    title: str
    system: str
    user: str
    schema: Dict[str, Any]
    expected: Dict[str, Any]
    # --- an episode with tools (episode.py): the state of the simulated system afterwards is compared with
    # `expected`; `schema` is unused. `reference` is a solution for the tests, never sent to a model.
    tools: Optional[List[Dict[str, Any]]] = None
    new_world: Optional[Callable[[], Any]] = None
    reference: Any = None
    other_order: Optional[str] = None
    # --- pictures to read: (media type, bytes) pairs, sent in front of the question
    images: Optional[List[Any]] = None
    # --- code to run: test calls ({"call": "fn(1)", "expect": 2}) for the browser sandbox (sandbox.py)
    tests: Optional[List[Dict[str, Any]]] = None
    level: int = 0                 # 1 easy .. 4 very hard, set by the dimension's LEVELS
    # --- a task whose content changes from run to run (a ladder: the same kind of task, another case each run):
    # variants(seed) gives the item of that run; this item itself is the one of run 1
    variants: Optional[Callable[[int], "Item"]] = None
    # --- an answer that is not compared field by field but by what it does: derive(answer) gives the facts that
    # are compared with `expected` (e.g. what is still readable after the answer's redactions were applied)
    derive: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None
    # --- a hand-written case (cases.py): asked `runs` times as it stands; `told`: its system prompt is complete,
    # the fields of the answer are explained in it by hand; `why` says what the case is there to test
    runs: Optional[int] = None
    told: bool = False
    why: str = ""
    meta: Optional[Dict[str, Any]] = None        # about the case; never sent to a model, never scored
    max_rounds: Optional[int] = None             # an episode: how many requests it may take (default: episode.py)
    answer_in_turn: bool = False                 # an episode with a schema: an answer the model already gave in that
                                                 # form, or one its tools hold (world.answer()), is taken without a
                                                 # further request
    answer_form: str = ""                        # an episode with a schema: the form of the answer, left out of the
                                                 # system prompt while the model works and sent with the closing
                                                 # question (toolkit.split_form)


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def same(expected: Any, got: Any) -> bool:
    if expected is None or isinstance(expected, bool):
        return got is expected
    if _is_number(expected):
        return _is_number(got) and abs(expected - got) < 0.005
    if isinstance(expected, str):
        # quotation marks around the whole text are not part of it ("Alles Gute" copied with its „…“)
        squeeze = lambda s: re.sub(r"\s+", "", s.strip().strip(QUOTES)).casefold()   # noqa: E731
        return isinstance(got, str) and squeeze(expected) == squeeze(got)
    if isinstance(expected, list):
        if not isinstance(got, list) or len(got) != len(expected):
            return False
        return _pair_up(expected, list(got))
    if isinstance(expected, dict):
        return isinstance(got, dict) and all(k in got and same(v, got[k]) for k, v in expected.items())
    return False


QUOTES = "\"'„“”‚‘’«»"


def _pair_up(expected: List[Any], left: List[Any]) -> bool:
    """Every expected element finds its own partner; tries other partners when the first fit blocks a later one."""
    if not expected:
        return True
    for i, g in enumerate(left):
        if same(expected[0], g) and _pair_up(expected[1:], left[:i] + left[i + 1:]):
            return True
    return False


def parse(raw: Optional[str]) -> Optional[Dict[str, Any]]:
    """The JSON object of an answer; a Markdown code fence around it is tolerated, anything else is not."""
    text = (raw or "").strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1)
    try:
        val = json.loads(text)
    except ValueError:
        return None
    return val if isinstance(val, dict) else None


def check(item: Item, raw: Optional[str]) -> Dict[str, Any]:
    answer = parse(raw)
    if answer is None:
        return {"passed": False, "invalid_json": True, "fields": []}
    problem = schema_error(item.schema, answer)
    if item.derive:
        if problem:                  # what the answer does can only be worked out from an answer of the right form
            return {"passed": False, "invalid_json": False, "fields": [], "schema_error": problem}
        answer = item.derive(answer)
    fields = [{"field": k, "ok": k in answer and same(v, without_lines_of_nothing(v, answer[k])), "expected": v,
               "got": answer.get(k, MISSING)} for k, v in item.expected.items()]
    return {"passed": all(f["ok"] for f in fields), "invalid_json": False, "fields": fields,
            "schema_error": problem}


QUANTITY_KEYS = ("quantity", "menge", "stueck")     # how many of a line, in the cases' answers (en / de)


def _nothing(line: Any) -> bool:
    """A line of nothing: its quantity is 0 ("blueberry, 16 cm, 0") -- or, without a quantity, all its numbers are."""
    if not isinstance(line, dict):
        return False
    qty = [line[k] for k in QUANTITY_KEYS if k in line]
    if qty:
        return all(_is_number(v) and v == 0 for v in qty)
    nums = [v for v in line.values() if _is_number(v)]
    return bool(nums) and all(v == 0 for v in nums)


def without_lines_of_nothing(expected: Any, got: Any) -> Any:
    """An answer's list without the lines whose numbers are all 0 ("classic: 0" -- the same as no line), unless the
    case expects that line (owner 2026-12-24). Answers only: check_observed compares a system's records exactly."""
    if not (isinstance(expected, list) and isinstance(got, list)):
        return got
    return [g for g in got if not _nothing(g) or any(same(e, g) for e in expected)]


def check_observed(item: Item, observed: Dict[str, Any]) -> Dict[str, Any]:
    """An episode's result: every expected part of the system's state, compared exactly."""
    fields = [{"field": k, "ok": k in observed and same(v, observed[k]), "expected": v,
               "got": observed.get(k, MISSING)} for k, v in item.expected.items()]
    return {"passed": all(f["ok"] for f in fields), "invalid_json": False, "fields": fields}


_TYPES = {"string": lambda v: isinstance(v, str),
          # JSON Schema counts 3.0 as an integer
          "integer": lambda v: (isinstance(v, int) and not isinstance(v, bool)) or (isinstance(v, float)
                                                                                     and v.is_integer()),
          "number": _is_number, "boolean": lambda v: isinstance(v, bool), "null": lambda v: v is None,
          "array": lambda v: isinstance(v, list), "object": lambda v: isinstance(v, dict)}


def schema_error(schema: Dict[str, Any], value: Any, path: str = "") -> Optional[str]:
    """What breaks the schema (the subset the items use: type, enum, properties, required, items,
    additionalProperties: false), or None."""
    types = schema.get("type")
    if types is not None:
        allowed: List[str] = [types] if isinstance(types, str) else list(types)
        if not any(_TYPES[t](value) for t in allowed):
            return f"{path or 'value'} must be {' or '.join(allowed)}"
    if "enum" in schema and value not in schema["enum"]:
        return f"{path or 'value'} must be one of {schema['enum']}"
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for k in schema.get("required", []):
            if k not in value:
                return f"{path}{k} is required"
        for k, v in value.items():
            if k in props:
                err = schema_error(props[k], v, f"{path}{k}")
                if err:
                    return err
            elif schema.get("additionalProperties") is False:
                return f"{path}{k} is not a field of the schema"
    if isinstance(value, list) and "items" in schema:
        for i, v in enumerate(value):
            err = schema_error(schema["items"], v, f"{path}[{i}].")
            if err:
                return err
    return None


def system_text(item: "Item", style: str = "describe") -> str:
    """The system prompt as it is sent: with every field of the answer explained. A server uses the schema of
    `response_format` only to restrict what can be generated -- llama.cpp does not show it to the model (its
    grammars/README says so), and what other servers do is not known. So field names, allowed values, formats
    such as "YYYY-MM-DD" and a few words on what each field holds stand in the prompt, the same for every server
    (fields.py). Style "examples" adds an example answer with invented values."""
    if not item.schema or item.told:
        return item.system
    from ai_serve_benchmark import fields
    return item.system + "\n\n" + fields.prompt_part(item.dimension, item.schema, style)


def shown(item: "Item", style: str = "describe") -> Dict[str, Any]:
    """What a result file keeps of an item, so that every answer can be read next to the prompt it answered:
    the texts, the schema or tools, the pictures, and what was expected."""
    import base64
    out: Dict[str, Any] = {"system": system_text(item, style), "user": item.user, "expected": item.expected}
    if item.answer_form:
        out["answer_form"] = item.answer_form
    if item.tools:
        out["tools"] = item.tools
        if not item.schema:         # with a schema the tools only help on the way; the answer is what is scored
            out["reference"] = [{"name": n, "args": a} for n, a in (item.reference or [])]
    if item.schema:
        out["schema"] = item.schema
    if item.tests:
        out["tests"] = item.tests
        out["reference"] = item.reference
    if item.images:
        out["images"] = [{"mime": kind, "b64": base64.b64encode(data).decode()} for kind, data in item.images]
    return out


def levelled(items: List["Item"], levels: Dict[str, int]) -> List["Item"]:
    """The tasks a dimension runs: those named in `levels`, each with its level, easiest first."""
    by_name = {it.id.split("/", 1)[1]: it for it in items}
    missing = [name for name in levels if name not in by_name]
    if missing and items:            # (no items at all: the dimension can't be built here, e.g. no Pillow)
        raise KeyError(f"no such task: {', '.join(missing)}")
    out = []
    for name, level in sorted(levels.items(), key=lambda kv: kv[1]):
        if name in by_name:
            by_name[name].level = level
            out.append(by_name[name])
    return out


def for_run(item: "Item", seed: int) -> "Item":
    """The item as run `seed` gets it: its own variant when the task draws another case per run."""
    return item.variants(seed) if item.variants else item


def ladder(dimension: str, steps: List[str], depths: List[int], make: Callable[[int, int], "Item"]) -> List["Item"]:
    """One task on a few levels (owner, 2026-12-04: a quick benchmark -- few tasks, clearly different in
    difficulty, the same kind of task on every level). `make(seed, depth)` builds the item of run `seed`; a depth
    keeps everything of the depths below it and adds something around the same case, so run k expects the same
    answer on every level. The levels are the chosen `depths`, named by `steps`."""
    items = []
    for level, (step, depth) in enumerate(zip(steps, depths), start=1):
        def variant(seed: int, level: int = level, step: str = step, depth: int = depth) -> "Item":
            it = make(seed, depth)
            it.id, it.dimension, it.title, it.level = f"{dimension}/stufe_{level}", dimension, f"Stufe {level} – {step}", level
            return it
        first = variant(1)
        first.variants = variant
        items.append(first)
    return items
