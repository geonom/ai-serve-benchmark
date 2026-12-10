"""The relay (relay.py): the same case asked directly, and handed through three fresh sessions -- a handover note, a
plan with a data table, the work from those files alone. Each stage starts empty: what reaches the next one is only
what the last one wrote."""
import json

from ai_serve_benchmark import cases, lang, relay

CASE = "tables/leicht-rohstoffkosten-charge"


def _case():
    return next(it for it in cases.load("tables") if it.id == CASE)


class Server:
    """Answers each stage by what its system prompt asks for; records every request."""

    def __init__(self, final=None):
        self.bodies, self.final = [], final

    def __call__(self, url, body, headers, timeout):
        self.bodies.append(body)
        system = body["messages"][0]["content"]
        if system.startswith(relay.text("handover_system")[:40]):
            out = "# handover.md\nGoal: the batch cost. Figures: copied. HANDOVER-MARK"
        elif system.startswith(relay.text("plan_system")[:40]):
            out = "```markdown\n# plan.md\n1. add up PLAN-MARK\n```\n\n```csv\nitem,qty\nflour,3\n```"
        else:
            out = json.dumps(self.final if self.final is not None else _case().expected)
        return 200, {"choices": [{"message": {"role": "assistant", "content": out}, "finish_reason": "stop"}],
                     "usage": {"completion_tokens": 7, "prompt_tokens": 50}}


def test_each_stage_sees_only_what_the_one_before_wrote(tmp_path):
    srv = Server()
    it = _case()
    r = relay.run("http://x", "m.gguf", cases_by_dim={"tables": [it]}, runs=1, out_dir=tmp_path, transport=srv)
    hand, plan, work, direct = None, None, None, None
    for b in srv.bodies:
        s = b["messages"][0]["content"]
        if s.startswith(relay.text("handover_system")[:40]):
            hand = b
        elif s.startswith(relay.text("plan_system")[:40]):
            plan = b
        elif "HANDOVER-MARK" in json.dumps(b):
            work = b
        else:
            direct = b
    doc = it.user[:200]
    said = lambda b: b["messages"][0]["content"] + b["messages"][1]["content"]
    assert doc in said(hand) and doc in said(direct)
    assert doc not in said(plan) and doc not in said(work)
    assert "HANDOVER-MARK" in json.dumps(plan) and "PLAN-MARK" in json.dumps(work) and "flour,3" in json.dumps(work)
    assert all(len(b["messages"]) == 2 for b in srv.bodies)           # every stage a fresh session
    assert work["messages"][0]["content"] == it.system and "response_format" in work and "response_format" in direct
    run = r["cases"][CASE]["runs"][0]
    assert run["direct"]["passed"] and run["relay"]["passed"]
    assert run["relay"]["files"]["data.csv"].strip() == "item,qty\nflour,3"
    assert r["summary"]["tables"] == {"direct": [1, 1], "relay": [1, 1]}
    assert list(tmp_path.glob("*.json"))                               # written as it goes


def test_a_wrong_end_answer_fails_only_the_relay(tmp_path):
    expected = _case().expected
    wrong = {k: (v + 1 if isinstance(v, (int, float)) and not isinstance(v, bool) else v) for k, v in expected.items()}
    srv = Server(final=wrong)

    def both(url, body, headers, timeout):     # the direct answer right, the relay's last stage wrong
        status, answer = srv(url, body, headers, timeout)
        system = body["messages"][0]["content"]
        if system == _case().system and "HANDOVER-MARK" not in json.dumps(body):
            answer["choices"][0]["message"]["content"] = json.dumps(expected)
        return status, answer
    r = relay.run("http://x", "m.gguf", cases_by_dim={"tables": [_case()]}, runs=1, out_dir=tmp_path, transport=both)
    assert r["summary"]["tables"] == {"direct": [1, 1], "relay": [0, 1]}


