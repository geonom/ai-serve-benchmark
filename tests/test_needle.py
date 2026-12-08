"""One line in a long text: where the notes stand, what is asked, how it is scored, and the page."""
import json
from pathlib import Path

from ai_serve_benchmark import needle, site


def _rows(c):
    lines = c["user"].split("\n\n")[0].split("\n")[1:]
    out = []
    for line in lines:
        parts = line.split(" | ")
        amount, rest = parts[3].split(" × ")
        sort, size, _ = rest.rsplit(" ", 2)
        out.append({"number": parts[1], "shop": parts[2].replace("Konditorei ", ""), "amount": int(amount),
                    "sort": sort, "size": int(size), "tour": int(parts[4].split()[1])})
    return out


def _asked(c):
    out = []
    for line in c["user"].split("FRAGE:")[1].split("\n")[1:]:
        shop, rest, tour = line.split(". ", 1)[1].split(", ")
        sort, size, _ = rest.rsplit(" ", 2)
        out.append({"shop": shop.replace("Konditorei ", ""), "sort": sort, "size": int(size), "tour": int(tour.split()[1])})
    return out


def test_one_row_fits_all_four_things_many_fit_three_and_it_stands_where_the_setting_says():
    for setting, low, high in (("start", 0.0, 0.06), ("middle", 0.45, 0.55), ("end", 0.94, 1.0)):
        c = needle.case(setting, 1, 60000)
        rows, (q,) = _rows(c), _asked(c)
        fits = [i for i, r in enumerate(rows) if all(r[k] == q[k] for k in q)]
        assert len(fits) == 1 and low <= fits[0] / len(rows) <= high and c["where"] == [setting]
        assert c["expected"] == [{"bestellung": rows[fits[0]]["number"], "stueck": rows[fits[0]]["amount"]}]
        near = [i for i, r in enumerate(rows) if sum(r[k] == q[k] for k in q) == 3]
        assert len(near) == needle.NEAR == c["near"][0]                 # as many look-alikes before the row as after
        assert sum(i < fits[0] for i in near) == sum(i > fits[0] for i in near) == needle.NEAR // 2
        assert rows[fits[0]]["number"] not in c["user"].split("FRAGE:")[1]      # the number is not given away
        assert len({r["number"] for r in rows}) == len(rows)


def test_with_three_deliveries_every_place_holds_one_asked_in_another_order_and_the_log_is_new_each_run():
    orders = set()
    for run in (1, 2, 3, 4):
        c = needle.case("all", run, 60000)
        rows, asked = _rows(c), _asked(c)
        assert sorted(c["where"]) == ["end", "middle", "start"] and len(c["expected"]) == 3
        for q, want, place in zip(asked, c["expected"], c["where"]):
            fits = [i for i, r in enumerate(rows) if all(r[k] == q[k] for k in q)]
            assert len(fits) == 1 and rows[fits[0]]["number"] == want["bestellung"]
            assert abs(fits[0] / len(rows) - needle.WHERE[place]) < 0.05
        orders.add(tuple(c["where"]))
    assert len(orders) > 1
    assert needle.case("all", 1, 60000)["user"] != needle.case("all", 2, 60000)["user"]
    assert needle.case("all", 1, 60000)["user"] == needle.case("all", 1, 60000)["user"]


def test_all_asked_rows_must_be_right_in_the_order_asked_and_the_missed_place_is_kept():
    exp = [{"bestellung": "KW-11111", "stueck": 8}, {"bestellung": "KW-22222", "stueck": 2}]
    where = ["end", "start"]
    assert needle.judge(exp, where, json.dumps({"lieferungen": exp}))["passed"]
    j = needle.judge(exp, where, json.dumps({"lieferungen": [exp[0], dict(exp[1], stueck=3)]}))
    assert not j["passed"] and j["hits"] == {"end": True, "start": False}
    assert not needle.judge(exp, where, json.dumps({"lieferungen": exp[::-1]}))["passed"]
    assert not needle.judge(exp, where, json.dumps({"lieferungen": exp[:1]}))["passed"]
    assert not needle.judge(exp, where, json.dumps({"lieferungen": exp + exp[:1]}))["passed"]
    assert not needle.judge(exp, where, "not json")["passed"]


