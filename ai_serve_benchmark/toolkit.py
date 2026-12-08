"""General tools a model can be given beside a task: a calculator, a search in a text, a plan checker.

Rule (owner, 2026-12-05): a tool helps the class of tasks, not the one test. None of these knows anything about a
case -- no names, no conditions, no expected value. They get only what the model hands them (and, for the search,
the text the model was given anyway) and would work the same for another firm, another date, another task of the
kind. What a tool cannot do stays the model's work: setting up the calculation, choosing what to search for,
turning a request's wording into conditions.

Each is a "world" for episode.play(): call(name, args) -> result, observed() -> {} (nothing is scored here; the
model's answer is)."""
from __future__ import annotations

import ast
import decimal
import math
import operator
from typing import Any, Dict, List, Tuple

ROUNDS = 6                  # the first round and five more
HOW_FAST = ("Du kannst {tools} benutzen, in höchstens sechs Runden mit beliebig vielen Aufrufen je Runde. Wenn du "
            "fertig bist, antworte direkt in der verlangten Form{hand_in}.")
# the tools beside a task whose answer form only comes with the closing question (split_form): nothing in the
# working prompt asks for the answer yet, so a model is not pulled into answering at once (owner, 2026-12-06)
HOW_WORK = ("Du kannst {tools} benutzen, in höchstens sechs Runden mit beliebig vielen Aufrufen je Runde. Danach "
            "bekommst du die Form, in der du antwortest.")
FORM_START = "Antworte nur mit dem JSON-Objekt."


def split_form(system: str) -> Tuple[str, str]:
    """A hand-written case's system prompt -> (what the model works with, the answer's form). The form is the
    case's own text from "Antworte nur mit dem JSON-Objekt." on, unchanged."""
    at = system.index("\n\n" + FORM_START)
    return system[:at].rstrip(), system[at:].strip()


HOW = ("Bevor du antwortest, kannst du {tools} benutzen, in höchstens sechs Runden mit beliebig vielen Aufrufen "
       "je Runde. Danach gibst du die Antwort.")


def _fn(name: str, description: str, properties: Dict[str, Any], required: List[str]) -> Dict[str, Any]:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "additionalProperties": False, "required": required, "properties": properties}}}


# --- calculator ----------------------------------------------------------------------------------------------------

CALC_TOOLS = [_fn("rechnen", "Wertet einen Rechenausdruck aus: Zahlen mit Dezimalpunkt, + - * / , Klammern, ** "
                             "(hoch), // (ganzzahlig teilen), % (Rest) und die Funktionen aufrunden(x), abrunden(x), "
                             "runden(x, stellen), min(...), max(...), abs(x).",
                  {"ausdruck": {"type": "string"}}, ["ausdruck"])]
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos}
def _clean(x: Any) -> Any:
    """0.07 * 100 is 7.000000000000001 in binary: read as the 7 a person means before rounding up or down."""
    return round(x, 10) if isinstance(x, float) else x


def _round(x: Any, places: Any = 0) -> Any:
    """Kaufmännisch: a half rounds away from zero (2.675 -> 2.68, Python's round() gives 2.67)."""
    if not isinstance(places, int) or isinstance(places, bool):
        raise ValueError("runden(x, stellen): stellen ist eine ganze Zahl")
    d = decimal.Decimal(repr(_clean(x))).quantize(decimal.Decimal(1).scaleb(-places), decimal.ROUND_HALF_UP)
    return int(d) if places <= 0 else float(d)


_FUNCS = {"aufrunden": lambda x: math.ceil(_clean(x)), "abrunden": lambda x: math.floor(_clean(x)),
          "runden": _round, "min": min, "max": max, "abs": abs}


