"""General tools a model can be given beside a task: a calculator, a search in a text, a plan checker.

Rule (owner, 2026-12-05): a tool helps the class of tasks, not the one test. None of these knows anything about a
case -- no names, no conditions, no expected value. They get only what the model hands them (and, for the search,
the text the model was given anyway) and would work the same for another firm, another date, another task of the
kind. What a tool cannot do stays the model's work: setting up the calculation, choosing what to search for,
turning a request's wording into conditions.

Each is a "world" for episode.play(): call(name, args) -> result, observed() -> {} (nothing is scored here; the
model's answer is).

Language (lang.py): the German texts below are the original and stay as they are; an English run (lang.LANG "en")
gets the *_EN twins -- tool names, descriptions, parameters, messages and result keys -- through the functions that
pick at build or call time (how_work(), calc_tools(), ...). Inside, the tools work on the German names, so what
they compute and what scores stays the same in both languages."""
from __future__ import annotations

import ast
import decimal
import math
import operator
import re
from typing import Any, Dict, List, Optional, Tuple

from ai_serve_benchmark import lang

ROUNDS = 6                  # the first round and five more
HOW_FAST = ("Du kannst {tools} benutzen, in höchstens sechs Runden mit beliebig vielen Aufrufen je Runde. Wenn du "
            "fertig bist, antworte direkt in der verlangten Form{hand_in}.")
# the tools beside a task whose answer form only comes with the closing question (split_form): nothing in the
# working prompt asks for the answer yet, so a model is not pulled into answering at once (owner, 2026-12-06)
HOW_WORK = ("Du kannst {tools} benutzen, in höchstens sechs Runden mit beliebig vielen Aufrufen je Runde. Danach "
            "bekommst du die Form, in der du antwortest.")
FORM_START = "Antworte nur mit dem JSON-Objekt."
HOW_FAST_EN = ("You can use {tools}, in at most six rounds with any number of calls per round. When you are done, "
               "answer directly in the required form{hand_in}.")
HOW_WORK_EN = ("You can use {tools}, in at most six rounds with any number of calls per round. After that you get "
               "the form in which you answer.")
FORM_START_EN = "Answer only with the JSON object."


def form_start() -> str:
    return lang.pick(FORM_START, FORM_START_EN)


def how_fast() -> str:
    return lang.pick(HOW_FAST, HOW_FAST_EN)


def how_work() -> str:
    return lang.pick(HOW_WORK, HOW_WORK_EN)


def split_form(system: str) -> Tuple[str, str]:
    """A hand-written case's system prompt -> (what the model works with, the answer's form). The form is the
    case's own text from "Antworte nur mit dem JSON-Objekt." (English: "Answer only with the JSON object.") on,
    unchanged."""
    at = system.index("\n\n" + form_start())
    return system[:at].rstrip(), system[at:].strip()


HOW = ("Bevor du antwortest, kannst du {tools} benutzen, in höchstens sechs Runden mit beliebig vielen Aufrufen "
       "je Runde. Danach gibst du die Antwort.")
HOW_EN = ("Before you answer, you can use {tools}, in at most six rounds with any number of calls per round. After "
          "that you give the answer.")


def how() -> str:
    return lang.pick(HOW, HOW_EN)


def _fn(name: str, description: str, properties: Dict[str, Any], required: List[str]) -> Dict[str, Any]:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "additionalProperties": False, "required": required, "properties": properties}}}


# --- calculator ----------------------------------------------------------------------------------------------------

CALC_TOOLS = [_fn("rechnen", "Wertet einen Rechenausdruck aus: Zahlen mit Dezimalpunkt, + - * / , Klammern, ** "
                             "(hoch), // (ganzzahlig teilen), % (Rest) und die Funktionen aufrunden(x), abrunden(x), "
                             "runden(x, stellen), min(...), max(...), abs(x).",
                  {"ausdruck": {"type": "string"}}, ["ausdruck"])]
CALC_TOOLS_EN = [_fn("calculate", "Evaluates an arithmetic expression: numbers with a decimal point, + - * / , "
                                  "brackets, ** (power), // (whole-number division), % (remainder) and the functions "
                                  "round_up(x), round_down(x), round(x, places), min(...), max(...), abs(x).",
                     {"expression": {"type": "string"}}, ["expression"])]
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos}
def _clean(x: Any) -> Any:
    """0.07 * 100 is 7.000000000000001 in binary: read as the 7 a person means before rounding up or down."""
    return round(x, 10) if isinstance(x, float) else x


