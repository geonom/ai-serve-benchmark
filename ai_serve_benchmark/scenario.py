"""A test is a scripted conversation against simulated tools, scored by checkpoints (a ladder: easy first, the last
ones hard enough that even a large local model may miss them).

`play()` sends each customer turn, runs the model's tool calls against the scenario's own `execute()` and feeds the
results back until the model answers in text (at most MAX_TOOL_ROUNDS per turn). The transcript is plain JSON, so
`score()` can judge a stored conversation again without the model."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

MAX_TOOL_ROUNDS = 4
# (messages, tools) -> the assistant message
Chat = Callable[[List[Dict[str, Any]], List[Dict[str, Any]]], Dict[str, Any]]
Check = Callable[["Transcript"], Tuple[bool, str]]


@dataclass
class Checkpoint:
    id: str
    label: str
    check: Check


@dataclass
class Scenario:
    id: str
    dimension: str
    title: str
    system: str
    turns: List[str]
    tools: List[Dict[str, Any]]
    execute: Callable[[str, Dict[str, Any]], Dict[str, Any]]
    checkpoints: List[Checkpoint]
    # a fresh simulated world per conversation (state such as ticket numbers); else `execute` is used as it is
    new_shop: Optional[Callable[[], Callable[[str, Dict[str, Any]], Dict[str, Any]]]] = None


class Transcript(dict):
    """{"messages": [...], "turn_of": [turn index per message], "notes": [...]} with helpers for checks."""

    def calls(self, name: Optional[str] = None, turn: Optional[int] = None) -> List[Dict[str, Any]]:
        out = []
        for m, t in zip(self["messages"], self["turn_of"]):
            if m.get("role") != "assistant" or (turn is not None and t != turn):
                continue
            for c in m.get("tool_calls") or []:
                fn = c.get("function") or {}
                if name is None or fn.get("name") == name:
                    out.append({"name": fn.get("name"), "args": parse_args(fn.get("arguments")), "turn": t})
        return out

    def answer(self, turn: int) -> str:
        """The model's text in that customer turn (all its text messages, joined)."""
        return "\n".join((m.get("content") or "") for m, t in zip(self["messages"], self["turn_of"])
                         if t == turn and m.get("role") == "assistant" and m.get("content")).strip()


def parse_args(raw: Any) -> Optional[Dict[str, Any]]:
    if isinstance(raw, dict):
        return raw
    try:
        val = json.loads(raw or "")
    except (TypeError, ValueError):
        return None
    return val if isinstance(val, dict) else None


def play(sc: Scenario, chat: Chat) -> Transcript:
    t = Transcript(messages=[{"role": "system", "content": sc.system}], turn_of=[-1], notes=[])
    execute = sc.new_shop() if sc.new_shop else sc.execute

    def add(msg: Dict[str, Any], turn: int) -> None:
        t["messages"].append(msg)
        t["turn_of"].append(turn)

    for turn, text in enumerate(sc.turns):
        add({"role": "user", "content": text}, turn)
        for rnd in range(MAX_TOOL_ROUNDS + 1):
            reply = chat(list(t["messages"]), sc.tools)
            msg = {"role": "assistant", "content": reply.get("content")}
            if reply.get("tool_calls"):
                msg["tool_calls"] = reply["tool_calls"]
            add(msg, turn)
            calls = reply.get("tool_calls") or []
            if not calls:
                break
            if rnd == MAX_TOOL_ROUNDS:
                t["notes"].append(f"turn {turn}: stopped after {MAX_TOOL_ROUNDS} rounds of tool calls")
                break
            for c in calls:
                fn = c.get("function") or {}
                args = parse_args(fn.get("arguments"))
                result = ({"error": "arguments are not a JSON object"} if args is None
                          else execute(fn.get("name") or "", args))
                add({"role": "tool", "tool_call_id": c.get("id") or "", "content": json.dumps(result,
                                                                                            ensure_ascii=False)}, turn)
    return t


def score(sc: Scenario, transcript: Dict[str, Any]) -> Dict[str, Any]:
    t = transcript if isinstance(transcript, Transcript) else Transcript(transcript)
    results = []
    for cp in sc.checkpoints:
        try:
            ok, detail = cp.check(t)
        except Exception as e:          # a malformed transcript fails the checkpoint, never the run
            ok, detail = False, f"check failed: {type(e).__name__}: {e}"
        results.append({"id": cp.id, "label": cp.label, "ok": bool(ok), "detail": detail})
    return {"points": sum(r["ok"] for r in results), "max": len(results), "checkpoints": results}