def calculate(expression: str) -> float:
    """The value of an arithmetic expression; ValueError for anything that is not one."""
    if len(expression) > 400:
        raise ValueError("der Ausdruck ist zu lang")

    def ev(node: ast.AST) -> Any:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
                and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 64 or abs(left) > 1e9):
                raise ValueError("die Potenz ist zu groß")
            return _OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS \
                and not node.keywords:
            return _FUNCS[node.func.id](*[ev(a) for a in node.args])
        raise ValueError("nur Zahlen, Rechenzeichen, Klammern und die genannten Funktionen")
    try:
        value = ev(ast.parse(expression.strip(), mode="eval").body)
    except ZeroDivisionError:
        raise ValueError("Division durch null")
    except (SyntaxError, TypeError, OverflowError, RecursionError, MemoryError) as e:
        raise ValueError("kein gültiger Rechenausdruck" if isinstance(e, SyntaxError) else str(e))
    value = round(value, 10)                    # 0.1 + 0.2 reads 0.3
    return int(value) if float(value).is_integer() else value


CALC_LIST_TOOLS = [_fn("rechnen", "Wertet Rechenausdrücke aus, beliebig viele auf einmal, und gibt die Ergebnisse "
                                  "in derselben Reihenfolge zurück. Erlaubt: Zahlen mit Dezimalpunkt, + - * / , Klammern, "
                                  "** (hoch), // (ganzzahlig teilen), % (Rest) und die Funktionen aufrunden(x), "
                                  "abrunden(x), runden(x, stellen), min(...), max(...), abs(x).",
                       {"ausdruecke": {"type": "array", "items": {"type": "string"}}}, ["ausdruecke"])]


class Calculator:
    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if "ausdruecke" in args:            # the list form: one call for a whole calculation
            out = []
            for expr in args["ausdruecke"][:50]:
                try:
                    out.append({"ausdruck": expr, "ergebnis": calculate(expr)})
                except ValueError as e:
                    out.append({"ausdruck": expr, "fehler": str(e)})
            return {"ergebnisse": out}
        try:
            return {"ergebnis": calculate(args["ausdruck"])}
        except ValueError as e:
            return {"fehler": str(e)}

    def observed(self) -> Dict[str, Any]:
        return {}


# --- search in a text ----------------------------------------------------------------------------------------------

SEARCH_TOOLS = [
    _fn("suchen", "Sucht eine Zeichenfolge im Text (Groß- und Kleinschreibung spielen keine Rolle) und gibt die "
                  "Zeilen zurück, in denen sie steht, mit Zeilennummer -- höchstens 30, dazu die Zahl aller Treffer.",
        {"zeichenfolge": {"type": "string"}}, ["zeichenfolge"]),
    _fn("lesen", "Gibt die Zeilen von–bis des Textes zurück (höchstens 60 auf einmal).",
        {"von": {"type": "integer"}, "bis": {"type": "integer"}}, ["von", "bis"])]
SEARCH_SHOWN, READ_SHOWN = 30, 60


class TextSearch:
    """Search and read by line in the text the model was given."""

    def __init__(self, text: str) -> None:
        self.lines = text.split("\n")

    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if name == "suchen":
            needle = args["zeichenfolge"].lower()
            if len(needle.strip()) < 2:
                return {"fehler": "mindestens zwei Zeichen"}
            hits = [(n, line) for n, line in enumerate(self.lines, 1) if needle in line.lower()]
            return {"treffer": len(hits), "zeilen": [{"zeile": n, "text": line} for n, line in hits[:SEARCH_SHOWN]]}
        first = max(1, args["von"])
        last = min(len(self.lines), args["bis"], first + READ_SHOWN - 1)
        return {"zeilen_im_text": len(self.lines),
                "zeilen": [{"zeile": n, "text": self.lines[n - 1]} for n in range(first, last + 1)]}

    def observed(self) -> Dict[str, Any]:
        return {}


# --- plan checker --------------------------------------------------------------------------------------------------

KINDS = ("hoechstens", "nur_an", "nicht_an", "zusammen", "getrennt", "spaeter_als")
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


