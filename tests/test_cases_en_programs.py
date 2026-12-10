"""The English cases whose answer is a program (code, java, webpage, game; cases_en/, lang.py): each solution passes
its tests in the dimension's box the same way the German ones do (test_cases.py), and what is given as it is today
does not. Run in English: the boxes then speak to the English names (whitecrumbSend, window.gameState(), `// File:`)."""
import pytest

from ai_serve_benchmark import cases, lang


@pytest.fixture(autouse=True)
def english():
    lang.use("en")
    yield
    lang.use("de")


def _load(dim):
    if not (cases.ROOT_EN / dim).is_dir() or not list((cases.ROOT_EN / dim).glob("*.case")):
        pytest.skip(f"no English {dim} cases yet")
    return cases.load(dim)


def test_the_english_code_cases_pass_their_tests_in_the_sandbox():
    from ai_serve_benchmark import sandbox
    from ai_serve_benchmark.dimensions import code
    if sandbox.available():
        pytest.skip(sandbox.available())
    items = _load("code")
    assert len({it.system for it in items}) == 1
    with sandbox.Sandbox() as box:
        for it in items:
            assert it.expected == {"tests_passed": len(it.tests)}, it.id
            r = code.check(it, "```js\n" + it.reference + "\n```", box)
            assert r["passed"], (it.id, r)
        broken = next(it for it in items if "reparieren" in it.id)
        given = broken.user.split("```js\n")[1].split("```")[0]
        assert not code.check(broken, "```js\n" + given + "```", box)["passed"]


def test_the_english_java_cases_pass_and_their_bugs_fail():
    from ai_serve_benchmark import javabox
    from ai_serve_benchmark.dimensions import java
    if javabox.available():
        pytest.skip(javabox.available())
    items = _load("java")
    assert len({it.system for it in items}) == 1
    for it in items:
        assert {t["call"] for t in it.tests} <= set(java.CASE_TESTS_EN), it.id
        assert java.check(it, it.reference)["passed"], it.id
        assert not java.check(it, "```java\n// File: Reply.java\n" + java.changed(it.user)["Reply.java"] + "```")[
            "passed"], it.id                                # an answer that changes nothing that matters
        for hint in ("(more)", "a moment", "reached", "own requestId", "at the same time", "simultaneous"):
            assert hint not in it.user.split("This is what is reported:")[0], (it.id, hint)


def test_the_english_webpage_cases_pass_with_their_page_and_not_with_todays():
    from ai_serve_benchmark import sandbox
    from ai_serve_benchmark.dimensions import webpage
    if sandbox.available():
        pytest.skip(sandbox.available())
    items = _load("webpage")
    assert len({it.system for it in items}) == 1
    today = webpage.original(webpage.FIXED_CASE_EN)
    with sandbox.Sandbox() as box:
        for it in items:
            assert {t["call"] for t in it.tests} <= {c[0] for c in webpage.CHECKS}, it.id
            r = webpage.check(it, "```html\n" + it.reference + "\n```", box)
            assert r["passed"], (it.id, r["checks"])
            assert not webpage.check(it, "```html\n" + today + "\n```", box)["passed"], it.id


def test_the_english_game_cases_pass_every_check_and_an_empty_page_none():
    from ai_serve_benchmark import sandbox
    from ai_serve_benchmark.dimensions import code, game
    if sandbox.available():
        pytest.skip(sandbox.available())
    items = _load("game")
    assert len({it.system for it in items}) == 1 and "window.gameState()" in items[0].system
    with sandbox.Sandbox() as box:
        for it in items:
            names = [t["call"] for t in it.tests]
            assert set(names) <= set(game.CHECKS) and it.meta["keys"], it.id
            results = game.run_checks(code.source(it.reference), it.meta, names, box)
            assert all(r["ok"] for r in results), (it.id, [r for r in results if not r["ok"]])
            assert not any(r["ok"] for r in game.run_checks("<p>no game</p>", it.meta, names, box)), it.id
