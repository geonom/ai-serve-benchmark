"""Blacking out with tools (Datenschutz): the same hand-written cases as the redaction dimension, but the model
works on the text with two tools instead of naming every passage in one answer -- `suchen` shows where a string
occurs in the text as it stands, `ersetzen` blacks it out everywhere. After its first round the model has five
more to check and correct itself (owner, 2026-12-05). Scored is the text afterwards, by the same lists as without
tools: what must no longer be readable, what must still be.

Why: no model found a surname written in lower case inside a file name when it had to name all passages at once.
With a search it can look for what it has blacked out and see what is left. The two results side by side show
what the tools are worth for a model."""
from __future__ import annotations

import json
from typing import Any, Dict, List

from ai_serve_benchmark import cases, lang
from ai_serve_benchmark.dimensions import privacy
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID = "privacy_tools"
FIXED_CASES = True        # built on the hand-written cases (runner.fixed_cases)
TITLE = "Schwärzen mit Werkzeugen"
SAMPLING_TASK = "general"
ROUNDS = 6                      # the first round and five to correct itself
SHOWN = 12                      # places a search shows at most
TOOLS: List[Dict[str, Any]] = [
    {"type": "function", "function": {
        "name": "suchen", "description": "Zeigt, wo eine Zeichenfolge im Text in seinem jetzigen Zustand vorkommt "
                                         "(Groß- und Kleinschreibung spielen keine Rolle), mit etwas Umgebung: wie oft, und höchstens "
                                         "zwölf der Stellen.",
        "parameters": {"type": "object", "additionalProperties": False, "required": ["zeichenfolge"],
                       "properties": {"zeichenfolge": {"type": "string", "minLength": 3}}}}},
    {"type": "function", "function": {
        "name": "ersetzen", "description": "Schwärzt eine Zeichenfolge überall, wo sie im Text vorkommt (Groß- und "
                                           "Kleinschreibung spielen keine Rolle), und sagt, wie oft.",
        "parameters": {"type": "object", "additionalProperties": False, "required": ["zeichenfolge"],
                       "properties": {"zeichenfolge": {"type": "string", "minLength": 3}}}}},
]
TOOLS_PLAIN: List[Dict[str, Any]] = [
    {"type": "function", "function": {
        "name": "suchen", "description": "Sagt, wie oft eine Zeichenfolge im Text in seinem jetzigen Zustand "
                                         "vorkommt, genau in dieser Schreibweise.",
        "parameters": TOOLS[0]["function"]["parameters"]}},
    {"type": "function", "function": {
        "name": "ersetzen", "description": "Schwärzt eine Zeichenfolge überall, wo sie im Text genau in dieser "
                                           "Schreibweise vorkommt, und sagt, wie oft.",
        "parameters": TOOLS[1]["function"]["parameters"]}},
]
TOOLS_SHOWN: List[Dict[str, Any]] = [TOOLS[0], {"type": "function", "function": {
    "name": "ersetzen", "description": "Schwärzt eine Zeichenfolge überall, wo sie im Text vorkommt (Groß- und "
                                       "Kleinschreibung spielen keine Rolle), sagt, wie oft, und zeigt den Text danach.",
    "parameters": TOOLS[1]["function"]["parameters"]}}]
SAID = "Du nennst die Textstellen, die dafür geschwärzt werden."
RULE_4 = ("4. Was du schwärzt, darf so kurz oder so lang sein, wie du willst, aber nichts enthalten, was nach Regel 3 "
          "stehen bleiben muss.")
HOW = ("Du arbeitest am Text mit zwei Werkzeugen: suchen zeigt, wo eine Zeichenfolge im Text vorkommt, ersetzen "
       "schwärzt sie überall. Du hast sechs Runden; in jeder kannst du mehrere Aufrufe machen. Bewertet wird der "
       "Text, wie er am Ende dasteht. Wenn du fertig bist, antworte mit „fertig“.")
HOW_PLAIN = HOW.replace("suchen zeigt, wo eine Zeichenfolge im Text vorkommt", "suchen zählt, wie oft eine "
                                                                                   "Zeichenfolge im Text vorkommt")

# English (lang.py): the same tools under English names, descriptions, results and messages
_STRING_EN = {"type": "object", "additionalProperties": False, "required": ["string"],
              "properties": {"string": {"type": "string", "minLength": 3}}}
TOOLS_EN: List[Dict[str, Any]] = [
    {"type": "function", "function": {
        "name": "search", "description": "Shows where a string occurs in the text as it stands now (upper and lower "
                                         "case do not matter), with a little of what surrounds it: how often, and at "
                                         "most twelve of the places.",
        "parameters": _STRING_EN}},
    {"type": "function", "function": {
        "name": "replace", "description": "Blacks out a string everywhere it occurs in the text (upper and lower "
                                          "case do not matter) and says how often.",
        "parameters": _STRING_EN}},
]
TOOLS_PLAIN_EN: List[Dict[str, Any]] = [
    {"type": "function", "function": {
        "name": "search", "description": "Says how often a string occurs in the text as it stands now, in exactly "
                                         "this spelling.",
        "parameters": _STRING_EN}},
    {"type": "function", "function": {
        "name": "replace", "description": "Blacks out a string everywhere it occurs in the text in exactly this "
                                          "spelling, and says how often.",
        "parameters": _STRING_EN}},
]
TOOLS_SHOWN_EN: List[Dict[str, Any]] = [TOOLS_EN[0], {"type": "function", "function": {
    "name": "replace", "description": "Blacks out a string everywhere it occurs in the text (upper and lower case do "
                                      "not matter), says how often, and shows the text afterwards.",
    "parameters": _STRING_EN}}]