def _round(x: Any, places: Any = 0) -> Any:
    """Kaufmännisch: a half rounds away from zero (2.675 -> 2.68, Python's round() gives 2.67)."""
    if not isinstance(places, int) or isinstance(places, bool):
        raise ValueError(lang.pick("runden(x, stellen): stellen ist eine ganze Zahl",
                                   "round(x, places): places is a whole number"))
    d = decimal.Decimal(repr(_clean(x))).quantize(decimal.Decimal(1).scaleb(-places), decimal.ROUND_HALF_UP)
    return int(d) if places <= 0 else float(d)


_FUNCS = {"aufrunden": lambda x: math.ceil(_clean(x)), "abrunden": lambda x: math.floor(_clean(x)),
          "runden": _round, "min": min, "max": max, "abs": abs}
_FUNCS_EN = {"round_up": _FUNCS["aufrunden"], "round_down": _FUNCS["abrunden"], "round": _round,
             "min": min, "max": max, "abs": abs}


def calculate(expression: str) -> float:
    """The value of an arithmetic expression; ValueError for anything that is not one."""
    if len(expression) > 400:
        raise ValueError(lang.pick("der Ausdruck ist zu lang", "the expression is too long"))
    funcs = lang.pick(_FUNCS, _FUNCS_EN)

    def ev(node: ast.AST) -> Any:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
                and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 64 or abs(left) > 1e9):
                raise ValueError(lang.pick("die Potenz ist zu groß", "the power is too large"))
            return _OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in funcs \
                and not node.keywords:
            return funcs[node.func.id](*[ev(a) for a in node.args])
        raise ValueError(lang.pick("nur Zahlen, Rechenzeichen, Klammern und die genannten Funktionen",
                                   "only numbers, operators, brackets and the functions named"))
    try:
        value = ev(ast.parse(expression.strip(), mode="eval").body)
    except ZeroDivisionError:
        raise ValueError(lang.pick("Division durch null", "division by zero"))
    except (SyntaxError, TypeError, OverflowError, RecursionError, MemoryError) as e:
        raise ValueError(lang.pick("kein gültiger Rechenausdruck", "not a valid arithmetic expression")
                         if isinstance(e, SyntaxError) else str(e))
    value = round(value, 10)                    # 0.1 + 0.2 reads 0.3
    return int(value) if float(value).is_integer() else value


CALC_LIST_TOOLS = [_fn("rechnen", "Wertet Rechenausdrücke aus, beliebig viele auf einmal, und gibt die Ergebnisse "
                                  "in derselben Reihenfolge zurück. Erlaubt: Zahlen mit Dezimalpunkt, + - * / , Klammern, "
                                  "** (hoch), // (ganzzahlig teilen), % (Rest) und die Funktionen aufrunden(x), "
                                  "abrunden(x), runden(x, stellen), min(...), max(...), abs(x).",
                       {"ausdruecke": {"type": "array", "items": {"type": "string"}}}, ["ausdruecke"])]
CALC_LIST_TOOLS_EN = [_fn("calculate", "Evaluates arithmetic expressions, any number at once, and returns the results "
                                       "in the same order. Allowed: numbers with a decimal point, + - * / , brackets, "
                                       "** (power), // (whole-number division), % (remainder) and the functions "
                                       "round_up(x), round_down(x), round(x, places), min(...), max(...), abs(x).",
                          {"expressions": {"type": "array", "items": {"type": "string"}}}, ["expressions"])]


def calc_tools() -> List[Dict[str, Any]]:
    return lang.pick(CALC_TOOLS, CALC_TOOLS_EN)


def calc_list_tools() -> List[Dict[str, Any]]:
    return lang.pick(CALC_LIST_TOOLS, CALC_LIST_TOOLS_EN)


class Calculator:
    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        expr_k, value_k, error_k, all_k, list_k, one_k = lang.pick(
            ("ausdruck", "ergebnis", "fehler", "ergebnisse", "ausdruecke", "ausdruck"),
            ("expression", "result", "error", "results", "expressions", "expression"))
        if list_k in args:                  # the list form: one call for a whole calculation
            out = []
            for expr in args[list_k][:50]:
                try:
                    out.append({expr_k: expr, value_k: calculate(expr)})
                except ValueError as e:
                    out.append({expr_k: expr, error_k: str(e)})
            return {all_k: out}
        try:
            return {value_k: calculate(args[one_k])}
        except ValueError as e:
            return {error_k: str(e)}

    def observed(self) -> Dict[str, Any]:
        return {}


