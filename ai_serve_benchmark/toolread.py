"""A lenient reader for tool calls the server left in the answer's text -- part of the harness, switched on by
`--lenient-tool-calls`, off by default.

Why: Gemma 4 E4B writes its calls correctly except for the opening token, e.g. `suchen{zeichenfolge:<|"|>X<|"|>}`
instead of `<|tool_call>call:suchen{...}<tool_call|>`. llama.cpp only starts reading a call at that token, so the
call arrives as text and the harness sees none. Ollama, vLLM, Rapid-MLX and shims like gemma4-tool-shim read such
text themselves; this does the same, and only that.

What counts as a call: an offered tool's name at the start of a line or after whitespace, optionally preceded by
`<|tool_call>` and `call:`, directly followed by a brace body that parses completely -- Gemma's own form
(`key:value`, strings in `<|"|>`) or JSON. Nothing about the case is known here: only the names of the tools the
request offered. Anything else stays text."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

Q = '<|"|>'
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")
_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


class _Bad(Exception):
    pass


class _Reader:
    def __init__(self, text: str, pos: int) -> None:
        self.t, self.i = text, pos

    def space(self) -> None:
        while self.i < len(self.t) and self.t[self.i] in " \t\r\n":
            self.i += 1

    def eat(self, s: str) -> bool:
        if self.t.startswith(s, self.i):
            self.i += len(s)
            return True
        return False

    def string(self) -> str:
        if self.eat(Q):
            end = self.t.find(Q, self.i)
            if end < 0:
                raise _Bad
            s, self.i = self.t[self.i:end], end + len(Q)
            return s
        if self.t.startswith('"', self.i):
            try:
                s, end = json.JSONDecoder().raw_decode(self.t, self.i)
            except ValueError:
                raise _Bad
            if not isinstance(s, str):
                raise _Bad
            self.i = end
            return s
        raise _Bad

    def value(self) -> Any:
        self.space()
        if self.t.startswith(Q, self.i) or self.t.startswith('"', self.i):
            return self.string()
        if self.eat("{"):
            return self.body()
        if self.eat("["):
            out: List[Any] = []
            self.space()
            if self.eat("]"):
                return out
            while True:
                out.append(self.value())
                self.space()
                if self.eat("]"):
                    return out
                if not self.eat(","):
                    raise _Bad
        for word, val in (("true", True), ("false", False), ("null", None)):
            if self.t.startswith(word, self.i) and not self.t[self.i + len(word):self.i + len(word) + 1].isalnum():
                self.i += len(word)
                return val
        m = _NUMBER.match(self.t, self.i)
        if m:
            self.i = m.end()
            n = m.group()
            return float(n) if any(c in n for c in ".eE") else int(n)
        raise _Bad

    def body(self) -> Dict[str, Any]:
        """After the opening brace, up to and including the closing one."""
        out: Dict[str, Any] = {}
        self.space()
        if self.eat("}"):
            return out
        while True:
            self.space()
            if self.t.startswith(Q, self.i) or self.t.startswith('"', self.i):
                key = self.string()
            else:
                m = _KEY.match(self.t, self.i)
                if not m:
                    raise _Bad
                key, self.i = m.group(), m.end()
            self.space()
            if not self.eat(":"):
                raise _Bad
            out[key] = self.value()
            self.space()
            if self.eat("}"):
                return out
            if not self.eat(","):
                raise _Bad


def find(text: Optional[str], names: List[str]) -> Tuple[List[Dict[str, Any]], str]:
    """(calls as {"name", "arguments": dict}, in order; the text without them, stripped)."""
    if not text or not names:
        return [], text or ""
    alt = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    start = re.compile(r"(?:(?<=\s)|^)(?:<\|tool_call>)?(?:call:)?(" + alt + r")\{", re.M)
    calls: List[Dict[str, Any]] = []
    kept: List[str] = []
    pos = 0
    for m in start.finditer(text):
        if m.start() < pos:
            continue
        r = _Reader(text, m.end())
        try:
            args = r.body()
        except _Bad:
            continue
        r.eat("<tool_call|>")
        calls.append({"name": m.group(1), "arguments": args})
        kept.append(text[pos:m.start()])
        pos = r.i
    if not calls:
        return [], text
    kept.append(text[pos:])
    return calls, "\n".join(s.strip() for s in kept if s.strip())


def as_tool_calls(calls: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [{"id": f"lenient-{n}", "type": "function",
             "function": {"name": c["name"], "arguments": json.dumps(c["arguments"], ensure_ascii=False)}}
            for n, c in enumerate(calls, 1)]
