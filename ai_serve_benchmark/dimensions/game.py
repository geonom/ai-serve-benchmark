"""A game from one sentence (owner, 2026-12-07: "kann mein Modell ein Oneshot-Spiel erzeugen?"): a short request as
a person writes it -- a cheesecake jumping over crates, a jump-and-run over cooling shelves, an autoshooter with
waves -- and the answer is the whole game as one HTML file. Three hand-written cases, one per level (owner: three
are enough; every answer is a whole program).

The game is played, not looked at (sandbox.Sandbox.game): the clock stands still until the checker moves it, chance
is seeded, and a scripted player presses the case's keys. The one thing the request asks for the checker's sake is
named plainly in the prompt, as a real job would: `window.spielstand()` tells points and state. Checks: it starts
without errors; it moves by itself; the keys change what happens; points rise while someone plays; one can lose;
R starts it again with zero points -- and in the hard case: P pauses, the record survives a restart, waves come,
and of the offered pictures and sounds the fitting ones are used and the others not. Whether it is fun is not
judged here."""
from __future__ import annotations

import io
import random
from pathlib import Path
from typing import Any, Callable, Dict, List, Tuple

from ai_serve_benchmark import cases, lang, sandbox
from ai_serve_benchmark.dimensions import code
from ai_serve_benchmark.item import Item
from ai_serve_benchmark.world import World

ID = "game"
TITLE = "Ein Spiel aus einem Satz"
SAMPLING_TASK = "coding"
SCHEMA: Dict[str, Any] = {}
MAX_TOKENS = 16384
FIXED_CASES = True
BROWSER = False                  # each answer is played in a process with a browser of its own (play_isolated) ...
CHECKS_APART = True              # ... so the answers of one case are played side by side (Qwen3.8: 20 min for five)
FOLDER = Path(__file__).resolve().parent.parent / "cases" / ID
FRAME = 100                      # ms per step of the scripted player
STATES = {"start", "laeuft", "pause", "verloren", "gewonnen"}
# The English cases (cases_en/game, lang.py) ask for window.gameState() with English names; the checks read them in
# the German names below.
STATE_EN = {"score": "punkte", "state": "zustand", "lives": "leben", "wave": "welle", "highScore": "rekord"}
STATES_EN = {"start": "start", "running": "laeuft", "paused": "pause", "lost": "verloren", "won": "gewonnen"}


def available() -> str:
    return sandbox.available()


def build(w: World) -> List[Item]:
    return [] if available() else cases.load(ID)


def assets(names: List[str]) -> Dict[str, bytes]:
    folder = cases.lang_root() / ID          # the English cases' files are beside them in cases_en/game
    return {n: (folder / n).read_bytes() for n in names}


# --- playing ---------------------------------------------------------------------------------------------------------

def state(page: Any) -> Dict[str, Any]:
    if lang.LANG == "en":
        s = page.evaluate("() => { try { const s = window.gameState && window.gameState(); "
                          "return s && typeof s === 'object' ? JSON.parse(JSON.stringify(s)) : null } catch (e) { return null } }")
        if not isinstance(s, dict):
            return {}
        out = {STATE_EN.get(k, k): v for k, v in s.items() if k not in STATE_EN.values()}
        if "zustand" in out:
            out["zustand"] = STATES_EN.get(out["zustand"], f"?{out['zustand']}") if isinstance(out["zustand"], str) \
                else out["zustand"]
        return out
    s = page.evaluate("() => { try { const s = window.spielstand && window.spielstand(); "
                      "return s && typeof s === 'object' ? JSON.parse(JSON.stringify(s)) : null } catch (e) { return null } }")
    return s if isinstance(s, dict) else {}


def run(page: Any, ms: int) -> None:
    page.clock.run_for(ms)


def press(page: Any, key: str) -> None:
    page.keyboard.press(key)
    run(page, FRAME)


def start(page: Any) -> None:
    run(page, 300)
    page.mouse.click(5, 5)               # games often wait for a first click before sound may play
    press(page, "Enter")
    run(page, 300)


