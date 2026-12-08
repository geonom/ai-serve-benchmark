"""A page made from a brief: what can be measured about it, and the blind comparison of two pages."""
import json

import pytest

from ai_serve_benchmark import pages, sandbox, texts
from ai_serve_benchmark import world as W

pytestmark = pytest.mark.skipif(bool(sandbox.available()), reason=sandbox.available() or "")


@pytest.fixture(scope="module")
def box():
    with sandbox.Sandbox() as b:
        yield b


def _ok(result):
    return {c["check"]: c["ok"] for c in result["checks"]}


def test_a_page_with_everything_passes_every_check_and_is_drawn_twice(box):
    w = W.World(1)
    r = pages.check(pages.reference(w), pages.brief(w), box)
    assert all(_ok(r).values()), r["checks"]
    assert len(r["checks"]) == len(pages.CHECKS) + 1 and r["outside"] == 0
    assert all(len(r["shots"][k]) > 2000 for k in ("screen", "phone"))


def test_what_is_missing_or_broken_fails_its_own_check(box):
    w = W.World(1)
    b, good = pages.brief(w), pages.reference(w)
    first = b["cakes"][0][0]
    assert not _ok(pages.check(good.replace(f"<li>{first}", "<li>Sorte"), b, box))["all cakes with their prices are shown"]
    r = _ok(pages.check(good.replace('href="#handwerk"', 'href="#nirgends"'), b, box))
    assert not r["the navigation leads to each of the three sections"] and r["the form hands over what was typed"]
    r = _ok(pages.check(good.replace("plz: p.value", "plz: ''"), b, box))
    assert not r["the form hands over what was typed"] and r["all cakes with their prices are shown"]
    r = _ok(pages.check(good.replace("max-width:60rem", "width:900px"), b, box))
    assert not r["on a phone nothing sticks out sideways and the form works"]
    r = _ok(pages.check(good.replace("<h1>", "<h1 style='margin-top:-30px'>"), b, box))
    assert not r["nothing lies on top of something else (screen)"]
    r = pages.check(good.replace("</footer>", "<img src='https://example.org/a.png'></footer>"), b, box)
    assert not _ok(r)["nothing is loaded from outside"] and r["outside"] == 1
    assert not any(_ok(pages.check("<script>for(;;){}</script>", b, box)).values())


def test_the_brief_asks_for_what_is_checked_and_names_no_technique():
    b = pages.brief(W.World(1))
    for word in pages.SECTIONS + (pages.BUTTON, pages.ADDRESS, pages.PHONE_NUMBER, "Cashewkerne", "kernweissSenden"):
        assert word in b["user"]
    assert all(n in b["user"] for n, _ in b["cakes"])
    for word in ("CSS", "flex", "<", "anchor", "id="):
        assert word not in b["user"]


def test_models_write_pages_they_are_checked_and_compared_blind_with_room_for_a_comment(tmp_path, box):
    w = W.World(1)
    good = pages.reference(w)

    def server(url, body, headers, timeout):
        assert body["chat_template_kwargs"] == {"enable_thinking": False} and body.get("temperature") != 0
        if body["model"] == "down":
            return 500, {"error": {"message": "no"}}
        html = good if body["model"] != "b" else good.replace('href="#handwerk"', 'href="#x"')
        return 200, {"choices": [{"message": {"role": "assistant", "content": f"```html\n{html}\n```"},
                                  "finish_reason": "stop"}]}
    saved = pages.write("http://x", ["a", "b", "c", "down"], tmp_path / "pages.json", transport=server, box=box)
    by = {p["model"]: p for p in saved["pages"]}
    assert all(c["ok"] for c in by["a"]["checks"]) and "error" in by["down"]
    assert [c["check"] for c in by["b"]["checks"] if not c["ok"]] == ["the navigation leads to each of the three sections"]
    assert "navigation" in pages.report(saved) and "down" in pages.report(saved)
    made = pages.pairs(saved)
    assert len(made["pairs"]) == 3 and made["unpaired"][0]["models"] == ["down"]
    sides = [(p["left"]["model"], p["right"]["model"]) for p in made["pairs"]]
    for m in "abc":
        assert abs(sum(l == m for l, _ in sides) - sum(r == m for _, r in sides)) <= 1
    html = pages.page(made, saved)
    data = json.loads(html.split("id=data>")[1].split("</script>")[0])
    assert len(data["shots"]) == 3 and "id=why" in html and "On a phone" in html
    for name in ("\"a\"", "\"b\"", "\"c\"", "model"):
        assert name not in html.split("id=data>")[1].split("</script>")[0]
    key = texts.key(made)
    s = texts.summary(key, [{"pair": "p001", "choice": "left", "comment": "wirkt ehrlicher"}])
    assert s["votes"] == 1 and s["comments"][0]["comment"] == "wirkt ehrlicher"