# --- search in a text ----------------------------------------------------------------------------------------------

SEARCH_TOOLS = [
    _fn("suchen", "Sucht eine Zeichenfolge im Text (Groß- und Kleinschreibung spielen keine Rolle) und gibt die "
                  "Zeilen zurück, in denen sie steht, mit Zeilennummer -- höchstens 30, dazu die Zahl aller Treffer.",
        {"zeichenfolge": {"type": "string"}}, ["zeichenfolge"]),
    _fn("lesen", "Gibt die Zeilen von–bis des Textes zurück (höchstens 60 auf einmal).",
        {"von": {"type": "integer"}, "bis": {"type": "integer"}}, ["von", "bis"])]
SEARCH_TOOLS_EN = [
    _fn("search", "Searches the text for a string (upper and lower case do not matter) and returns the lines it "
                  "occurs in, with their line numbers -- at most 30, plus the number of all hits.",
        {"string": {"type": "string"}}, ["string"]),
    _fn("read", "Returns the lines from–to of the text (at most 60 at a time).",
        {"from": {"type": "integer"}, "to": {"type": "integer"}}, ["from", "to"])]
SEARCH_SHOWN, READ_SHOWN = 30, 60


def search_tools() -> List[Dict[str, Any]]:
    return lang.pick(SEARCH_TOOLS, SEARCH_TOOLS_EN)


class TextSearch:
    """Search and read by line in the text the model was given."""

    def __init__(self, text: str) -> None:
        self.lines = text.split("\n")

    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        search, string, from_, to, error, hits_k, lines_k, line_k, total_k = lang.pick(
            ("suchen", "zeichenfolge", "von", "bis", "fehler", "treffer", "zeilen", "zeile", "zeilen_im_text"),
            ("search", "string", "from", "to", "error", "hits", "lines", "line", "lines_in_text"))
        if name == search:
            needle = args[string].lower()
            if len(needle.strip()) < 2:
                return {error: lang.pick("mindestens zwei Zeichen", "at least two characters")}
            hits = [(n, line) for n, line in enumerate(self.lines, 1) if needle in line.lower()]
            return {hits_k: len(hits), lines_k: [{line_k: n, "text": line} for n, line in hits[:SEARCH_SHOWN]]}
        first = max(1, args[from_])
        last = min(len(self.lines), args[to], first + READ_SHOWN - 1)
        return {total_k: len(self.lines),
                lines_k: [{line_k: n, "text": self.lines[n - 1]} for n in range(first, last + 1)]}

    def observed(self) -> Dict[str, Any]:
        return {}


# --- plan checker --------------------------------------------------------------------------------------------------

KINDS = ("hoechstens", "nur_an", "nicht_an", "zusammen", "getrennt", "spaeter_als")
KINDS_EN = ("at_most", "only_in", "not_in", "together", "apart", "later_than")
_KIND_DE = dict(zip(KINDS_EN, KINDS))
_KIND_EN = dict(zip(KINDS, KINDS_EN))
_LIST = {"type": "array", "items": {"type": "string"}}
PLAN_TOOLS = [_fn(
    "pruefen",
    "Prüft einen Plan gegen Bedingungen, die du nennst, und gibt zurück, welche davon er verletzt. Der Plan weist "
    "jedem Posten einen Platz zu. Arten von Bedingungen: hoechstens (auf jedem der plaetze -- ohne Angabe: auf "
    "jedem -- liegen von den posten -- ohne Angabe: von allen -- zusammen höchstens anzahl; zählt die groessen, "
    "sonst jeder Posten 1) · nur_an (die posten nur auf diesen plaetzen) · nicht_an (die posten nie auf diesen "
    "plaetzen) · zusammen (die posten auf demselben Platz) · getrennt (keine zwei der posten auf demselben Platz) "
    "· spaeter_als (jeder der posten auf einem späteren Platz als der Posten bezug; die Reihenfolge ist die von "
    "plaetze). Geprüft werden nur die genannten Bedingungen; ein Posten, der im Plan fehlt, zählt nur mit, wenn er "
    "in groessen steht.",
    {"plan": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                         "required": ["posten", "platz"],
                                         "properties": {"posten": {"type": "string"}, "platz": {"type": "string"}}}},
     "plaetze": _LIST,
     "groessen": {"type": "object", "description": "je Posten eine Zahl, z. B. {\"p1\": 2}"},
     "bedingungen": {"type": "array", "items": {
         "type": "object", "additionalProperties": False, "required": ["art"],
         "properties": {"art": {"type": "string", "enum": list(KINDS)}, "posten": _LIST, "plaetze": _LIST,
                        "anzahl": {"type": "number"}, "bezug": {"type": "string"}}}}},
    ["plan", "plaetze", "bedingungen"])]
