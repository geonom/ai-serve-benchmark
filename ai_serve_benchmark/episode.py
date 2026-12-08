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


def last_turn(messages: List[Dict[str, Any]]) -> str:
    """The role of the last message that counts for turn-taking: a user message or an assistant answer without tool
    calls (tool calls and their results do not count -- the rule of Mistral's chat template)."""
    for m in reversed(messages):
        if m["role"] == "user" or (m["role"] == "assistant" and not m.get("tool_calls")):
            return m["role"]
    return ""


def play(item: I.Item, chat: Chat, close: Optional[Callable[[List[Dict[str, Any]]], Dict[str, Any]]] = None
         ) -> Dict[str, Any]:
    """`close`: for an item whose answer is scored (it has a schema) and whose tools only help on the way. When the
    model stops calling tools, or its rounds are used up, `close(messages)` asks for the answer in the item's form;
    what the model said instead of a tool call is left out, so the answer is given once, in that form."""
    world = item.new_world()
    tools = {t["function"]["name"]: t for t in item.tools}
    messages: List[Dict[str, Any]] = [{"role": "system", "content": item.system},
                                      {"role": "user", "content": item.user}]
    calls: List[Dict[str, Any]] = []
    stats = {"bad_calls": 0, "loops_stopped": 0}
    final = None
    for rnd in range(item.max_rounds or MAX_ROUNDS):
        reply = chat(list(messages), item.tools)
        requested = reply.get("tool_calls") or []
        msg = {"role": "assistant", "content": reply.get("content")}
        if requested:
            msg["tool_calls"] = requested
        messages.append(msg)
        if not requested:
            final = reply.get("content")
            # the chatter is left out so the answer comes once, in the item's form -- unless the form is asked for
            # in a message of its own: then it stays, as do the words of a model that answered at once, so that
            # user and assistant keep alternating (Mistral's template refuses anything else)
            if close and not item.answer_form and messages[-2]["role"] != "user":
                messages.pop()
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
    if close:
        held = world.answer() if item.answer_in_turn and hasattr(world, "answer") else None
        given = I.parse(final) if item.answer_in_turn and final else None
        if held is not None:                # the model handed in what its tools hold
            final, stats["answer"] = json.dumps(held, ensure_ascii=False), "from_tool"
        elif given is not None and not I.schema_error(item.schema, given):
            stats["answer"] = "in_turn"     # it answered in the item's form already
        else:
            final, stats["answer"] = close(list(messages)).get("content"), "asked"
    return {"calls": calls, "observed": world.observed(), "stats": stats, "final": final}
