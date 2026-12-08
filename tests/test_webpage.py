"""Rebuilding a web page: the checks use a page like a person would. A page that fulfils the wishes passes, the
old page passes only what worked before, and a page that fulfils some wishes passes exactly those."""
import pytest

from ai_serve_benchmark import item as I
from ai_serve_benchmark import sandbox
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import webpage

pytestmark = pytest.mark.skipif(bool(sandbox.available()), reason=sandbox.available() or "")


@pytest.fixture(scope="module")
def box():
    with sandbox.Sandbox() as b:
        yield b


def test_the_solution_passes_every_check_and_the_old_page_only_what_worked_before(box):
    w = W.World(1)
    for seed in (1, 5, 9):
        case = webpage._case(w, seed)
        assert all(r["ok"] for r in webpage.run_checks(webpage.solution(case), case, 6, box)), seed
        old = webpage.run_checks(webpage.original(case), case, 6, box)
        assert [r["ok"] for r in old] == [True] + [False] * (len(old) - 1), seed


def test_a_page_that_fulfils_some_wishes_passes_exactly_those(box):
    case = webpage._case(W.World(1), 2)
    wide = webpage.solution(case).replace("max-width: 40rem", "width: 900px")      # sticks out on a phone
    got = {r["check"]: r["ok"] for r in webpage.run_checks(wide, case, 6, box)}
    assert not got["auf dem Handy passt alles in die Breite"] and sum(got.values()) == len(got) - 1
    unlabelled = webpage.solution(case).replace("<label for=", "<span data-for=").replace("</label>", "</span>")
    got = {r["check"]: r["ok"] for r in webpage.run_checks(unlabelled, case, 6, box)}
    assert not got["ohne Maus, und jedes Feld ist beschriftet"] and sum(got.values()) == len(got) - 1
    twice = (webpage.solution(case).replace("if (Date.now() - zuletzt < 1500) return;", "")       # no guard, and
             .replace("e.target.reset(); zeigen();", "const f = e.target; setTimeout(() => { f.reset(); zeigen(); }, 120);")
             # ... and the message below the button, so that it does not push the button away from the second click
             .replace('<p id="meldung" role="status"></p>\n', "")
             .replace("</form>", '</form><p id="meldung" role="status"></p>'))
    got = {r["check"]: r["ok"] for r in webpage.run_checks(twice, case, 6, box)}
    assert not got["Bestätigung mit Summe, Formular leer, kein Doppel"]
    nolimit = webpage.solution(case).replace("stueck(i) > MAX ||", "false ||")
    got = {r["check"]: r["ok"] for r in webpage.run_checks(nolimit, case, 6, box)}
    assert not got["mehr als die Obergrenze wird nicht angenommen"] and got["die Summe stimmt sofort"]


def test_a_level_asks_the_wishes_up_to_its_depth_and_never_says_how(box):
    w = W.World(1)
    items = webpage.build(w)
    assert [len(it.tests) for it in items] == [len(webpage.checks(d)) for d in webpage.DEPTHS]
    for it, depth in zip(items, webpage.DEPTHS):
        run = I.for_run(it, 3)
        case = webpage._case(w, 3)
        assert run.user.count("\n- ") == depth and webpage.original(case) in run.user
        wishes = run.user.split("Das wünschen sich")[1]
        for word in ("aria", "label", "<", "addEventListener", "CSS", "flex", "media", "disabled"):
            assert word not in wishes, word             # wishes of users, no instructions for building
        assert "kernweissSenden" in wishes               # the one technical thing that stays
        ok = webpage.check(run, "```html\n" + run.reference + "\n```", box)
        assert ok["passed"] and ok["fields"][0]["got"] == len(run.tests)
        bad = webpage.check(run, "```html\n" + webpage.original(case) + "\n```", box)
        assert not bad["passed"] and bad["tests"][0] is True
    assert webpage.check(items[0], "", box)["invalid_json"]


def test_a_hostile_or_broken_page_fails_its_checks_and_nothing_else(box):
    case = webpage._case(W.World(1), 1)
    for html in ("<script>for(;;){}</script>", "<p>nichts</p>", "x" * (sandbox.MAX_PAGE + 1)):
        assert not any(r["ok"] for r in webpage.run_checks(html, case, 2, box))
    assert all(r["ok"] for r in webpage.run_checks(webpage.solution(case), case, 2, box))



def test_fields_are_found_when_their_labels_say_more_than_the_name(box):
    """Found in the first real run: a page with "Liefertag (TT.MM.JJJJ)" and aria-label "Stückzahl Klassik" works
    for a person and must pass."""
    case = webpage._case(W.World(1), 4)
    page = webpage.solution(case).replace(">Liefertag</label>", ">Liefertag (TT.MM.JJJJ)</label>")
    for i, name in enumerate(case["names"]):
        page = page.replace(f'<label for="s{i}">{name}</label>', f"<span>{name}</span>").replace(
            f'<input type="number" id="s{i}"', f'<input type="number" aria-label="Stückzahl {name}" id="s{i}"')
    assert all(r["ok"] for r in webpage.run_checks(page, case, 6, box)), webpage.run_checks(page, case, 6, box)


def test_pages_that_work_for_a_person_pass_whatever_way_they_took(box):
    """From the audit of the first real answers: each of these was refused although a person could use the page."""
    case = webpage._case(W.World(1), 6)
    good = webpage.solution(case)
    name = case["names"][0]
    variants = {
        "the day's label says Lieferdatum": good.replace(">Liefertag</label>", ">Lieferdatum</label>"),
        "other things carry the flavour's name too": good.replace(
            "<form", f'<p aria-label="Sorte {name}">Beliebt: {name}</p><form', 1),
        "the sum without a space before the sign": good.replace("</b> €</p>", "</b>€</p>").replace(
            "euro(betrag) + ' €.'", "euro(betrag) + ' Euro.'"),
        "the button says abschicken": good.replace(">Bestellung absenden<", ">Bestellung abschicken<"),
        "the sum follows the keys": good.replace("addEventListener('input', zeigen)", "addEventListener('keyup', zeigen)"),
        "a message above the form": good.replace('<form id="f" novalidate>', '<p id="meldung" role="status"></p>'
                                                 '<form id="f" novalidate>').replace(
            '<p id="meldung" role="status"></p>\n<button', "<button"),
    }
    for what, page in variants.items():
        got = webpage.run_checks(page, case, 6, box)
        assert all(r["ok"] for r in got), (what, [r for r in got if not r["ok"]])


def test_the_wishes_rule_out_the_readings_that_were_taken(box):
    case = webpage._case(W.World(1), 1)
    text = webpage.task(case, 6)
    assert "nicht stillschweigend geändert" in text and "leer für die nächste Bestellung" in text
    assert "legt sie nicht selbst an" in text
    clamped = webpage.solution(case).replace(
        "SORTEN.forEach((_, i) => feld(i).addEventListener('input', zeigen));",
        "SORTEN.forEach((_, i) => feld(i).addEventListener('input', () => { if (stueck(i) > MAX) feld(i).value = MAX; zeigen(); }));")
    got = {r["check"]: r["ok"] for r in webpage.run_checks(clamped, case, 6, box)}
    assert not got["mehr als die Obergrenze wird nicht angenommen"]
