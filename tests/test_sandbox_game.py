"""A game written by a model, opened to be played (sandbox.Sandbox.game). The rules: the game is served from a
made-up address that exists only inside the browser, next to the pictures and sounds a case offers; nothing else
loads, no storage outlives one opening, the clock moves only when the checker moves it, and chance is the same for
the same seed -- so two openings with the same keys see the same game."""
import pytest

from ai_serve_benchmark import sandbox

pytestmark = pytest.mark.skipif(bool(sandbox.available()), reason=sandbox.available() or "")

PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d4944415478da63f8cfc0f01f0005000201a0c5d6e70000000049454e44ae426082")


@pytest.fixture(scope="module")
def box():
    with sandbox.Sandbox() as b:
        yield b


def test_only_the_game_and_the_offered_files_load(box):
    html = ("<p id=o></p><script>const o=document.getElementById('o');"
            "for (const u of ['assets/torte.png','assets/fehlt.png','/etwas','http://127.0.0.1:8030/api/version',"
            "'https://example.com/x.png']) fetch(u).then(r=>o.textContent+=u+':'+r.status+' ')"
            ".catch(()=>o.textContent+=u+':blocked ');</script>")
    with box.game(html, assets={"torte.png": PNG}) as (page, asked):
        page.clock.run_for(500)
        page.wait_for_timeout(200)
        text = page.locator("#o").inner_text()
    assert "assets/torte.png:200" in text
    for other in ("assets/fehlt.png", "/etwas", "127.0.0.1", "example.com"):
        assert f"{other}:200" not in text and other in text           # tried, and refused
    assert "torte.png" in asked and "fehlt.png" in asked                # what the game asked for is told


def test_nothing_stored_survives_into_the_next_opening(box):
    html = "<p id=o></p><script>o.textContent=localStorage.getItem('rekord')||'leer';localStorage.setItem('rekord','42')</script>"
    with box.game(html) as (page, _):
        assert page.locator("#o").inner_text() == "leer"
    with box.game(html) as (page, _):
        assert page.locator("#o").inner_text() == "leer"


def test_within_one_opening_storage_works_for_a_restart(box):
    html = "<p id=o></p><script>o.textContent=localStorage.getItem('r')||'leer'</script><button onclick=\"localStorage.setItem('r','7');location.reload()\">x</button>"
    with box.game(html) as (page, _):
        page.click("button")
        page.wait_for_load_state()
        assert page.locator("#o").inner_text() == "7"


def test_the_clock_moves_only_when_the_checker_moves_it(box):
    html = ("<p id=o>0</p><script>let n=0;function f(){n++;document.getElementById('o').textContent=n;"
            "requestAnimationFrame(f)};requestAnimationFrame(f)</script>")
    with box.game(html) as (page, _):
        page.wait_for_timeout(300)
        still = int(page.locator("#o").inner_text())
        page.clock.run_for(1000)
        moved = int(page.locator("#o").inner_text())
    assert still <= 1 and moved >= 50                                   # about 60 frames in a simulated second


def test_chance_is_the_same_for_the_same_seed(box):
    html = "<p id=o></p><script>o.textContent=[Math.random(),Math.random()].join(',')</script>"
    def roll(seed):
        with box.game(html, seed=seed) as (page, _):
            return page.locator("#o").inner_text()
    assert roll(1) == roll(1) and roll(1) != roll(2)


def test_a_hanging_game_fails_that_opening_and_the_next_one_works(box):
    with pytest.raises(sandbox.PageError):
        with box.game("<script>while(true){}</script>") as (page, _):
            page.evaluate("1")
    with box.game("<p id=o>ok</p>") as (page, _):
        assert page.locator("#o").inner_text() == "ok"


def test_a_game_too_long_is_refused_unopened(box):
    with pytest.raises(sandbox.PageError):
        with box.game("x" * (sandbox.MAX_GAME + 1)):
            pass


def test_a_game_that_hangs_while_played_fails_its_checks_within_the_time_limit():
    # 2026-12-08: a model's game went into an endless loop once started; moving the clock never came back and the
    # benchmark stood still for hours. The checks of one answer run in a process of their own with a deadline.
    import time
    from ai_serve_benchmark.dimensions import game
    html = ("<script>window.spielstand=()=>({punkte:0,zustand:'start'});addEventListener('keydown',e=>{"
            "if(e.key==='Enter')requestAnimationFrame(()=>{while(true){}})})</script>")
    t = time.time()
    out = game.play_isolated(html, {"keys": ["Space"]}, ["startet ohne Fehler", "man kann verlieren"], deadline_s=20)
    assert time.time() - t < 40
    assert [r["ok"] for r in out] == [False, False] and all("hängt" in r.get("why", "") for r in out)
    import os

    def alive():                # anything of the checker's process group, its browser included
        try:
            os.killpg(game.LAST_GROUP, 0)
            return True
        except ProcessLookupError:
            return False
    for _ in range(50):         # killed processes take a moment to be gone
        if not alive():
            break
        time.sleep(0.1)
    assert game.LAST_GROUP and not alive()      # nothing of the hung game is left