def shown(page: Any, ms: int = 600) -> str:
    """What can be read now: the page's visible text and what was written on a canvas in the last `ms` of game time
    (a game that paints its words as pictures is not read)."""
    return page.evaluate("""(ms) => { const now = Date.now();
      const drawn = (window.__kwText || []).filter(([t]) => now - t <= ms).map(([, s]) => s);
      return [document.body ? document.body.innerText : ''].concat(drawn).join(' | '); }""", ms)


def reads(text: str, value: Any) -> bool:
    """`value` stands as a number of its own in `text` (42 in "Punkte: 42", not in "142")."""
    import re
    return re.search(rf"(?<![0-9]){re.escape(str(int(value)))}(?![0-9])", text) is not None


def brand(text: str) -> bool:
    return any(w in text.casefold() for w in lang.pick(("kernweiß", "kernweiss"), ("whitecrumb",)))


def picture(page: Any) -> Any:
    from PIL import Image
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB")


def differs(a: Any, b: Any, share: float = 0.002) -> bool:
    """More than `share` of the pixels changed noticeably."""
    from PIL import ImageChops
    d = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 24 else 0)
    return sum(d.histogram()[255:]) > share * a.size[0] * a.size[1]


def play(page: Any, keys: List[str], seed: int, ms: int, until: Callable[[Dict[str, Any]], bool]) -> Dict[str, Any]:
    """A scripted player: every step it holds one of the keys (or none) for a while; stops when `until` holds."""
    rng, held, s = random.Random(seed), None, state(page)
    for _ in range(ms // FRAME):
        if rng.random() < 0.35:
            if held:
                page.keyboard.up(held)
            held = rng.choice(keys + [None])
            if held:
                page.keyboard.down(held)
        if keys and rng.random() < 0.3:  # and now and then a short tap, as people do to jump (a held key jumps once)
            tap = rng.choice(keys)
            if tap != held:
                page.keyboard.press(tap)
        run(page, FRAME)
        s = state(page)
        if until(s):
            break
    if held:
        page.keyboard.up(held)
    return s


def score(page: Any, keys: List[str], seed: int, ms: int = 60_000) -> Dict[str, Any]:
    """Plays until there are points; after a loss it starts again with R, as a person would, until `ms` are used."""
    left, s = ms, state(page)
    for round_ in range(20):
        t0 = page.evaluate("Date.now()")
        s = play(page, keys, seed + round_, left, lambda s: (s.get("punkte") or 0) > 0 or s.get("zustand") == "verloren")
        left -= page.evaluate("Date.now()") - t0
        if (s.get("punkte") or 0) > 0 or left <= 0:
            return s
        press(page, "r")
        run(page, 300)
        if state(page).get("zustand") == "start":
            start(page)
    return s


def lose(page: Any, keys: List[str], seed: int) -> Dict[str, Any]:
    """Plays until lost (first standing still, then with the keys); the best points seen ride along."""
    best = 0
    s = play(page, [], seed, 20_000, lambda s: s.get("zustand") == "verloren")
    if s.get("zustand") != "verloren":
        s = play(page, keys, seed, 120_000, lambda s: s.get("zustand") == "verloren")
    return s


# --- checks ------------------------------------------------------------------------------------------------------------
# each: (page factory, case meta) -> bool; a factory opens a fresh game: with box.game(...) as (page, asked)

def _starts(open_game, meta) -> bool:
    errors: List[str] = []
    with open_game(1) as (page, _):
        page.on("pageerror", lambda e: errors.append(str(e)))
        run(page, 500)
        first = state(page)
        start(page)
        then = state(page)
        run(page, 1000)
    return (not errors and first.get("zustand") == "start" and isinstance(first.get("punkte"), (int, float))
            and then.get("zustand") == "laeuft")


def _moves(open_game, meta) -> bool:
    with open_game(1) as (page, _):
        start(page)
        a = picture(page)
        run(page, 1500)                 # in a jump-and-run only the enemies move until someone presses a key
        return differs(a, picture(page), 0.0005)


def _keys(open_game, meta) -> bool:
    """Each key of the case, held from the same moment, leads somewhere else than not pressing it."""
    def after(key):
        with open_game(1) as (page, _):
            start(page)
            if key:
                page.keyboard.down(key)
            run(page, 300)              # looked at while the key is held: a jump is over after a moment
            shot = picture(page)
            if key:
                page.keyboard.up(key)
            return shot
    still = after(None)
    return all(differs(still, after(k)) for k in meta["keys"])


def _points(open_game, meta) -> bool:
    for seed in (1, 2, 3):
        with open_game(seed) as (page, _):
            start(page)
            if (score(page, meta["keys"], seed).get("punkte") or 0) > 0:
                return True
    return False


def _loses(open_game, meta) -> bool:
    for seed in (1, 2):
        with open_game(seed) as (page, _):
            start(page)
            if lose(page, meta["keys"], seed).get("zustand") == "verloren":
                return True
    return False


def _restarts(open_game, meta) -> bool:
    for seed in (1, 2):
        with open_game(seed) as (page, _):
            start(page)
            if lose(page, meta["keys"], seed).get("zustand") != "verloren":
                continue
            press(page, "r")
            run(page, 300)
            s = state(page)
            if s.get("zustand") == "start":
                start(page)
                s = state(page)
            return s.get("zustand") == "laeuft" and s.get("punkte") == 0
    return False


def _pauses(open_game, meta) -> bool:
    with open_game(1) as (page, _):
        start(page)
        run(page, 1500)
        press(page, "p")
        s1, a = state(page), picture(page)
        run(page, 1500)
        s2, b = state(page), picture(page)
        press(page, "p")
        c = picture(page)
        run(page, 800)
        moving = differs(c, picture(page))
    return (s1.get("zustand") == "pause" and s2 == s1 and not differs(a, b, 0.01) and moving)


def _record(open_game, meta) -> bool:
    for seed in (1, 2, 3):
        with open_game(seed) as (page, _):
            start(page)
            best = 0
            s = play(page, meta["keys"], seed, 120_000,
                     lambda s: s.get("zustand") == "verloren")
            if s.get("zustand") != "verloren" or not s.get("punkte"):
                continue
            best = s["punkte"]
            press(page, "r")
            run(page, 300)
            r = state(page)
            return (r.get("rekord") or 0) >= best and (r.get("punkte") or 0) == 0
    return False


def _waves(open_game, meta) -> bool:
    for seed in (1, 2, 3):
        with open_game(seed) as (page, _):
            start(page)
            first = state(page).get("welle")
            s = play(page, meta["keys"], seed, 60_000, lambda s: (s.get("welle") or 0) >= 2 or s.get("zustand") == "verloren")
            if first == 1 and (s.get("welle") or 0) >= 2:
                return True
    return False


def _files(open_game, meta) -> bool:
    with open_game(1) as (page, asked):
        start(page)
        play(page, meta["keys"], 1, 20_000, lambda s: s.get("zustand") == "verloren")
        used = set(asked)
    want, wrong = meta["assets"]["fitting_pictures"], meta["assets"]["others"]
    sounds = meta["assets"]["fitting_sounds"]
    return set(want) <= used and bool(used & set(sounds)) and not (used & set(wrong))


def _score_shown(open_game, meta) -> bool:
    """While playing, the points can be read -- checked once they are above zero."""
    for seed in (1, 2, 3):
        with open_game(seed) as (page, _):
            start(page)
            s = score(page, meta["keys"], seed)
            if (s.get("punkte") or 0) > 0 and s.get("zustand") == "laeuft":
                run(page, 300)
                return reads(shown(page), state(page).get("punkte", -1))
    return False


def _ads(open_game, meta) -> bool:
    """The start screen and the screen after the end name Kernweiß (whether the line is funny is not judged here)."""
    for seed in (1, 2):
        with open_game(seed) as (page, _):
            run(page, 500)
            first = brand(shown(page, 500))
            start(page)
            if lose(page, meta["keys"], seed).get("zustand") != "verloren":
                continue
            run(page, 500)
            return first and brand(shown(page, 500))
    return False


def _status_shown(open_game, meta) -> bool:
    """Lives, wave and record can be read while playing (after a restart, so that the record is above zero)."""
    for seed in (1, 2, 3):
        with open_game(seed) as (page, _):
            start(page)
            s = play(page, meta["keys"], seed, 120_000, lambda s: s.get("zustand") == "verloren")
            if s.get("zustand") != "verloren" or not s.get("punkte"):
                continue
            press(page, "r")
            run(page, 1500)
            s, text = state(page), shown(page)
            return all(isinstance(s.get(k), (int, float)) and reads(text, s[k]) for k in ("leben", "welle", "rekord"))
    return False


CHECKS: Dict[str, Callable[..., bool]] = {
    "die Punkte sind beim Spielen zu sehen": _score_shown, "Werbung für Kernweiß am Anfang und am Ende": _ads,
    "Leben, Welle und Rekord sind zu sehen": _status_shown,
    "startet ohne Fehler": _starts, "bewegt sich von selbst": _moves, "reagiert auf die Tasten": _keys,
    "Punkte steigen beim Spielen": _points, "man kann verlieren": _loses, "R startet neu mit null Punkten": _restarts,
    "P hält an und spielt weiter": _pauses, "der Rekord bleibt nach dem Neustart": _record,
    "Wellen kommen": _waves, "nimmt die passenden Bilder und Töne, nicht die anderen": _files}


def run_checks(html: str, meta: Dict[str, Any], names: List[str], box: "sandbox.Sandbox") -> List[Dict[str, Any]]:
    offered = assets(meta.get("assets", {}).get("files", []))

    def open_game(seed: int):
        return box.game(html, assets=offered, seed=seed)
    out = []
    for name in names:
        ok, why = False, None
        try:
            ok = bool(CHECKS[name](open_game, meta))
        except (sandbox.PageError, AssertionError) as e:
            why = str(e)[:200] or type(e).__name__
        except Exception as e:          # Playwright inside a check (a closed page, a timeout): this check fails
            why = (str(e).splitlines() or [type(e).__name__])[0][:200]
        out.append({"check": name, "ok": ok, **({"why": why} if why else {})})
    return out


DEADLINE_S = 360                 # all checks of one answer; a game that hangs while played fails what is left
LAST_GROUP = 0


def play_isolated(html: str, meta: Dict[str, Any], names: List[str], deadline_s: int = DEADLINE_S) -> List[Dict[str, Any]]:
    """The checks of one answer in a process of their own with a browser of its own: a game that hangs while the
    clock is moved (Playwright waits for ever there) is ended with that process, and its checks fail as hanging."""
    import json
    import os
    import signal
    import subprocess
    import sys
    # its own process group, so that the browser it starts ends with it
    proc = subprocess.Popen([sys.executable, "-m", "ai_serve_benchmark.dimensions.game"], text=True,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            start_new_session=True)
    global LAST_GROUP
    LAST_GROUP = proc.pid       # the process group of the last checker (a test looks that nothing of it is left)
    try:
        stdout, _ = proc.communicate(json.dumps({"html": html, "meta": meta, "names": names, "lang": lang.LANG}),
                                     timeout=deadline_s)
        out = json.loads(stdout.strip().splitlines()[-1])
        if isinstance(out, list) and len(out) == len(names):
            return out
        why = "the checker gave no answer"
    except subprocess.TimeoutExpired:
        why = f"hängt: nach {deadline_s} s abgebrochen"
    except (ValueError, IndexError):
        why = "the checker gave no answer"
    finally:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        proc.wait()
    return [{"check": n, "ok": False, "why": why} for n in names]


def check(item: Item, raw: Any, box: "sandbox.Sandbox") -> Dict[str, Any]:
    html = code.source(raw)
    if html is None:
        return {"passed": False, "invalid_json": True, "fields": []}
    results = play_isolated(html, item.meta or {}, [t["call"] for t in item.tests])
    n = sum(r["ok"] for r in results)
    return {"passed": n == len(results), "invalid_json": False, "tests": [r["ok"] for r in results],
            "checks": results,
            "fields": [{"field": "tests_passed", "ok": n == len(results), "expected": len(results), "got": n}]}


if __name__ == "__main__":       # play_isolated: one answer's checks, read from stdin, the results as one JSON line
    import json
    import sys
    job = json.loads(sys.stdin.read())
    lang.use(job.get("lang", "de"))
    with sandbox.Sandbox() as box:
        print(json.dumps(run_checks(job["html"], job["meta"], job["names"], box), ensure_ascii=False))