def test_english_stages_are_asked_in_english():
    lang.use("en")
    try:
        assert relay.text("handover_system").startswith("You are handing")
    finally:
        lang.use("de")
    assert relay.text("handover_system").startswith("Du gibst")


def test_notes_are_written_without_thinking_and_a_cut_stage_is_named(tmp_path):
    # found 2026-12-10: with thinking on (documents, tables) Qwen3.8 thought through the 8192 tokens while writing
    # the handover in 4 of 5 runs -- the note stayed empty. Notes are written without thinking; the work is asked
    # like a direct answer; a stage cut off by the limit is named in the run
    srv = Server()

    def cut(url, body, headers, timeout):
        status, answer = srv(url, body, headers, timeout)
        if body["messages"][0]["content"].startswith(relay.text("plan_system")[:40]):
            answer["choices"][0]["finish_reason"] = "length"
        return status, answer
    r = relay.run("http://x", "m.gguf", cases_by_dim={"tables": [_case()]}, runs=1, out_dir=tmp_path, transport=cut)
    think = {}
    for b in srv.bodies:
        s = b["messages"][0]["content"]
        stage = ("handover" if s.startswith(relay.text("handover_system")[:40]) else
                 "plan" if s.startswith(relay.text("plan_system")[:40]) else
                 "work" if "HANDOVER-MARK" in json.dumps(b) else "direct")
        think[stage] = b["chat_template_kwargs"]["enable_thinking"]
    assert think == {"direct": True, "handover": False, "plan": False, "work": True}     # tables thinks
    assert r["cases"][CASE]["runs"][0]["relay"]["cut"] == ["plan"]


def test_the_check_variant_has_a_fresh_session_complete_the_handover_against_the_documents(tmp_path):
    # variant 2 (owner 2026-12-10): a general second look, no hint at what matters -- a fresh session gets the
    # documents and the draft, goes through the documents section by section and returns the completed handover
    srv = Server()

    def with_check(url, body, headers, timeout):
        if body["messages"][0]["content"].startswith(relay.text("check_system")[:40]):
            srv.bodies.append(body)
            return 200, {"choices": [{"message": {"role": "assistant", "content": "CHECKED HANDOVER-MARK plus"},
                                      "finish_reason": "stop"}], "usage": {"completion_tokens": 9}}
        return srv(url, body, headers, timeout)
    it = _case()
    r = relay.run("http://x", "m.gguf", cases_by_dim={"tables": [it]}, runs=1, out_dir=tmp_path, transport=with_check,
                  variant="check")
    check = next(b for b in srv.bodies if b["messages"][0]["content"].startswith(relay.text("check_system")[:40]))
    plan = next(b for b in srv.bodies if b["messages"][0]["content"].startswith(relay.text("plan_system")[:40]))
    assert it.user[:200] in check["messages"][1]["content"] and "HANDOVER-MARK" in check["messages"][1]["content"]
    assert check["chat_template_kwargs"]["enable_thinking"] is False
    assert "CHECKED" in plan["messages"][1]["content"]            # the plan works from the completed handover
    run = r["cases"][CASE]["runs"][0]["relay"]
    assert run["files"]["handover.md"].startswith("CHECKED") and "draft.md" in run["files"]
    assert r["variant"] == "check" and list(tmp_path.glob("*-relay-check-de.json"))


def test_without_direct_only_the_relay_is_asked(tmp_path):
    # owner 2026-12-10: the direct answers of these cases are measured already (quick test, earlier relay runs) --
    # a further variant asks only the relay
    srv = Server()
    r = relay.run("http://x", "m.gguf", cases_by_dim={"tables": [_case()]}, runs=1, out_dir=tmp_path, transport=srv,
                  direct=False)
    assert len(srv.bodies) == 3 and not any(b["messages"][0]["content"] == _case().system and "HANDOVER-MARK" not in
                                            json.dumps(b) for b in srv.bodies)
    run = r["cases"][CASE]["runs"][0]
    assert run["direct"] is None and run["relay"]["passed"] and r["summary"]["tables"]["direct"] == [0, 0]