PLAN_TOOLS_EN = [_fn(
    "check",
    "Checks a plan against conditions you name and returns which of them it breaks. The plan gives each item a "
    "slot. Kinds of condition: at_most (in each of the slots -- if not given: in each one -- the items -- if not "
    "given: all of them -- together come to at most count; counts the sizes, otherwise each item as 1) · only_in "
    "(the items only in these slots) · not_in (the items never in these slots) · together (the items in the same "
    "slot) · apart (no two of the items in the same slot) · later_than (each of the items in a later slot than the "
    "item reference; the order is that of slots). Only the conditions named are checked; an item missing from the "
    "plan only counts if it is in sizes.",
    {"plan": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                         "required": ["item", "slot"],
                                         "properties": {"item": {"type": "string"}, "slot": {"type": "string"}}}},
     "slots": _LIST,
     "sizes": {"type": "object", "description": "one number per item, e.g. {\"p1\": 2}"},
     "conditions": {"type": "array", "items": {
         "type": "object", "additionalProperties": False, "required": ["kind"],
         "properties": {"kind": {"type": "string", "enum": list(KINDS_EN)}, "items": _LIST, "slots": _LIST,
                        "count": {"type": "number"}, "reference": {"type": "string"}}}}},
    ["plan", "slots", "conditions"])]
# English argument names -> the German ones the checker works with
_ARGS_DE = {"slots": "plaetze", "sizes": "groessen", "conditions": "bedingungen"}
_ENTRY_DE = {"item": "posten", "slot": "platz"}
_COND_DE = {"kind": "art", "items": "posten", "slots": "plaetze", "count": "anzahl", "reference": "bezug"}
_NAME_EN = {"posten": "item", "platz": "slot", "plaetze": "slots", "groessen": "sizes", "bedingungen": "conditions",
            "art": "kind", "anzahl": "count", "bezug": "reference", "ueberlegung": "reasoning"}


def _plan_de(plan: Any) -> Any:
    if not isinstance(plan, list):
        return plan
    return [{_ENTRY_DE.get(k, k): v for k, v in e.items()} if isinstance(e, dict) else e for e in plan]


def _args_de(args: Dict[str, Any]) -> Dict[str, Any]:
    """An English run's arguments in the checker's German names (a German run's pass unchanged)."""
    if lang.LANG != "en":
        return args
    out = {_ARGS_DE.get(k, k): v for k, v in args.items()}
    if "plan" in out:
        out["plan"] = _plan_de(out["plan"])
    if isinstance(out.get("bedingungen"), list):
        out["bedingungen"] = [
            {_COND_DE.get(k, k): (_KIND_DE.get(v, v) if k == "kind" else v) for k, v in c.items()}
            if isinstance(c, dict) else c for c in out["bedingungen"]]
    return out


_VIOLATIONS_EN = [      # planning.case_derive's German messages -> English, for the model only (scoring keeps German)
    (r"^(.*) steht (\d+)-mal im Plan$", r"\1 appears \2 times in the plan"),
    (r"^(.*) ist kein Posten der Anfrage$", r"\1 is not an item of the request"),
    (r"^(.*) fehlt im Plan$", r"\1 is missing from the plan"),
    (r"^(.*): den Platz (.*) gibt es nicht$", r"\1: there is no slot \2"),
    (r"^(.*) auf (.*): dort nicht möglich$", r"\1 in \2: not possible there"),
    (r"^(.*) auf (.*): dort ausgeschlossen$", r"\1 in \2: excluded there"),
    (r"^(.*): (.*) belegt, höchstens (.*)$", r"\1: \2 taken, at most \3"),
    (r"^(.*) und (.*) liegen beide auf (.*)$", r"\1 and \2 are both in \3"),
    (r"^(.*) liegen nicht auf demselben Platz$", r"\1 are not in the same slot"),
    (r"^(.*) liegt nicht nach (.*)$", r"\1 is not after \2"),
    (r"^(.*) liegt nicht vor (.*?)(, und (.*) liegt nicht dazwischen)?$", r"\1 is not before \2"),
]


