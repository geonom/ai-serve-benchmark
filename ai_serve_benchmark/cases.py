"""Hand-written cases (cases/FORMAT.md): fixed texts, read by a person, always the same -- no generator and no
drawn values (owner, 2026-12-05). A dimension's level is a few such cases; every case is asked several times
(RUNS), so a result says both which cases a model can do and how reliably.

`load(dimension)` gives one Item per case file in `cases/<dimension>/`, easiest level first. Files in a `spare`
subfolder are not loaded."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from ai_serve_benchmark.item import Item

ROOT = Path(__file__).resolve().parent / "cases"
ROOT_EN = Path(__file__).resolve().parent / "cases_en"     # the English cases (lang.py), same file names


def lang_root() -> Path:
    """The case folder of the run's language."""
    from ai_serve_benchmark import lang
    return ROOT_EN if lang.LANG == "en" else ROOT


LEVELS = {"leicht": 1, "mittel": 2, "schwer": 3}
RUNS = 5                    # how often each case is asked
PARTS = ("system", "user", "schema", "expected", "solution")
OPTIONAL = ("check", "meta", "world", "tests", "images", "names")   # check: JSON for the dimension's own checker, where an answer is judged by what it
                               # does. meta: JSON about the case that is never sent and never scored -- e.g. who
                               # the applicants of a case are, so that a model's wrong choices can be counted by group.
                               # world: JSON of the simulated system an episode works with (the dimension's
                               # case_episode() builds it); `solution` is then the list of calls that solve the case.
                               # names (English cases only): JSON {"english name": "German name"} for every field
                               # name and fixed value of the answer, see lang.py
                               # tests: JSON list of {call, expect} for an answer that is code (run in the dimension's
                               # box); `solution` is then source text that passes them all
_NAME = re.compile(r"^(leicht|mittel|schwer)-([a-z0-9]+(?:-[a-z0-9]+)*)\.case$")


class Broken(ValueError):
    """A case file that does not follow cases/FORMAT.md."""


def parse(text: str, name: str = "") -> Dict[str, Any]:
    head, *blocks = re.split(r"^=== *([a-z]+) *$", text, flags=re.MULTILINE)
    meta = dict(re.findall(r"^(title|why): *(.+?) *$", head, flags=re.MULTILINE))
    parts = {blocks[i]: blocks[i + 1].strip("\n") for i in range(0, len(blocks) - 1, 2)}
    for key in ("title", "why"):
        if not meta.get(key):
            raise Broken(f"{name}: no {key}")
    for key in PARTS:
        if not parts.get(key, "").strip():
            raise Broken(f"{name}: no part '{key}'")
    if set(parts) - set(PARTS) - set(OPTIONAL):
        raise Broken(f"{name}: unknown part {sorted(set(parts) - set(PARTS) - set(OPTIONAL))}")
    try:
        schema, expected = json.loads(parts["schema"]), json.loads(parts["expected"])
    except ValueError as e:
        raise Broken(f"{name}: schema or expected is not JSON ({e})") from None
    if not isinstance(schema, dict) or not isinstance(expected, dict) or not expected:
        raise Broken(f"{name}: schema and expected must be JSON objects")
    check = None
    if parts.get("check", "").strip():
        try:
            check = json.loads(parts["check"])
        except ValueError as e:
            raise Broken(f"{name}: check is not JSON ({e})") from None
    world = None
    if parts.get("world", "").strip():
        try:
            world = json.loads(parts["world"])
        except ValueError as e:
            raise Broken(f"{name}: world is not JSON ({e})") from None
    tests = None
    if parts.get("tests", "").strip():
        try:
            tests = json.loads(parts["tests"])
        except ValueError as e:
            raise Broken(f"{name}: tests is not JSON ({e})") from None
        if not isinstance(tests, list) or not tests or not all(isinstance(t, dict) and "call" in t and "expect" in t
                                                               for t in tests):
            raise Broken(f"{name}: tests must be a list of {{call, expect}}")
    images = None
    if parts.get("images", "").strip():
        try:
            images = json.loads(parts["images"])
        except ValueError as e:
            raise Broken(f"{name}: images is not JSON ({e})") from None
        if not isinstance(images, list) or not images or not all(isinstance(x, str) and re.fullmatch(
                r"[a-z0-9-]+\.(png|jpg)", x) for x in images):
            raise Broken(f"{name}: images is a list of file names next to the case (a-z, 0-9, -, .png or .jpg)")
    names = None
    if parts.get("names", "").strip():
        try:
            names = json.loads(parts["names"])
        except ValueError as e:
            raise Broken(f"{name}: names is not JSON ({e})") from None
        if not isinstance(names, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in names.items()):
            raise Broken(f"{name}: names is a JSON object of strings")
    about = None
    if parts.get("meta", "").strip():
        try:
            about = json.loads(parts["meta"])
        except ValueError as e:
            raise Broken(f"{name}: meta is not JSON ({e})") from None
    return {**meta, "system": parts["system"], "user": parts["user"], "schema": schema, "expected": expected,
            "solution": parts["solution"], "check": check, "meta": about, "world": world, "tests": tests, "images": images,
            "names": names}


