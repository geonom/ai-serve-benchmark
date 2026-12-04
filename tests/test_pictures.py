"""Pictures made by a model (owner, 2026-12-04): a picture model gets a description, and what is checked is a fixed
list of yes/no questions about the picture -- is the word right, does the horse stand on the e ... The list is
ticked twice: by a person, blind (the page shows the pictures shuffled, without model names; the key is a separate
file), and by a vision model that answers the same questions as structured data. The count shows both and how often
they agree, so it is known how far the automatic ticks can be trusted. Nothing is judged for beauty."""
import base64
import json

from ai_serve_benchmark import pictures as P

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 64).decode()


def test_the_owners_task_and_its_list():
    task = next(t for t in P.TASKS if t["id"] == "kueche")
    for word in ("Küche", "Pferd", "Regenschirm", "Schlange", "Partyhut", "Polka"):
        assert word in task["prompt"]
    for word in ("Küche", "horse", "umbrella", "snake", "party hat", "polka"):
        assert word in task["prompt_en"]
    assert len(task["checks"]) >= 7 and len({c["id"] for c in task["checks"]}) == len(task["checks"])
    assert all(c["question"].endswith("?") for t in P.TASKS for c in t["checks"])


def images(url, body, headers, timeout):
    if body is None:
        return 404, {}
    if body["model"] == "broken":
        return 500, {"error": {"message": "no"}}
    return 200, {"data": [{"b64_json": PNG}], "model": body["model"]}


def test_every_model_draws_every_task_with_seeds_and_failures_are_kept_apart(tmp_path):
    asked, prompts = [], []

    def server(url, body, headers, timeout):
        if body is not None:
            asked.append((url.rsplit("/", 1)[-1], body["model"], body["seed"], body["response_format"]))
            prompts.append(body["prompt"])
        return images(url, body, headers, timeout)
    out = P.make("http://x", ["a", "broken"], tmp_path, transport=server, per_task=2)
    assert len(asked) == 2 * 2 * 2 * len(P.TASKS) and all(a[0] == "generations" and a[3] == "b64_json" for a in asked)
    assert {a[2] for a in asked} == {1, 2}
    assert len(out["pictures"]) == 4 * len(P.TASKS) and out["failed"] == {"broken": 4 * len(P.TASKS)}
    assert {p["lang"] for p in out["pictures"]} == {"de", "en"} and len({p["file"] for p in out["pictures"]}) == 4 * len(P.TASKS)
    assert sum("horse" in b for b in prompts) == 4 and sum("Pferd" in b for b in prompts) == 4
    for p in out["pictures"]:
        assert (tmp_path / p["file"]).read_bytes().startswith(b"\x89PNG") and p["model"] == "a"
    assert json.loads((tmp_path / "pictures.json").read_text(encoding="utf-8"))["pictures"] == out["pictures"]


def test_the_page_is_blind_shuffled_and_self_contained(tmp_path):
    out = P.make("http://x", ["model-one", "model-two"], tmp_path, transport=images, per_task=3)
    sheet, key = P.sheet(out, tmp_path, seed=1)
    assert "model-one" not in sheet and "model-two" not in sheet and "<script src" not in sheet and "http" not in sheet
    assert sheet.count("data:image/") == 0 and PNG[:40] in sheet            # pictures inside the page's data
    assert len(key["pictures"]) == 12 * len(P.TASKS) and all(k in sheet for k in key["pictures"])
    order = [v["model"] for v in key["pictures"].values()]
    assert order != sorted(order)
    assert P.sheet(out, tmp_path, seed=1)[1] == key != P.sheet(out, tmp_path, seed=2)[1]


def test_a_vision_model_answers_the_same_list_as_structured_data(tmp_path):
    out = P.make("http://x", ["a"], tmp_path, transport=images, per_task=1)
    _, key = P.sheet(out, tmp_path, seed=1)
    seen = []

    def vision(url, body, headers, timeout):
        if body is None:
            return 404, {}
        seen.append(body)
        props = body["response_format"]["json_schema"]["schema"]["properties"]
        return 200, {"choices": [{"message": {"content": json.dumps({k: True for k in props})}}]}
    ticks = P.look("http://x", "seer", key, tmp_path, transport=vision)
    assert len(seen) == 2 * len(P.TASKS)
    body = seen[0]
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert body["messages"][-1]["content"][0]["type"] == "image_url"
    schema = body["response_format"]["json_schema"]["schema"]
    assert all(v == {"type": "boolean"} for v in schema["properties"].values()) and schema["additionalProperties"] is False
    assert "model" not in body["messages"][-1]["content"][-1]["text"].lower()      # not told who drew it
    assert all(set(t["ticks"].values()) == {True} for t in ticks) and {t["picture"] for t in ticks} == set(key["pictures"])


