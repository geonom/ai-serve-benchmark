"""Points and what they cost (owner, 2026-12-07: "Punkte und Kosten zusammen zeigen"): per result, the points over
the dimensions both runs share, what an answer cost (tokens written, seconds when asked alone), and how many answers
were cut off at the token limit -- a cut answer counts as not solved, so the points without them stand beside."""
from ai_serve_benchmark import costs


def _a(passed, tokens, seconds=None, finish="stop", timed=False, error=None):
    a = {"passed": passed, "tokens": tokens, "seconds": seconds or 1.0, "finish_reason": finish, "timed": timed}
    if error:
        a = {"error": error, "passed": False}
    return a


def _result(model, thinking, dims):
    return {"model": model, "thinking": thinking, "dimensions": {
        did: {"score": score, "items": {f"{did}/{i}": {"level": lv, "attempts": att, "why": "hand"}
                                        for i, (lv, att) in enumerate(items)}}
        for did, (score, items) in dims.items()}}


NO = _result("m.gguf", False, {
    "triage": (1.0, [(1, [_a(True, 100, 2.0, timed=True), _a(False, 120)]),
                     (2, [_a(False, 90), _a(False, 110)])]),
    "tables": (0.5, [(1, [_a(True, 300), _a(False, 200)])])})
TH = _result("m.gguf", True, {
    "triage": (1.5, [(1, [_a(True, 1000, 9.0, timed=True), _a(True, 1500)]),
                     (2, [_a(True, 8192, finish="length"), _a(False, 8192, finish="length")])]),
    "tables": (1.0, [(1, [_a(True, 900), _a(True, 1100), _a(False, 0, error="boom")])])})


def test_a_result_in_points_and_cost():
    s = costs.summary(TH, ["triage", "tables"])
    assert s["points"] == 2.5 and s["max"] == 6 and s["answers"] == 6          # the server error is left out
    assert s["tokens_per_answer"] == 1300 and s["seconds_per_answer"] == 9.0  # median; seconds only when alone
    assert s["cut"] == 2 and round(s["cut_share"], 3) == round(2 / 6, 3)
    # counted over the answers that finished: level 2 of triage has none left, so it gives nothing
    assert s["points_finished"] == 2.0


def test_with_and_without_thinking_side_by_side_on_shared_dimensions():
    other = _result("m.gguf", True, {"code": (2.0, [(1, [_a(True, 10)])])})
    rows = costs.pairs([NO, TH, other])
    assert len(rows) == 1
    r = rows[0]
    assert r["model"] == "m.gguf" and r["dimensions"] == ["tables", "triage"]
    assert r["off"]["points"] == 1.5 and r["on"]["points"] == 2.5 and r["gain"] == 1.0
    assert r["token_factor"] == round(1300 / 115, 1)                          # 1300 vs median of 100,120,90,110,300,200


def test_a_result_without_tokens_or_timed_answers_says_so():
    bare = _result("x", False, {"triage": (0.0, [(1, [{"passed": False}])])})
    s = costs.summary(bare, ["triage"])
    assert s["tokens_per_answer"] is None and s["seconds_per_answer"] is None and s["cut"] == 0
