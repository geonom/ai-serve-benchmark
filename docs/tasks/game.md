# A game from one sentence

Task `game` · department: IT · in the quick test · [all tasks](../TASKS.md#a-game-from-one-sentence)

A whole program from one sentence: a game as one HTML file. A scripted player starts it, presses its keys and checks what happens.

**What the model gets and gives back:** a game as one HTML file; a scripted player starts it, presses its keys, scores, loses and restarts.

## How it is scored

The answer is the game as one HTML file. It runs in a browser sandbox whose clock stands still until the checker moves it; a scripted player presses the keys and reads `window.gameState()`. Solved when every check passes. Whether the game is fun is not judged.

Each case is asked five times (sampling seeds 1 to 5) with the sampling the model's maker recommends, where the maker gives one. General rules for comparing values (case, whitespace, half a penny, lists in any order): [METHOD.md](../METHOD.md#how-an-answer-is-checked).

## The levels

(one case each; the quick test asks only this one).
- Easy: a cake jumps over crates with one key, and the crates come faster and faster.
- Medium: this jump-and-run.
- Hard: an autoshooter with waves, three lives, pause and a high score that survives a restart; twelve pictures and
  sounds are offered in `assets/`, and only the fitting ones (cake.png, wasp.png, shot.wav, hit.wav, lost.wav) may
  be used.

All cases: [`cases_en/game`](../../ai_serve_benchmark/cases_en/game/) (German: [`cases/game`](../../ai_serve_benchmark/cases/game/)).

## The cases of the quick test

Below is every request exactly as the benchmark sends it, recorded from its own code (`scripts/task_pages.py`). In the request files `model` is a placeholder; `parallel` and `ctx_size` tell ai-serve how to load the model and other servers ignore them; a model whose maker recommends sampling settings gets them added (none here).

The quick test asks one game (the jump-and-run); the full test all three.

**System message** (the same for every case of this task)

````text
You develop small browser games for Whitecrumb, a bakery making vegan cheesecakes. Answer only with a single code block (```html … ```): the complete game as one HTML file. Style and script are in the file; nothing is loaded from the internet – files from the folder assets/ may be loaded with a relative address (assets/<name>) if the task offers any. No explanation before or after.

For all games:
- The Enter key starts the game. After the end, the R key starts it again, with a score of zero.
- During the game the score can be seen the whole time.
- The start screen and the screen after the end advertise Whitecrumb and our vegan cheesecakes with a short, humorous line; the name Whitecrumb can be read there.
- For our automated tests the page provides the function window.gameState(). It returns an object with score (a number) and state: "start" (before the first start), "running", "paused", "lost" or "won".
````

### Medium: A jump-and-run over chiller shelves

Case file: [`cases_en/game/mittel-kuehlregal-jump-and-run.case`](../../ai_serve_benchmark/cases_en/game/mittel-kuehlregal-jump-and-run.case). What it tests, in the case's own words: Running, jumping, collecting, dodging, and a goal at the end of the course.

Sent with thinking off (the quick test's targeted mode). The complete request: [`request.json`](files/game/mittel-kuehlregal-jump-and-run/request.json).

**User message**

```text
Build me a jump-and-run: a cheesecake runs left and right with the arrow keys and jumps with the space bar – over chiller shelves and gaps in the floor. On the way it collects strawberries, which score points; wasps fly back and forth. If the cake falls into a gap or touches a wasp, the game is lost. At the end of the course the chiller counter is waiting: whoever reaches it has won.
```

**What counts as solved**

Every check of the case passes (the checker's own names, in German):

- startet ohne Fehler
- bewegt sich von selbst
- reagiert auf die Tasten
- Punkte steigen beim Spielen
- man kann verlieren
- R startet neu mit null Punkten
- die Punkte sind beim Spielen zu sehen
- Werbung für Kernweiß am Anfang und am Ende

A reference answer that passes is the case file's `solution` part.