def _server(sent, context_length=131072, find=("start", "end")):
    def transport(url, body, headers, timeout):
        if url.endswith("/api/version"):
            return 200, {"version": 1, "gpus": [{"index": 1, "name": "NVIDIA GeForce RTX 4060 Ti", "total": 16380}]}
        if url.endswith("/v1/llm/models"):
            return 200, {"models": [{"id": "m.gguf", "context_length": context_length}]}
        if url.endswith("/api/status"):
            return 200, {"instances": [{"model": "/x/m.gguf", "gpu_ids": [1], "ctx_size": 32000, "parallel": 1}]}
        if body["max_tokens"] == 1:                # the short request that measures characters per token
            return 200, {"choices": [{"message": {"role": "assistant", "content": ""}}],
                         "usage": {"prompt_tokens": len(body["messages"][0]["content"]) // 3}}
        sent.append(body)
        c = {"user": body["messages"][1]["content"]}
        rows, entries = _rows(c), []
        for q in _asked(c):                       # this stand-in overlooks what stands in the middle
            i = next(k for k, r in enumerate(rows) if all(r[key] == q[key] for key in q))
            place = "start" if i < len(rows) / 3 else "middle" if i < 2 * len(rows) / 3 else "end"
            entries.append({"bestellung": rows[i]["number"], "stueck": rows[i]["amount"] + (0 if place in find else 1)})
        answer = {"lieferungen": entries}
        return 200, {"choices": [{"message": {"role": "assistant", "content": json.dumps(answer)}}],
                     "usage": {"prompt_tokens": sum(len(m["content"]) for m in body["messages"]) // 3}}
    return transport


def test_a_run_asks_each_setting_alone_in_a_32k_context_and_counts_per_place(tmp_path):
    sent = []
    r = needle.measure("http://x", "m.gguf", tmp_path / "needle", runs=3, gpu="1", transport=_server(sent))
    assert len(sent) == 12
    for b in sent:
        assert b["ctx_size"] == 32000 and b["parallel"] == 1 and b["gpu_id"] == 1
        assert b["chat_template_kwargs"] == {"enable_thinking": False} and b.get("temperature") != 0
    got = {k: (v["passed"], v["runs"]) for k, v in r["settings"].items()}
    assert got == {"start": (3, 3), "middle": (0, 3), "end": (3, 3), "all": (0, 3)}
    assert needle.place_hits(r) == {"start": (3, 3), "middle": (0, 3), "end": (3, 3)}
    assert 29000 < r["settings"]["end"]["attempts"][-1]["prompt_tokens"] < 31000


def test_a_model_with_a_smaller_context_is_not_asked(tmp_path):
    sent = []
    r = needle.measure("http://x", "m.gguf", tmp_path, runs=2, transport=_server(sent, context_length=8192))
    assert not sent and "smaller" in r["error"]


def test_the_page_explains_the_context_and_shows_every_answer(tmp_path):
    needle.measure("http://x", "m.gguf", tmp_path / "needle", runs=2, transport=_server([]))
    out = site.build([], tmp_path / "site", (), needle.load(tmp_path))
    page = (out / "needle.html").read_text(encoding="utf-8")
    assert "<b>context</b>" in page and "the row stands in the middle" in page and "RTX 4060 Ti" in page
    assert "the one in the middle in 0" in page and "lieferungen" in page
    assert "needle.html" in (out / "index.html").read_text(encoding="utf-8")


def test_with_tools_the_model_may_search_its_text_and_then_answers_in_the_same_form(tmp_path):
    """The stand-in searches once for the first thing asked and then answers as before: the search is offered on
    the text the model was given, the closing request has the schema and no tools."""
    sent, plain = [], _server([])

    def transport(url, body, headers, timeout):
        if body and "tools" in body:
            sent.append(body)
            if body["messages"][-1]["role"] == "tool":
                return 200, {"choices": [{"message": {"role": "assistant", "content": "Gefunden."}}]}
            return 200, {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
                {"id": "1", "function": {"name": "suchen", "arguments": json.dumps({"zeichenfolge": "Tour"})}}]}}]}
        if body and body.get("response_format"):
            # the model's last words stay before the request for the form: the turns alternate (Mistral's template)
            assert [m["role"] for m in body["messages"][-3:-1]] == ["tool", "assistant"] and "tools" not in body
            assert body["messages"][-1]["role"] == "user" and "genau diesem Feld" in body["messages"][-1]["content"]
            body = dict(body, messages=body["messages"][:2])
        return plain(url, body, headers, timeout)
    r = needle.measure("http://x", "m.gguf", tmp_path / "needle", runs=1, transport=transport, tools=True)
    assert r["tools"] and Path(r["file"]).name.startswith("needle-tools-")
    assert r["context"] == needle.CONTEXT + needle.TOOL_ROOM and sent[0]["ctx_size"] == r["context"]
    assert {k: v["passed"] for k, v in r["settings"].items()} == {"start": 1, "middle": 0, "end": 1, "all": 0}
    a = r["settings"]["start"]["attempts"][0]
    assert a["calls"][0]["name"] == "suchen" and a["calls"][0]["result"]["treffer"] > 30
    assert len(a["calls"][0]["result"]["zeilen"]) == 30
    assert [t["function"]["name"] for t in sent[0]["tools"]] == ["suchen", "lesen"]
    assert "sechs Runden" in sent[0]["messages"][0]["content"]
    assert "JSON" not in sent[0]["messages"][0]["content"]      # the answer's form only comes at the end
    assert needle.load(tmp_path) == [] and len(needle.load(tmp_path, tools=True)) == 1      # kept apart