def check_plan(args: Dict[str, Any]) -> Dict[str, Any]:
    """{"verstoesse": [...]} for the plan against the conditions given, or {"fehler": ...} when a condition lacks
    what its kind needs. Knows the kinds of condition, never a case's."""
    from ai_serve_benchmark.dimensions import planning          # the engine that also scores; fed only from `args`
    key = planning._key
    sizes = {key(k): v for k, v in (args.get("groessen") or {}).items()
             if isinstance(v, (int, float)) and not isinstance(v, bool)}
    things: Dict[str, Any] = {key(e["posten"]): 1 for e in args["plan"]}
    things.update(sizes)
    slots = [key(s) for s in args["plaetze"]]
    if not slots or not things:
        return {"fehler": "plan und plaetze dürfen nicht leer sein"}
    check: Dict[str, Any] = {"things": things, "slots": slots, "allowed": {}, "closed": [], "capacity": [],
                             "same": [], "apart": [], "after": []}
    for n, c in enumerate(args["bedingungen"], 1):
        kind, who, where = c["art"], c.get("posten"), c.get("plaetze")
        unknown = [s for s in where or [] if key(s) not in slots] + [t for t in who or [] if key(t) not in things]
        if unknown:
            return {"fehler": f"Bedingung {n}: unbekannt (weder im Plan noch in plaetze oder groessen): {unknown}"}
        if kind == "hoechstens":
            if "anzahl" not in c:
                return {"fehler": f"Bedingung {n}: hoechstens braucht anzahl"}
            check["capacity"].append({"max": c["anzahl"], **({"slots": where} if where else {}),
                                      **({"things": who} if who else {})})
        elif kind in ("nur_an", "nicht_an"):
            if not who or not where:
                return {"fehler": f"Bedingung {n}: {kind} braucht posten und plaetze"}
            if kind == "nicht_an":
                check["closed"].append({"things": who, "slots": where})
            else:
                for t in who:
                    had = check["allowed"].get(key(t))
                    check["allowed"][key(t)] = [s for s in where if had is None or key(s) in map(key, had)]
        elif kind in ("zusammen", "getrennt"):
            if not who or len(who) < 2:
                return {"fehler": f"Bedingung {n}: {kind} braucht mindestens zwei posten"}
            check["same" if kind == "zusammen" else "apart"].append(list(who))
        else:
            if not who or not c.get("bezug") or key(c["bezug"]) not in things:
                return {"fehler": f"Bedingung {n}: spaeter_als braucht posten und einen bezug aus dem Plan"}
            check["after"] += [[t, c["bezug"]] for t in who]
    return planning.case_derive(check)({"plan": args["plan"]})


class PlanChecker:
    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        try:
            return check_plan(args)
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            return {"fehler": f"nicht prüfbar: {e}"[:200]}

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


class PlanBook:
    """The plan checker in the form that saves writing: conditions are set once, a check takes only the plan, and
    the last checked plan can be handed in as the answer without writing it again."""

    def __init__(self) -> None:
        self.setup: Dict[str, Any] = {}
        self.last: Any = None
        self.handed_in = False

    def call(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        if name == "bedingungen_festlegen":
            self.setup = dict(args)
            return {"festgelegt": len(args.get("bedingungen") or [])}
        if name == "pruefen":
            if not self.setup:
                return {"fehler": "zuerst bedingungen_festlegen"}
            self.last = args["plan"]
            try:
                return check_plan({**self.setup, "plan": args["plan"]})
            except (KeyError, TypeError, ValueError, AttributeError) as e:
                return {"fehler": f"nicht prüfbar: {e}"[:200]}
        if self.last is None:
            return {"fehler": "noch kein Plan geprüft"}
        self.handed_in = True
        return {"abgegeben": True}

    def answer(self) -> Any:
        return {"ueberlegung": "", "plan": self.last} if self.handed_in else None

    def observed(self) -> Dict[str, Any]:
        return {}