def _violation_en(text: str) -> str:
    for pattern, english in _VIOLATIONS_EN:
        m = re.match(pattern, text)
        if m:
            out = m.expand(english)
            if pattern.startswith("^(.*) liegen nicht") and " und " in m.group(1):
                out = out.replace(" und ", " and ")
            if pattern.startswith("^(.*) liegt nicht vor") and m.group(4):
                out += f", and {m.group(4)} is not in between"
            return out.replace("(leer)", "(empty)")
    return text


def _result_en(result: Dict[str, Any]) -> Dict[str, Any]:
    """check_plan's answer as an English run's model sees it."""
    if lang.LANG != "en":
        return result
    if "verstoesse" in result:
        return {"violations": [_violation_en(v) for v in result["verstoesse"]]}
    return {"error": result["fehler"]} if "fehler" in result else result


def plan_tools() -> List[Dict[str, Any]]:
    return lang.pick(PLAN_TOOLS, PLAN_TOOLS_EN)


def check_plan(args: Dict[str, Any]) -> Dict[str, Any]:
    """{"verstoesse": [...]} for the plan against the conditions given, or {"fehler": ...} when a condition lacks
    what its kind needs. Knows the kinds of condition, never a case's. Takes and answers in German names (the
    tools' classes translate for an English run); only the error messages follow the run's language."""
    from ai_serve_benchmark.dimensions import planning          # the engine that also scores; fed only from `args`
    key = planning._key
    en = lang.LANG == "en"
    sizes = {key(k): v for k, v in (args.get("groessen") or {}).items()
             if isinstance(v, (int, float)) and not isinstance(v, bool)}
    things: Dict[str, Any] = {key(e["posten"]): 1 for e in args["plan"]}
    things.update(sizes)
    slots = [key(s) for s in args["plaetze"]]
    if not slots or not things:
        return {"fehler": lang.pick("plan und plaetze dürfen nicht leer sein", "plan and slots must not be empty")}
    check: Dict[str, Any] = {"things": things, "slots": slots, "allowed": {}, "closed": [], "capacity": [],
                             "same": [], "apart": [], "after": []}
    for n, c in enumerate(args["bedingungen"], 1):
        kind, who, where = c["art"], c.get("posten"), c.get("plaetze")
        said = _KIND_EN.get(kind, kind) if en else kind
        unknown = [s for s in where or [] if key(s) not in slots] + [t for t in who or [] if key(t) not in things]
        if unknown:
            return {"fehler": lang.pick(
                f"Bedingung {n}: unbekannt (weder im Plan noch in plaetze oder groessen): {unknown}",
                f"Condition {n}: unknown (neither in the plan nor in slots or sizes): {unknown}")}
        if kind == "hoechstens":
            if "anzahl" not in c:
                return {"fehler": lang.pick(f"Bedingung {n}: hoechstens braucht anzahl",
                                            f"Condition {n}: at_most needs count")}
            check["capacity"].append({"max": c["anzahl"], **({"slots": where} if where else {}),
                                      **({"things": who} if who else {})})
        elif kind in ("nur_an", "nicht_an"):
            if not who or not where:
                return {"fehler": lang.pick(f"Bedingung {n}: {kind} braucht posten und plaetze",
                                            f"Condition {n}: {said} needs items and slots")}
            if kind == "nicht_an":
                check["closed"].append({"things": who, "slots": where})
            else:
                for t in who:
                    had = check["allowed"].get(key(t))
                    check["allowed"][key(t)] = [s for s in where if had is None or key(s) in map(key, had)]
        elif kind in ("zusammen", "getrennt"):
            if not who or len(who) < 2:
                return {"fehler": lang.pick(f"Bedingung {n}: {kind} braucht mindestens zwei posten",
                                            f"Condition {n}: {said} needs at least two items")}
            check["same" if kind == "zusammen" else "apart"].append(list(who))
        else:
            if not who or not c.get("bezug") or key(c["bezug"]) not in things:
                return {"fehler": lang.pick(f"Bedingung {n}: spaeter_als braucht posten und einen bezug aus dem Plan",
                                            f"Condition {n}: later_than needs items and a reference from the plan")}
            check["after"] += [[t, c["bezug"]] for t in who]
    return planning.case_derive(check)({"plan": args["plan"]})