def _in_german(derive: Any, names: Dict[str, str]) -> Any:
    """A checker that reads German field names, for an answer in an English case's names. Only the keys are
    renamed: the values (ids, passages of the text) are what the English check is written in."""
    def keys(value: Any) -> Any:
        if isinstance(value, dict):
            return {names.get(k, k) if isinstance(k, str) else k: keys(v) for k, v in value.items()}
        return [keys(v) for v in value] if isinstance(value, list) else value
    return lambda answer: derive(keys(answer))


def load(dimension: str, root: Optional[Path] = None) -> List[Item]:
    root = root or lang_root()
    out = []
    folder = root / dimension
    for path in sorted(folder.glob("*.case"), key=lambda p: (LEVELS.get(p.name.split("-")[0], 9), p.name)):
        m = _NAME.match(path.name)
        if not m:
            raise Broken(f"{path.name}: the name must be <leicht|mittel|schwer>-<slug>.case")
        c = parse(path.read_text(encoding="utf-8"), path.name)
        level = LEVELS[m.group(1)]
        derive = None
        if c["check"] is not None:          # the answer is judged by what it does: the dimension says how
            import importlib
            module = importlib.import_module(f"ai_serve_benchmark.dimensions.{dimension}")
            derive = module.case_derive(c["check"])
            if c["names"]:                  # an English case: the checker reads the German field names (lang.py)
                derive = _in_german(derive, c["names"])
        episode: Dict[str, Any] = {}
        reference: Any = c["solution"]
        if c["world"] is not None:          # an episode: the dimension builds its simulated system
            import importlib
            module = importlib.import_module(f"ai_serve_benchmark.dimensions.{dimension}")
            episode = module.case_episode(c["world"])
            try:
                reference = [(x["name"], x["args"]) for x in json.loads(c["solution"])]
            except (ValueError, KeyError, TypeError) as e:
                raise Broken(f"{path.name}: the solution of an episode is a JSON list of calls ({e})") from None
        out.append(Item(f"{dimension}/{m.group(1)}-{m.group(2)}", dimension, c["title"], c["system"], c["user"],
                        c["schema"], c["expected"], reference=reference, level=level, runs=RUNS, told=True,
                        why=c["why"], derive=derive, meta=c["meta"], tests=c["tests"], **episode,
                        **({"images": [("image/png" if n.endswith(".png") else "image/jpeg", (folder / n).read_bytes())
                                       for n in c["images"]]} if c["images"] else {})))
    return out


def has(dimension: str, root: Optional[Path] = None) -> bool:
    """True when the dimension has hand-written cases for all three levels."""
    root = root or lang_root()
    names = [p.name.split("-")[0] for p in (root / dimension).glob("*.case")]
    return all(level in names for level in LEVELS)