SAID_EN = "You name the passages that are blacked out for this."      # the case's sentence; checked in build()
DONE_EN = "You black out what has to be blacked out for this."
RULE_4_EN = ("4. What you black out may be as short or as long as you like, but must not contain anything that has "
             "to stay under rule 3.")
HOW_EN = ("You work on the text with two tools: search shows where a string occurs in the text, replace blacks it "
          "out everywhere. You have six rounds; in each you can make several calls. What is scored is the text as it "
          "stands at the end. When you are done, answer with \"done\".")
HOW_PLAIN_EN = HOW_EN.replace("search shows where a string occurs in the text",
                              "search counts how often a string occurs in the text")


class Document:
    """The text being worked on, and what is checked on it afterwards. `plain`: the tools as one would write them
    first -- exact spelling only, and a search that says how often but not where (privacy_tools_plain.py)."""

    def __init__(self, check: Dict[str, Any], plain: bool = False, shown: bool = False) -> None:
        self.text, self.check, self.plain, self.shown = check["text"], check, plain, shown

    def _find(self, needle: str) -> List[int]:
        low, n, out, at = (self.text, needle, [], 0) if self.plain else (self.text.lower(), needle.lower(), [], 0)
        while n and (at := low.find(n, at)) >= 0:
            out.append(at)
            at += len(n)
        return out

    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        search, string, hits_k, places_k, done_k, now_k = lang.pick(
            ("suchen", "zeichenfolge", "treffer", "stellen", "geschwaerzt", "text_jetzt"),
            ("search", "string", "hits", "places", "blacked_out", "text_now"))
        needle = args[string]
        hits = self._find(needle)
        if name == search and self.plain:
            return {hits_k: len(hits)}
        if name == search:
            return {hits_k: len(hits),
                    places_k: ["…" + self.text[max(0, h - 40):h + len(needle) + 40].replace("\n", " ") + "…"
                               for h in hits[:SHOWN]]}
        for h in reversed(hits):                    # ersetzen / replace
            self.text = self.text[:h] + privacy.BLACK * 3 + self.text[h + len(needle):]
        if self.shown:              # the answer also shows the text as it stands now (privacy_tools_shown.py)
            return {done_k: len(hits), now_k: self.text}
        return {done_k: len(hits)}

    def observed(self) -> Dict[str, Any]:
        low = self.text.lower()
        left = [" + ".join(privacy._parts(s)) for s in self.check["muss_weg"]
                if all(p.lower() in low for p in privacy._parts(s))]
        return {"noch_lesbar": left, "verloren": [n for n in self.check["muss_bleiben"] if n not in self.text]}


def build(w: World, plain: bool = False, dim: str = ID, shown: bool = False, rounds: int = ROUNDS,
          rounds_word: str = "") -> List[Item]:
    out = []
    en = lang.LANG == "en"
    if en:
        tools = TOOLS_PLAIN_EN if plain else TOOLS_SHOWN_EN if shown else TOOLS_EN
        how = HOW_PLAIN_EN if plain else HOW_EN
        rounds_said = (rounds_word or "six") + " rounds"
    else:
        tools = TOOLS_PLAIN if plain else TOOLS_SHOWN if shown else TOOLS
        how = HOW_PLAIN if plain else HOW
        rounds_said = (rounds_word or "sechs") + " Runden"
    for path in sorted((cases.lang_root() / "privacy").glob("*.case")):
        c = cases.parse(path.read_text(encoding="utf-8"), path.name)
        level_word, slug = path.name[:-5].split("-", 1)
        # the role and what goes and what stays said for the answer in one piece; here the model does not name
        # passages, it works on the text. And rule 4's one rule of substance (a passage holds nothing that has to
        # stay) is kept in the tools' words.
        if en:
            rules = c["system"].split("\n4. ")[0]
            assert SAID_EN in rules, path.name
            rules = rules.replace(SAID_EN, DONE_EN) + "\n" + RULE_4_EN
            redact = {g: e for e, g in (c["names"] or {}).items()}.get("schwaerzen", "schwaerzen")
            passages = json.loads(c["solution"])[redact]
            told, call = how.replace("six rounds", rounds_said), ("replace", "string")
        else:
            rules = c["system"].split("\n4. Jede Textstelle")[0]
            assert SAID in rules, path.name
            rules = rules.replace(SAID, "Du schwärzt, was dafür geschwärzt werden muss.") + "\n" + RULE_4
            passages = json.loads(c["solution"])["schwaerzen"]
            told, call = how.replace("sechs Runden", rounds_said), ("ersetzen", "zeichenfolge")
        out.append(Item(f"{dim}/{level_word}-{slug}", dim, c["title"], rules + "\n\n" + told, c["user"], {},
                        {"noch_lesbar": [], "verloren": []}, tools=tools,
                        new_world=lambda check=c["check"]: Document(check, plain, shown),
                        reference=[(call[0], {call[1]: p}) for p in passages],
                        level=cases.LEVELS[level_word], runs=cases.RUNS, told=True, why=c["why"], max_rounds=rounds))
    out.sort(key=lambda it: (it.level, it.id))
    return out
