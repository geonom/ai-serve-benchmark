"""The English cases (cases_en/, lang.py): each is the translation of the German case of the same file name -- the
same task, the same numbers -- and its answer means the same: the English expected answer, read through the case's
`names`, is exactly the German one. A dimension may still be missing (it is then skipped in an English run), but a
file that is there must hold."""
import json
import re

import pytest

from ai_serve_benchmark import cases, lang

EN = sorted(cases.ROOT_EN.glob("*/*.case")) if cases.ROOT_EN.is_dir() else []
GERMAN_LETTERS = re.compile(r"[äöüÄÖÜß€]")


def _pair(path):
    en = cases.parse(path.read_text(encoding="utf-8"), path.name)
    twin = cases.ROOT / path.parent.name / path.name
    assert twin.is_file(), f"{path.parent.name}/{path.name}: no German case of that name"
    return en, cases.parse(twin.read_text(encoding="utf-8"), twin.name)


@pytest.mark.parametrize("path", EN, ids=[f"{p.parent.name}/{p.stem}" for p in EN])
def test_an_english_case_is_its_german_twin_translated(path):
    en, de = _pair(path)
    where = f"{path.parent.name}/{path.name}"
    for part in ("title", "why", "system", "user", "schema"):
        text = en[part] if isinstance(en[part], str) else json.dumps(en[part], ensure_ascii=False)
        assert not GERMAN_LETTERS.search(text), f"{where}: German letters or a euro sign in '{part}'"
    names = en.get("names") or {}
    if en["check"] is None and en["tests"] is None:
        # the answer is compared field by field: in German names it must be exactly the German answer
        assert lang.to_german(en["expected"], names) == de["expected"], f"{where}: expected differs from the German"
    else:
        # judged by what the answer does: the checker's verdict is language-free and must be the same
        assert en["expected"] == de["expected"], f"{where}: the checker's expected verdict differs from the German"
    assert bool(en["images"]) == bool(de["images"]), f"{where}: pictures in one language only"
    for name in en["images"] or []:
        assert (path.parent / name).is_file(), f"{where}: picture {name} is missing"
    assert (en["world"] is None) == (de["world"] is None) and (en["tests"] is None) == (de["tests"] is None)


@pytest.mark.parametrize("path", EN, ids=[f"{p.parent.name}/{p.stem}" for p in EN])
def test_an_english_case_loads_as_an_item(path, monkeypatch):
    lang.use("en")
    try:
        items = cases.load(path.parent.name)
        assert any(it.id.endswith("/" + path.stem) for it in items)
    finally:
        lang.use("de")


def test_names_turn_an_english_answer_into_german_names():
    names = {"items": "positionen", "qty": "stueck", "lemon_poppy": "zitrone_mohn"}
    assert lang.to_german({"items": [{"qty": 3, "flavour": "lemon_poppy"}], "x": "2027-05-24"}, names) == \
        {"positionen": [{"stueck": 3, "flavour": "zitrone_mohn"}], "x": "2027-05-24"}
    assert lang.field_to_german("items.[].qty", names) == "positionen.[].stueck"
