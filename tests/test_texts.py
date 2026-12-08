"""Texts written for people (a newsletter, a reply to a complaint ...) are not scored by a rule or by a model: a
person compares two texts blind. What must hold (owner, 2026-12-04: position and length bias as small as possible):

- a pair shows two models' texts for the same task; the page holds no model name -- the key is a separate file;
- length: every task names a length; only texts inside it are compared, and the two of a pair differ by at most
  MAX_LENGTH_GAP; texts outside are counted per model, not shown;
- position: over all pairs every model stands left as often as right (one apart at most), the order is shuffled;
- the same input and seed give the same pairs;
- votes are counted per model, with the share of "left" choices shown as a check on the rater's position bias."""
import json

from ai_serve_benchmark import texts as T
from ai_serve_benchmark import world as W


def text(model, task="newsletter", n=100, sample=1):
    return {"task": task, "model": model, "sample": sample, "text": " ".join(["Wort"] * n)}


def test_words_are_counted_and_the_tasks_name_their_length():
    assert T.words("Guten Tag,\n\nzwei  Kuchen – 26 cm.") == 6
    tasks = T.tasks(W.World(1))
    assert 3 <= len(tasks) <= 5 and len({t["id"] for t in tasks}) == len(tasks)
    for t in tasks:
        assert f"{t['min_words']} bis {t['max_words']} Wörter" in t["prompt"] and t["brief"]
    assert T.tasks(W.World(1)) == T.tasks(W.World(1)) != T.tasks(W.World(2))


def test_a_pair_is_two_models_on_one_task_with_about_the_same_length():
    got = [text("a", n=100), text("b", n=104), text("c", n=96), text("a", "reply", 90), text("b", "reply", 118)]
    made = T.pairs(got, T.tasks(W.World(1)), seed=1)
    for p in made["pairs"]:
        assert p["left"]["model"] != p["right"]["model"] and p["left"]["task"] == p["right"]["task"] == p["task"]
        a, b = T.words(p["left"]["text"]), T.words(p["right"]["text"])
        assert abs(a - b) <= T.MAX_LENGTH_GAP * max(a, b)
    assert sorted(tuple(sorted((p["left"]["model"], p["right"]["model"]))) for p in made["pairs"]) == \
        [("a", "b"), ("a", "c"), ("b", "c")]                       # reply: 90 vs 118 words are too far apart
    assert made["unpaired"] == [{"task": "reply", "models": ["a", "b"], "why": "lengths too far apart"}]


def test_texts_outside_the_length_asked_for_are_counted_not_shown():
    got = [text("a", n=100), text("b", n=300), text("b", n=101, sample=2), text("c", n=20)]
    made = T.pairs(got, T.tasks(W.World(1)), seed=1)
    assert made["outside_length"] == {"b": 1, "c": 1}
    assert [sorted((p["left"]["model"], p["right"]["model"])) for p in made["pairs"]] == [["a", "b"]]
    assert all(T.words(side["text"]) <= 120 for p in made["pairs"] for side in (p["left"], p["right"]))


def test_of_several_samples_the_two_closest_in_length_are_paired():
    got = [text("a", n=85), text("a", n=110, sample=2), text("b", n=112), text("b", n=118, sample=2)]
    (p,) = T.pairs(got, T.tasks(W.World(1)), seed=1)["pairs"]
    assert {T.words(p["left"]["text"]), T.words(p["right"]["text"])} == {110, 112}


def test_every_model_stands_left_as_often_as_right_and_the_order_is_shuffled():
    models = ["a", "b", "c", "d"]
    got = [text(m, t["id"], 100) for m in models for t in T.tasks(W.World(1))]
    for seed in range(1, 12):
        made = T.pairs(got, T.tasks(W.World(1)), seed=seed)["pairs"]
        for m in models:
            left = sum(p["left"]["model"] == m for p in made)
            right = sum(p["right"]["model"] == m for p in made)
            assert abs(left - right) <= 1, (seed, m, left, right)
    one, again, other = (T.pairs(got, T.tasks(W.World(1)), seed=s)["pairs"] for s in (1, 1, 2))
    assert one == again != other
    assert [p["task"] for p in one] != sorted(p["task"] for p in one)       # not task after task