def _not_checkable(e: Exception) -> Dict[str, Any]:
    if lang.LANG != "en":
        return {"fehler": f"nicht prüfbar: {e}"[:200]}
    said = str(e)
    if isinstance(e, KeyError) and e.args and e.args[0] in _NAME_EN:      # a missing argument, in the model's name
        said = repr(_NAME_EN[e.args[0]])
    return {"error": f"cannot be checked: {said}"[:200]}


class PlanChecker:
    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        try:
            return _result_en(check_plan(_args_de(args)))
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            return _not_checkable(e)

    def observed(self) -> Dict[str, Any]:
        return {}


PLAN_SET_TOOLS = [
    _fn("bedingungen_festlegen",
        "Legt einmal fest, wogegen später geprüft wird: die Plätze in ihrer Reihenfolge, die Größen der Posten "
        "(ohne Angabe 1) und die Bedingungen. Arten von Bedingungen wie bei pruefen: hoechstens, nur_an, nicht_an, "
        "zusammen, getrennt, spaeter_als. Ein neuer Aufruf ersetzt das Festgelegte.",
        {k: v for k, v in PLAN_TOOLS[0]["function"]["parameters"]["properties"].items() if k != "plan"},
        ["plaetze", "bedingungen"]),
    _fn("pruefen", "Prüft einen Plan gegen die festgelegten Bedingungen und gibt die verletzten zurück. Der Plan "
                   "weist jedem Posten einen Platz zu.",
        {"plan": PLAN_TOOLS[0]["function"]["parameters"]["properties"]["plan"]}, ["plan"]),
    _fn("abgeben", "Gibt den zuletzt geprüften Plan als Antwort ab. Danach ist die Aufgabe erledigt.", {}, [])]
PLAN_SET_TOOLS_EN = [
    _fn("set_conditions",
        "Sets once what is checked against later: the slots in their order, the sizes of the items (if not given, "
        "1) and the conditions. Kinds of condition as for check: at_most, only_in, not_in, together, apart, "
        "later_than. A new call replaces what was set.",
        {k: v for k, v in PLAN_TOOLS_EN[0]["function"]["parameters"]["properties"].items() if k != "plan"},
        ["slots", "conditions"]),
    _fn("check", "Checks a plan against the conditions set and returns those it breaks. The plan gives each item a "
                 "slot.",
        {"plan": PLAN_TOOLS_EN[0]["function"]["parameters"]["properties"]["plan"]}, ["plan"]),
    _fn("hand_in", "Hands in the plan checked last as the answer. After that the task is done.", {}, [])]


def plan_set_tools() -> List[Dict[str, Any]]:
    return lang.pick(PLAN_SET_TOOLS, PLAN_SET_TOOLS_EN)


class PlanBook:
    """The plan checker in the form that saves writing: conditions are set once, a check takes only the plan, and
    the last checked plan can be handed in as the answer without writing it again.

    `names`: the case's answer field names, German -> the case's own (an English case's part `names` turned round:
    {"ueberlegung": "reasoning", "posten": "item", ...}), so that the handed-in answer fits the case's schema; left
    out, the German names."""

    def __init__(self, names: Optional[Dict[str, str]] = None) -> None:
        self.setup: Dict[str, Any] = {}
        self.last: Any = None
        self.handed_in = False
        self.names = names or {}

    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        set_, check, error = lang.pick(("bedingungen_festlegen", "pruefen", "fehler"),
                                       ("set_conditions", "check", "error"))
        if name == set_:
            self.setup = _args_de(dict(args))
            return {lang.pick("festgelegt", "set"): len(self.setup.get("bedingungen") or [])}
        if name == check:
            if not self.setup:
                return {error: lang.pick("zuerst bedingungen_festlegen", "call set_conditions first")}
            plan = _plan_de(args["plan"]) if lang.LANG == "en" else args["plan"]
            self.last = plan
            try:
                return _result_en(check_plan({**self.setup, "plan": plan}))
            except (KeyError, TypeError, ValueError, AttributeError) as e:
                return _not_checkable(e)
        if self.last is None:
            return {error: lang.pick("noch kein Plan geprüft", "no plan checked yet")}
        self.handed_in = True
        return {lang.pick("abgegeben", "handed_in"): True}

    def answer(self) -> Any:
        if not self.handed_in:
            return None
        n = self.names
        plan = self.last
        if n and isinstance(plan, list):
            plan = [{n.get(k, k): v for k, v in e.items()} if isinstance(e, dict) else e for e in plan]
        return {n.get("ueberlegung", "ueberlegung"): "", n.get("plan", "plan"): plan}

    def observed(self) -> Dict[str, Any]:
        return {}
