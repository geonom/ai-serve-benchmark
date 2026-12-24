"""How long a task keeps you waiting, on one card: points solved against seconds per task.

The runs themselves ran on different cards (and rented machines), so their own seconds compare model and card
together. What a run does say about the model alone is how many tokens it wrote for a task -- thoughts, tool calls
and answer. A speed measurement (`speed`) on one card says how fast that model writes there. Together:

    seconds per task on that card = mean tokens written per run / writing speed + reading the prompt

with the writing speed and the reading time of the speed point nearest to PROMPT_TOKENS (a quick-test prompt is
about that long). It is an estimate: a task with tools has several requests, each read anew (mostly from the cache).
"""
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

PROMPT_TOKENS = 2000


def model_key(model: str) -> str:
    """One name for a model file however it was given: path or file name, split or not, any case."""
    name = re.split(r"[\\/]", str(model))[-1].lower()
    name = re.sub(r"\.gguf$", "", name)
    return re.sub(r"-\d{5}-of-\d{5}$", "", name)


def card_of(r: Dict[str, Any]) -> str:
    """The card(s) a speed measurement or run used, by name ("" when not recorded)."""
    names = {g.get("index"): str(g.get("name", "")).replace("NVIDIA GeForce ", "")
             for g in (r.get("server") or {}).get("gpus") or []}
    ids = (r.get("instance") or {}).get("gpu_ids") or []
    return " + ".join(names.get(i) or f"GPU {i}" for i in ids)


def card_speeds(speeds: Iterable[Dict[str, Any]], card: str) -> Dict[str, Tuple[float, float]]:
    """model key -> (writing tokens per second, seconds to read the prompt) on that card, from the point nearest to
    PROMPT_TOKENS; of several measurements of the same model the one with the nearest point wins (a run at 8,000
    tokens only does not replace one at 2,000), then the later one."""
    best: Dict[str, Tuple[float, str, Tuple[float, float]]] = {}
    for s in speeds:
        if card_of(s) != card:
            continue
        pts = [p for p in s.get("points") or [] if p.get("write_tps") and p.get("prompt_tokens")]
        if not pts:
            continue
        p = min(pts, key=lambda p: abs(p["prompt_tokens"] - PROMPT_TOKENS))
        key, rank = model_key(s["model"]), (-abs(p["prompt_tokens"] - PROMPT_TOKENS), s.get("started") or "")
        if key not in best or rank > best[key][:2]:
            best[key] = (*rank, (float(p["write_tps"]), float(p.get("wait_s") or 0.0)))
    return {k: v[2] for k, v in best.items()}


def best_card(speeds: Sequence[Dict[str, Any]], results: Sequence[Dict[str, Any]]) -> Optional[str]:
    """The card on which most of these results' models were measured."""
    wanted = {model_key(r["model"]) for r in results}
    count: Dict[str, int] = {}
    for card in {card_of(s) for s in speeds if card_of(s) and " + " not in card_of(s)}:
        count[card] = len(wanted & set(card_speeds(speeds, card)))
    return max(sorted(count), key=lambda c: count[c]) if count and max(count.values()) else None


def runs(r: Dict[str, Any], dims: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
    return [a for did, d in r["dimensions"].items() if dims is None or did in dims
            for it in (d.get("items") or {}).values() for a in it.get("attempts") or [] if isinstance(a, dict)]


def point(r: Dict[str, Any], speed: Tuple[float, float], dims: Optional[Sequence[str]] = None
          ) -> Optional[Tuple[float, float]]:
    """(seconds per task, share solved in %) of one result, over `dims` (None: all it ran)."""
    done = [a for a in runs(r, dims) if not a.get("error")]
    if not done:
        return None
    tokens = sum(a.get("tokens") or 0 for a in done) / len(done)
    write_tps, read_s = speed
    return tokens / write_tps + read_s, 100.0 * sum(bool(a.get("passed")) for a in done) / len(done)


def points(results: Sequence[Dict[str, Any]], speeds: Sequence[Dict[str, Any]], card: str,
           name=lambda r: r["model"], dims: Optional[Sequence[str]] = None) -> List[Tuple[str, float, float]]:
    """(name, seconds per task on `card`, solved %) for every result whose model was measured on that card."""
    on_card = card_speeds(speeds, card)
    out = []
    for r in results:
        sp = on_card.get(model_key(r["model"]))
        p = point(r, sp, dims) if sp else None
        if p:
            out.append((name(r), p[0], p[1]))
    return out