def test_ticks_are_counted_per_model_and_person_and_vision_model_are_compared():
    key = {"pictures": {"x1": {"model": "a", "task": "kueche"}, "x2": {"model": "a", "task": "kueche"},
                        "x3": {"model": "b", "task": "kueche"}, }}
    ids = [c["id"] for c in P.TASKS[0]["checks"]]
    yes, no = {i: True for i in ids}, {i: False for i in ids}
    person = [{"picture": "x1", "ticks": yes}, {"picture": "x2", "ticks": dict(yes, **{ids[0]: False})},
              {"picture": "x3", "ticks": no}, {"picture": "zz", "ticks": yes}]
    c = P.count(key, person)
    assert c["models"]["a"]["pictures"] == 2 and c["models"]["a"]["met"] == 2 * len(ids) - 1
    assert c["models"]["a"]["of"] == 2 * len(ids) and c["models"]["b"]["met"] == 0
    assert c["models"]["a"]["checks"][ids[0]] == {"met": 1, "of": 2} and c["missing"] == 0
    seer = [{"picture": "x1", "ticks": yes}, {"picture": "x2", "ticks": yes}, {"picture": "x3", "ticks": no}]
    both = P.count(key, person, seer)
    assert both["agreement"]["same"] == 3 * len(ids) - 1 and both["agreement"]["of"] == 3 * len(ids)
    assert both["agreement"]["checks"][ids[0]] == {"same": 2, "of": 3}
    assert P.count(key, person[:1])["missing"] == 2


def test_german_and_english_are_counted_apart():
    key = {"pictures": {"x1": {"model": "a", "task": "theke", "lang": "de"}, "x2": {"model": "a", "task": "theke", "lang": "en"}}}
    ids = [c["id"] for c in P.TASKS[1]["checks"]]
    c = P.count(key, [{"picture": "x1", "ticks": {i: True for i in ids}}, {"picture": "x2", "ticks": {i: False for i in ids}}])
    assert c["models"]["a [de]"]["met"] == len(ids) and c["models"]["a [en]"]["met"] == 0


def test_models_that_take_positions_get_a_third_version_with_a_layout(tmp_path):
    bodies = []

    def server(url, body, headers, timeout):
        if body is None:
            return (200, {"data": [{"id": "placer", "layout": True}, {"id": "plain"}]}) if url.endswith("/models") \
                else (404, {})
        bodies.append(body)
        return images(url, body, headers, timeout)
    out = P.make("http://x", ["placer", "plain"], tmp_path, transport=server, per_task=1)
    n = len(P.TASKS)
    assert len(bodies) == 3 * n + 2 * n
    laid = [b for b in bodies if "layout" in b]
    assert len(laid) == n and all(b["model"] == "placer" for b in laid)
    assert {p["lang"] for p in out["pictures"] if p["model"] == "placer"} == {"de", "en", "layout"}
    for task in P.TASKS:
        for e in task["layout"]:
            left, top, right, bottom = e["box"]
            assert 0 <= left < right <= 1 and 0 <= top < bottom <= 1 and e["kind"] in ("object", "character", "text")
            assert (e["kind"] == "text") == ("text" in e) and e["caption"]
    kueche = P.TASKS[0]["layout"]
    word = next(e for e in kueche if e["kind"] == "text")
    horse, woman, snake = (next(e for e in kueche if k in e["caption"]) for k in ("horse", "woman", "snake"))
    assert word["text"] == "Küche" and snake["box"][2] <= word["box"][0]            # the snake left of the K
    assert horse["box"][3] <= word["box"][1] + 0.03 and woman["box"][1] >= word["box"][3]   # on top / below


def test_a_folder_filled_in_two_goes_keeps_the_other_models_pictures(tmp_path):
    P.make("http://x", ["a", "b"], tmp_path, transport=images, per_task=1)
    out = P.make("http://x", ["b", "c"], tmp_path, transport=images, per_task=2)
    per = {m: sum(p["model"] == m for p in out["pictures"]) for m in "abc"}
    assert per == {"a": 2 * len(P.TASKS), "b": 4 * len(P.TASKS), "c": 4 * len(P.TASKS)}


def test_the_gallery_shows_every_picture_with_its_description_and_every_tick(tmp_path):
    out = P.make("http://x", ["model<b>one"], tmp_path, transport=images, per_task=1)
    _, key = P.sheet(out, tmp_path, seed=1)
    ids = {t["id"]: [c["id"] for c in t["checks"]] for t in P.TASKS}
    person = [{"picture": pid, "ticks": {c: True for c in ids[p["task"]]}} for pid, p in key["pictures"].items()]
    seer = [{"picture": pid, "ticks": {c: False for c in ids[p["task"]]}} for pid, p in key["pictures"].items()]
    page = P.gallery(key, tmp_path, {"a person": person, "seer-model": seer})
    assert page.count("data:image/") == len(key["pictures"]) and "model&lt;b&gt;one" in page and "model<b>one" not in page
    assert "a person: yes" in page and "seer-model: no" in page and "Pferd" in page and "horse" in page
    assert "give the same answer in 0 of" in page and "<script" not in page and "http" not in page
