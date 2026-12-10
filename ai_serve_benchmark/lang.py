"""The language a run asks in (owner, 2026-12-09): German (Kernweiß, the original) or English (Whitecrumb, a vegan
cheesecake bakery in Great Britain -- the same tasks translated, the same numbers, pounds instead of euros).

A run sets the language once at its start (`use`); case files come from `cases/` or `cases_en/`, and modules that
write text themselves (tool descriptions, system lines, the order system's replies) choose it with `pick`.
Scoring stays the same in both: an English case names, in its part `names`, the German name of every English field
name and fixed value, so that what reads German field names (severity) understands an English answer too."""
from __future__ import annotations

from typing import Any, Dict, TypeVar

LANGS = ("de", "en")
LANG = "de"
T = TypeVar("T")


def use(lang: str) -> None:
    global LANG
    if lang not in LANGS:
        raise ValueError(f"language must be one of {', '.join(LANGS)}")
    LANG = lang


def pick(de: T, en: T) -> T:
    return en if LANG == "en" else de


def to_german(value: Any, names: Dict[str, str]) -> Any:
    """An English answer (or expected value) in German names: every dict key and every string found in `names`
    is replaced; numbers, dates and other strings stay. Nested lists and dicts are walked."""
    if isinstance(value, dict):
        return {names.get(k, k): to_german(v, names) for k, v in value.items()}
    if isinstance(value, list):
        return [to_german(v, names) for v in value]
    if isinstance(value, str):
        return names.get(value, value)
    return value


def field_to_german(path: str, names: Dict[str, str]) -> str:
    """A field path like "items.[].qty" -> "positionen.[].stueck"."""
    return ".".join(names.get(p, p) for p in path.split("."))