def test_the_page_names_no_model_and_the_key_is_apart():
    got = [text("gemma-4-12b", n=100), text("Qwen3.5-4B", n=100)]
    made = T.pairs(got, T.tasks(W.World(1)), seed=1)
    page, key = T.page(made, T.tasks(W.World(1))), T.key(made)
    assert "gemma" not in page and "Qwen" not in page and "<script src" not in page and "http" not in page
    (pid,) = key["pairs"]
    assert set(key["pairs"][pid]) == {"left", "right", "task"} and pid in page
    assert {key["pairs"][pid]["left"], key["pairs"][pid]["right"]} == {"gemma-4-12b", "Qwen3.5-4B"}


def test_text_is_shown_plain_so_formatting_does_not_give_the_model_away():
    assert T.plain("## Neu!\n\n**Mango** ist *da* – `jetzt`.\n\n\n- Punkt") == "Neu!\n\nMango ist da – jetzt.\n\nPunkt"
    page = T.page(T.pairs([text("a"), dict(text("b"), text="<b>x</b> " + "Wort " * 99)], T.tasks(W.World(1)), 1),
                  T.tasks(W.World(1)))
    assert "<b>x</b>" not in page                                   # a model's text never becomes markup


def test_votes_are_counted_per_model_with_the_raters_share_of_left():
    key = {"pairs": {"p1": {"left": "a", "right": "b", "task": "t"}, "p2": {"left": "b", "right": "a", "task": "t"},
                     "p3": {"left": "a", "right": "c", "task": "u"}}}
    votes = [{"pair": "p1", "choice": "left"}, {"pair": "p2", "choice": "right"}, {"pair": "p3", "choice": "equal"},
             {"pair": "nope", "choice": "left"}, {"pair": "p3", "choice": "sideways"}]
    s = T.summary(key, votes)
    assert s["models"]["a"] == {"better": 2, "worse": 0, "equal": 1, "compared": 3}
    assert s["models"]["b"] == {"better": 0, "worse": 2, "equal": 0, "compared": 2}
    assert s["models"]["c"] == {"better": 0, "worse": 0, "equal": 1, "compared": 1}
    assert s["votes"] == 3 and s["left_chosen"] == 1 and s["right_chosen"] == 1 and s["missing"] == 0
    assert T.summary(key, votes[:1])["missing"] == 2


def test_writing_asks_every_model_for_every_task_and_keeps_what_came_back(tmp_path):
    asked = []

    def server(url, body, headers, timeout):
        if body is None:
            return 404, {}
        asked.append((body["model"], body["seed"], body["chat_template_kwargs"]["enable_thinking"]))
        if body["model"] == "broken":
            return 500, {"error": {"message": "no"}}
        return 200, {"choices": [{"message": {"content": "Ein Text. " * 50}, "finish_reason": "stop"}]}
    out = T.write("http://x", ["m1", "broken"], tmp_path / "texts.json", transport=server, samples=2)
    n = len(T.tasks(W.World(1)))
    assert len(asked) == 2 * 2 * n and all(not thinking for _, _, thinking in asked)
    saved = json.loads((tmp_path / "texts.json").read_text(encoding="utf-8"))
    assert len(saved["texts"]) == 2 * n and {t["model"] for t in saved["texts"]} == {"m1"}
    assert saved["failed"] == {"broken": 2 * n} and out["world_seed"] == 1


def test_a_vote_may_say_why_and_the_summary_keeps_it_with_its_pair():
    key = {"pairs": {"p1": {"left": "a", "right": "b", "task": "t1"}, "p2": {"left": "b", "right": "a", "task": "t2"},
                     "p3": {"left": "a", "right": "b", "task": "t1"}}}
    votes = [{"pair": "p1", "choice": "left", "comment": " klingt weniger nach Werbung "},
             {"pair": "p2", "choice": "equal", "comment": "beide zu lang"}, {"pair": "p3", "choice": "right"},
             {"pair": "p9", "choice": "left", "comment": "unknown pair"}, {"pair": "p3", "choice": "right", "comment": 5}]
    s = T.summary(key, votes)
    assert s["votes"] == 3 and s["comments"] == [
        {"pair": "p1", "task": "t1", "choice": "left", "comment": "klingt weniger nach Werbung", "better": "a",
         "worse": "b"},
        {"pair": "p2", "task": "t2", "choice": "equal", "comment": "beide zu lang", "better": None, "worse": None}]
    text = T.report(s, key)
    assert "klingt weniger nach Werbung" in text and "a over b" in text
    page = T.page({"pairs": [], "unpaired": [], "outside_length": {}}, [])
    assert "id=why" in page and "comment" in page
