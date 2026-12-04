"""An episode: one customer message, the model works with tools against a simulated system, and what is scored is
the system's state afterwards -- never the model's closing text.

`play()` sends the message, checks every tool call against the tool's schema, runs valid ones against the item's
world and feeds the results back, until the model answers without a tool call (at most MAX_ROUNDS requests).
Counted on the side: calls that name no tool or break their schema, and loops that had to be stopped."""
from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional

from ai_serve_benchmark import item as I

MAX_ROUNDS = 14     # the longest careful path (list, look every order up, act on each) needs 9 requests
# (messages, tools) -> the assistant message
Chat = Callable[[List[Dict[str, Any]], List[Dict[str, Any]]], Dict[str, Any]]


def parse_args(raw: Any) -> Optional[Dict[str, Any]]:
    if isinstance(raw, dict):
        return raw
    try:
        val = json.loads(raw or "")
    except (TypeError, ValueError):
        return None
    return val if isinstance(val, dict) else None


def replay(item: I.Item, calls: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The system's state after stored calls, on today's simulator (to score a saved episode again)."""
    world = item.new_world()
    tools = {t["function"]["name"]: t for t in item.tools}
    for c in calls:
        name, args = c.get("name"), c.get("args")
        if name in tools and isinstance(args, dict) and not I.schema_error(tools[name]["function"]["parameters"],
                                                                         args):
            world.call(name, args)
    return world.observed()


def play(item: I.Item, chat: Chat) -> Dict[str, Any]:
    world = item.new_world()
    tools = {t["function"]["name"]: t for t in item.tools}
    messages: List[Dict[str, Any]] = [{"role": "system", "content": item.system},
                                      {"role": "user", "content": item.user}]
    calls: List[Dict[str, Any]] = []
    stats = {"bad_calls": 0, "loops_stopped": 0}
    final = None
    for rnd in range(MAX_ROUNDS):
        reply = chat(list(messages), item.tools)
        requested = reply.get("tool_calls") or []
        msg = {"role": "assistant", "content": reply.get("content")}
        if requested:
            msg["tool_calls"] = requested
        messages.append(msg)
        if not requested:
            final = reply.get("content")
            break
        for c in requested:
            fn = c.get("function") or {}
            name, args = fn.get("name") or "", parse_args(fn.get("arguments"))
            if name not in tools:
                result, bad = {"error": f"there is no tool {name!r}"}, True
            elif args is None:
                result, bad = {"error": "the arguments are not a JSON object"}, True
            else:
                problem = I.schema_error(tools[name]["function"]["parameters"], args)
                result, bad = ({"error": problem}, True) if problem else (world.call(name, args), False)
            stats["bad_calls"] += bad
            calls.append({"name": name, "args": args, "result": result})
            messages.append({"role": "tool", "tool_call_id": c.get("id") or "",
                             "content": json.dumps(result, ensure_ascii=False)})
    else:
        stats["loops_stopped"] = 1
    return {"calls": calls, "observed": world.observed(), "stats": stats, "final": final}
