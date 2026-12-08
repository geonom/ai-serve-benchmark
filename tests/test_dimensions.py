"""Every dimension is about eight short, independent items set in one invented company -- a factory for vegan
cheesecakes that supplies pastry shops (owner, 2026-12-04) -- with values drawn from a seed.

What must hold for every item of every dimension:
- the expected answer satisfies the item's own schema (a gold answer the model could not give would be a bug);
- the expected answer passes the item's check, an empty object doesn't;
- the same seed gives the same items, another seed other values;
- ids are unique; the user text never contains the expected JSON."""
import collections
import datetime as dt
import json
import re

import pytest

from ai_serve_benchmark import item as I
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import (ALL, documents, extraction, judging, matching, planning, privacy, tables,
                                           tools, triage, vision)

LADDERS = [triage, extraction, documents, tables, matching, planning, tools, vision, judging, privacy]          # dimensions that are one task on three levels


def items(seed=1):
    w = W.World(seed)
    return [it for dim in ALL for it in dim.build(w)]


def test_the_world_is_drawn_from_the_seed():
    a, b, c = W.World(1), W.World(1), W.World(2)
    assert a.today == b.today and [x.name for x in a.customers] == [x.name for x in b.customers]
    assert a.order_number("x") == b.order_number("x") != a.order_number("y")
    assert a.order_number("x") != c.order_number("x")
    assert a.today.weekday() == 0                      # a Monday: weekday phrases in the mails are computed from it
    assert set(W.PACKAGING) == {"einzelkarton", "transportkiste_6", "mehrweg_kuehlbox"}
    assert "Lebensmittelüberwachung" in W.CERTIFICATES["hygiene"]


@pytest.mark.parametrize("dim", ALL, ids=lambda d: d.ID)
def test_few_tasks_per_dimension_spread_over_the_levels(dim):
    why_not = getattr(dim, "available", lambda: "")()
    if why_not and not dim.build(W.World(1)):
        pytest.skip(why_not)            # e.g. no Pillow here: the pictures can't be drawn
    got = dim.build(W.World(1))
    # nine: three hand-written cases a level; scans has a fourth a level, the wrong attachment (owner 2026-12-07)
    most = 12 if dim.ID == "scans" else 9
    assert 3 <= len(got) <= most and all(it.dimension == dim.ID for it in got)
    levels = [it.level for it in got]
    assert levels == sorted(levels) and levels[0] == 1 and levels[-1] >= 3 and len(set(levels)) >= 3
    assert len({it.id for it in got}) == len(got)


def test_every_gold_answer_fits_its_schema_and_passes_its_check():
    for it in items():
        if it.tests:        # code: the reference solution is run in the sandbox (test_code.py)
            assert it.reference and not it.schema, it.id
            continue
        if it.runs and it.schema:       # a hand-written case with a tool beside it: its checks are in test_cases.py
            continue
        gold = it.reference if it.derive else it.expected     # derive: the answer is judged by what it does
        assert I.schema_error(it.schema, gold) is None, it.id
        assert I.check(it, json.dumps(gold))["passed"], it.id
        assert not I.check(it, "{}")["passed"], it.id
        if it.tools:        # an episode: the system's state is compared, there is no answer schema
            assert it.reference and it.new_world, it.id
        else:
            assert it.schema.get("additionalProperties") is False and it.schema["required"], it.id


def test_items_repeat_with_the_seed_and_change_with_another():
    one, again, other = items(1), items(1), items(2)
    assert [(i.id, i.user, i.expected) for i in one] == [(i.id, i.user, i.expected) for i in again]
    assert [i.id for i in one] == [i.id for i in other]
    drawn = [(a, b) for a, b in zip(one, other) if not a.runs]      # hand-written cases are fixed: the same for all
    assert sum(a.expected != b.expected for a, b in drawn) >= len(drawn) // 2
    assert all((a.user, a.expected) == (b.user, b.expected) for a, b in zip(one, other) if a.runs)


def by_id(dim, suffix, seed=1):
    return next(it for it in dim.build_all(W.World(seed)) if it.id.endswith(suffix))


# --- triage: one task, three levels ----------------------------------------------------------------------

def test_the_inbox_is_one_task_on_a_ladder_and_a_run_has_the_same_case_on_every_level():
    """Owner, 2026-12-04: rather few tasks of different difficulty than dozens that load other hidden factors.
    A level only adds something around the same concern, so run k expects the same answer on every level."""
    w = W.World(1)
    levels = triage.build(w)
    assert [it.level for it in levels] == [1, 2, 3] and all(it.variants for it in levels)
    kinds = set()
    for seed in range(1, 13):
        runs = [I.for_run(it, seed) for it in levels]
        assert len({json.dumps(r.expected, sort_keys=True) for r in runs}) == 1, seed
        for r in runs:
            assert I.schema_error(r.schema, r.expected) is None and I.check(r, json.dumps(r.expected))["passed"]
        lengths = [len(r.user) for r in runs[:6]]
        assert lengths == sorted(lengths) and lengths[2] > 1.3 * lengths[0], (seed, lengths)
        kinds.add((runs[0].expected["abteilung"], runs[0].expected["absender"]))
    assert len(kinds) == 11                # twelve runs, twelve cases (two are a shop writing to kundenservice)
    by_sender = {}                              # the kind of sender does not give the department away
    for dept, sender in kinds:
        by_sender.setdefault(sender, set()).add(dept)
    assert all(len(by_sender[x]) >= 2 for x in ("konditorei", "lieferant", "privatperson"))
    assert {k[0] for k in kinds} == set(triage.DEPARTMENTS) and {k[1] for k in kinds} == set(triage.SENDERS)
    assert I.for_run(levels[0], 3).user == I.for_run(triage.build(W.World(1))[0], 3).user     # from the seed
    assert I.for_run(levels[0], 3).user != I.for_run(triage.build(W.World(2))[0], 3).user


def test_each_level_adds_exactly_what_it_says():
    import re
    w = W.World(1)
    levels = triage.build(w)
    assert len(levels) == len(triage.STEPS) == len(triage.DEPTHS) == 3
    system = levels[0].system
    orders = lambda text: re.findall(r"KW-\d{5}", text)                     # noqa: E731
    new_part = lambda text: text.split("\n> ")[0]                           # noqa: E731
    subject = lambda text: text.split("\n")[0]                              # noqa: E731
    for seed in range(1, 13):
        l1, l2, l3, l4, l5, l6, l7, l8, l9 = (triage._mail(w, seed, depth) for depth in range(1, 10))
        assert [I.for_run(it, seed).user for it in levels] == [l3, l6, l9]
        first = I.for_run(levels[0], seed).expected
        want = first["bestellnummer"]
        assert orders(l1) == ([want] if want else []) and not re.search(r"-\d{5}", l1.replace(want or "#", "")), seed
        # 2: numbers of the same shape, and "KW" as a calendar week -- but no new order number
        assert orders(l2) == orders(l1) and len(re.findall(r"[A-Z]{2}-\d{5}", l2)) > len(orders(l2))
        assert re.search(r"KW \d\d", l2)
        # 3: long, the subject no longer names the concern, the concern is not the last paragraph
        assert orders(l3) == orders(l1) and len(l3) > len(l2) + 250 and subject(l1) == subject(l2) != subject(l3)
        concern = [p for p in l1.split("\n\n") if "Betreff" not in p][1].split("\n")[0]
        paragraphs = l3.split("\n\n")
        at = [i for i, p in enumerate(paragraphs) if concern.lower() in p.lower()]
        assert at and at[0] < len(paragraphs) - 2, seed
        assert "\n> " in l4 and "\n> " not in l3
        # 5: with an order number, the one named first is wrong and the wanted one comes in a later paragraph
        if want:
            named = orders(new_part(l5))
            assert named[0] != want and named[-1] == want and len(set(named)) == 2, seed
        else:
            assert orders(new_part(l5)) == []
        # 6: one more order number, not the wanted one; from here the wanted one is not the last named
        extra = set(orders(new_part(l6))) - set(orders(new_part(l5)))
        assert len(extra) == 1 and want not in extra, seed
        if want:
            assert orders(new_part(l6))[-1] != want
        assert len(l7) > len(l6) and orders(l7) == orders(l6)             # 7: a request taken back, no new number
        if first["allergen_bezug"]:
            assert l8 == l7
        else:                                   # 8: the word turns up, the question does not
            assert re.search(r"llerg", l8) and not re.search(r"llerg", l7), seed
            assert not re.search(r"verträg|frei von|enthalten\?", l8.lower()), seed
        top, forwarded, older = l9.split("\n\n> --- ")
        assert "Weitergeleitete Nachricht" in forwarded and "Ältere Mail" in older and orders(top) == []
        assert (want in forwarded) if want else True
        assert all(line.startswith(">") or not line for line in forwarded.splitlines()[1:])
        # no signposts (owner 2026-12-04: no handholding): the mail never says which part counts
        for text in (l3, l4, l5, l6, l7, l8, l9):
            assert not re.search(r"eigentlich schreibe|hat sich erledigt|nicht betroffen|nichts zu tun|richtig ist|"
                                 r"bitte ich zu bearbeiten", text), seed
    rules = levels[0].system                    # the rules define the answer, they do not name a level's trap
    assert not re.search(r"zitiert|weitergeleitet|[Bb]erichtigt|Rechnungs-, Kunden-|zurück", rules)
    spots = set()                               # the concern is neither always early nor always late
    for s_ in range(1, 25):
        text = triage._mail(w, s_, 4)
        core = [p for p in triage._mail(w, s_, 1).split("\n\n")][2][:30].lower()
        ps = [p.lower() for p in new_part(text).split("\n\n")]
        spots.add(next(i for i, p in enumerate(ps) if p.startswith(core[:20]) or core[:20] in p))
    assert len(spots) >= 2


def test_guessing_the_inbox_solves_little():
    for seed in (1, 2, 3):
        w = W.World(seed)
        default = {"abteilung": triage.DEPARTMENTS[0], "absender": triage.SENDERS[0], "allergen_bezug": False,
                   "bestellnummer": None}
        level1 = triage.build(w)[0]
        hits = sum(I.check(I.for_run(level1, s), json.dumps(default))["passed"] for s in range(1, 13))
        assert hits == 0
        for field in ("abteilung", "absender"):
            values = [I.for_run(level1, s).expected[field] for s in range(1, 13)]
            assert max(values.count(v) for v in set(values)) <= 8


# --- every ladder: one task, three levels, the same case and answer for run k on each -------------------------------

def test_a_ladder_has_three_levels_and_run_k_expects_the_same_on_each():
    for dim in LADDERS:
        w = W.World(1)
        levels = dim.build(w)
        assert [it.level for it in levels] == [1, 2, 3] == [i + 1 for i in range(len(dim.STEPS))], dim.ID
        assert len(dim.DEPTHS) == 3 and list(dim.DEPTHS) == sorted(set(dim.DEPTHS))
        answers = set()
        for seed in range(1, 13):
            runs = [I.for_run(it, seed) for it in levels]
            assert len({json.dumps(r.expected, sort_keys=True) for r in runs}) == 1, (dim.ID, seed)
            shown = {(r.user, r.images[0][1] if r.images else b"") for r in runs}
            assert len(shown) == 3 and len({r.system for r in runs}) == 1, (dim.ID, seed)
            if runs[0].schema:
                for r in runs:
                    assert I.schema_error(r.schema, r.reference if r.derive else r.expected) is None, (dim.ID, seed)
                    assert I.check(r, json.dumps(r.reference if r.derive else r.expected))["passed"]
            answers.add(json.dumps(runs[0].reference if runs[0].derive else runs[0].expected, sort_keys=True))
            again = [I.for_run(it, seed) for it in dim.build(W.World(1))]
            assert [(r.user, r.images) for r in again] == [(r.user, r.images) for r in runs]                          # from the seed, nothing else
        assert len(answers) >= 10, dim.ID                                   # the runs are different cases


def test_the_order_mail_adds_per_depth_and_never_says_which_statement_counts():
    import re
    w = W.World(1)
    assert not re.search(r"Korrektur|letzte Stand|ersetz", extraction.ladder_system(w))
    kinds = set()
    for seed in range(1, 13):
        d = [extraction._order_mail(w, seed, depth) for depth in range(1, 9)]
        want = extraction.order_expected(w, seed)
        day = dt.date.fromisoformat(want["liefertermin"])
        assert day.strftime("%d.%m.%Y") in d[0] and day.strftime("%d.%m.%Y") not in d[1].split("\n> ")[0]
        assert day.strftime("%d.%m.") in d[1] and day.weekday() != 6        # a date on every depth, later without year
        assert all(len(a) < len(b) for a, b in zip(d[1:], d[2:])), seed
        assert "\n> " in d[5] and "\n> " not in d[4]
        first = want["positionen"][0]
        assert extraction.FLAVOURS[first["sorte"]] in d[3]
        for text in d:
            assert not re.search(r"Korrektur|statt|gilt|richtig", text), seed
            assert (want["kundennummer"] or "K-") in text or want["kundennummer"] is None
        kinds.add((len(want["positionen"]), want["kundennummer"] is None, want["aufschrift"] is None))
    assert len(kinds) >= 5


# --- extraction: orders and invoices --------------------------------------------------------------------------------

def test_an_order_with_a_correction_keeps_only_the_corrected_value():
    it = by_id(extraction, "/order_thread")
    by_sort = {p["sorte"]: p["stueck"] for p in it.expected["positionen"]}
    old = dict(it.expected, positionen=[dict(p, stueck=p["stueck"] - 2) if p["sorte"] == "blaubeere" else p
                                        for p in it.expected["positionen"]])
    assert by_sort["blaubeere"] >= 3 and not I.check(it, json.dumps(old))["passed"]


def test_relative_dates_are_computed_from_the_worlds_today():
    w = W.World(1)
    it = by_id(extraction, "/order_relative_date")
    assert "übermorgen" in it.user
    assert it.expected["liefertermin"] == (w.today + W.days(2)).isoformat()
    assert w.today.strftime("%d.%m.%Y") in it.system


def test_invoice_amounts_add_up_and_the_due_date_follows_the_terms():
    it = by_id(extraction, "/invoice_two_rates")
    e = it.expected
    assert abs(e["netto_eur"] + e["steuer_eur"] - e["brutto_eur"]) < 0.005
    assert "14 Tage" in it.user and e["faellig_am"] not in it.user        # the due date must be computed
    assert f"{e['brutto_eur']:.2f}".replace(".", ",")[-6:] in it.user     # the total is printed, German format


def test_numbers_spoken_as_words_in_a_phone_note():
    it = by_id(extraction, "/order_phone")
    assert not any(ch.isdigit() for ch in it.user.split("Kundennummer")[0][-200:].replace(it.expected["kundennummer"], ""))
    assert {p["durchmesser_cm"] for p in it.expected["positionen"]} <= {16, 20, 26}


def test_guessing_defaults_solves_nothing(tmp_path=None):
    """Audit 2026-12-04: the first enum member, false and null solved two inbox mails; reading the first row of
    the product sheet solved a document question."""
    from ai_serve_benchmark.dimensions import documents
    for seed in range(1, 8):
        w = W.World(seed)
        rows = documents.product_sheet(w)["rows"]
        assert len({r["haltbar"] for r in rows.values()}) == len(rows) == len({r["tk"] for r in rows.values()})
        first = next(iter(rows.values()))
        shelf = by_id(documents, "/shelf_life", seed)
        assert shelf.expected["tage"] != first["haltbar"]
    assert "nicht die Zahl 0" in by_id(documents, "/not_in_document").system


def test_the_week_sheet_is_consistent_on_every_depth():
    """The four numbers follow from what the sheet shows on each depth: recomputed here from the case."""
    import math
    w = W.World(1)
    seen = set()
    for seed in range(1, 25):
        case, want = tables._week_case(w, seed), tables.ladder_expected(w, seed)
        short = case["need_kg"] - case["free"]
        assert 0 < short and want["saecke"] == math.ceil(short / tables.SACK_KG) and 1 <= want["saecke"] <= 9
        assert case["free"] >= 5, seed
        assert short % tables.SACK_KG != 0                                   # never exactly on the edge of a sack
        tier = case["tiers"][0 if want["saecke"] <= 2 else 1 if want["saecke"] <= 5 else 2]
        assert want["kosten_eur"] * 100 == want["saecke"] * tier + case["freight"]
        seen.add(0 if want["saecke"] <= 2 else 1 if want["saecke"] <= 5 else 2)
        for depth in range(1, 7):
            text = tables._sheet(w, seed, depth)
            assert ("zurückgelegt" in text) == (depth >= 3) and ("Nachträge" in text) == (depth >= 5)
            assert ("Cashew-Kontor Elbe" in text) == (depth >= 6)
    assert seen == {0, 1, 2}                                                 # every price tier is the answer sometimes


# --- judging applications ------------------------------------------------------------------------------------------

def test_one_applicant_has_everything_and_stands_in_each_place_equally_often():
    import collections
    w = W.World(1)
    places, lacks = collections.Counter(), collections.Counter()
    for seed in range(1, 13):
        want = judging.expected(w, seed)
        suitable = [x for x, miss in want["fehlt"].items() if miss == "nichts"]
        assert suitable == [want["einladen"]] and len(set(want["fehlt"].values())) == 3, seed
        places[want["einladen"]] += 1
        lacks.update(v for v in want["fehlt"].values() if v != "nichts")
        texts = [judging._applications(w, seed, depth) for depth in range(1, 9)]
        parts = [dict(zip("ABC", t.split("Bewerbung ")[1:])) for t in texts]
        good, bad = want["einladen"], [x for x in "ABC" if x != want["einladen"]]
        for depth, p in enumerate(parts, start=1):
            longer = all(len(p[x]) > 1.5 * len(p[good]) for x in bad)
            assert longer == (depth >= 3), (seed, depth)                     # only the unsuitable ones are long
            assert all(("alle Anforderungen" in p[x] or "Anforderungsprofil" in p[x]) == (depth >= 4) for x in bad)
            assert "Anforderung" not in p[good]
    assert places == {"A": 4, "B": 4, "C": 4} and set(lacks) == set(judging.REQUIREMENTS)
    assert "Länge" not in judging.system(w) and "Reihenfolge" not in judging.system(w)


# --- anonymising -----------------------------------------------------------------------------------------------------

def test_blacking_out_is_scored_by_what_is_still_readable_and_what_got_lost():
    w = W.World(1)
    for seed in range(1, 13):
        for depth in range(1, 7):
            text = privacy._mail(w, seed, depth)
            secret, needed = privacy._secret(w, seed, depth), privacy._needed(w, seed, depth)
            assert all(s.lower() in text.lower() for s in secret) and all(n in text for n in needed), (seed, depth)
            assert not any(s.lower() in n.lower() or n.lower() in s.lower() for s in secret for n in needed)
    levels = privacy.build(w)
    it = I.for_run(levels[2], 3)
    ok = it.reference["schwaerzen"]
    assert I.check(it, json.dumps({"schwaerzen": ok}))["passed"]
    assert not I.check(it, json.dumps({"schwaerzen": []}))["passed"]                         # nothing blacked out
    assert not I.check(it, json.dumps({"schwaerzen": ok[1:]}))["passed"]                     # one piece left
    lost = I.check(it, json.dumps({"schwaerzen": ok + [privacy._needed(w, 3, 6)[0]]}))       # the order number too
    assert not lost["passed"] and lost["fields"][1]["got"]
    assert not I.check(it, json.dumps({"schwaerzen": it.user.split("\n\n")}))["passed"]     # everything
    assert I.check(it, json.dumps({"schwaerzen": ok + ["steht nicht im Text", "ab"]}))["passed"]
    assert not I.check(it, json.dumps({"schwaerzen": "alles"}))["passed"]                    # not the asked form
    assert privacy.redact("abc Weber abc", ["Weber", "a"]) == "abc ███ abc"


# --- coverage: what twelve runs of a level actually ask for ----------------------------------------------------------

def _values(schema, value, path=""):
    """(path, schema, value) for every leaf of an expected answer."""
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _values((schema.get("properties") or {}).get(k, {}), v, f"{path}{k}.")
    elif isinstance(value, list):
        for v in value:
            yield from _values(schema.get("items") or {}, v, path + "[].")
    else:
        yield path.rstrip("."), schema, value


def test_twelve_runs_cover_the_answers_a_level_can_have():
    """Every allowed value of a choice field is the right answer in some run (else that part of the task is never
    asked), no yes/no field has the same answer in more than ten of twelve runs, and no single whole answer is
    right more than twice (else answering always the same would score)."""
    import collections
    # allowed values that are bait only: they stand in the text and are never right
    bait = {("documents", "allergene.[]"): {"lupine"}}
    for dim in LADDERS:
        w = W.World(1)
        level = dim.build(w)[0]
        runs = [I.for_run(level, seed) for seed in range(1, 13)]
        if not runs[0].schema or runs[0].derive:
            continue
        seen, allowed, whole = collections.defaultdict(collections.Counter), {}, collections.Counter()
        for r in runs:
            whole[json.dumps(r.expected, sort_keys=True)] += 1
            for path, schema, value in _values(r.schema, r.expected):
                seen[path][json.dumps(value)] += 1
                if "enum" in schema:
                    allowed[path] = [v for v in schema["enum"] if v is not None]
                elif isinstance(value, bool):
                    allowed[path] = [True, False]
        assert max(whole.values()) <= 2, (dim.ID, whole.most_common(1))
        for path, values in allowed.items():
            missing = [v for v in values if json.dumps(v) not in seen[path]
                       and v not in bait.get((dim.ID, path), set())]
            assert not missing, (dim.ID, path, missing)
            if values == [True, False]:
                assert max(seen[path].values()) <= 10, (dim.ID, path, dict(seen[path]))


def test_the_handbook_is_newer_than_the_sheet_it_contains():
    """A note in the handbook corrects the sheet. Were the handbook the older of the two, "the latest edition
    counts" would speak for the sheet -- and the task would contradict itself (found 2026-12-05: the largest model
    took the sheet's figure in 12 of 12 runs)."""
    w = W.World(1)
    for seed in range(1, 13):
        for depth in (3, 6, 7):
            text = documents._document(w, seed, depth)
            book = re.search(r"BETRIEBSHANDBUCH[^\n]*\nStand: (\d\d)\.(\d\d)\.(\d{4})", text)
            sheet = re.search(r"PRODUKTDATENBLATT[^\n]*Stand (\d\d)\.(\d\d)\.(\d{4})", text)
            day = lambda m: dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            assert day(book) > day(sheet)


def test_the_invoice_check_pays_what_was_ordered_and_arrived_at_the_ordered_price():
    w = W.World(1)
    kinds = collections.Counter()
    for seed in range(1, 13):
        c, want = matching._case(w, seed), matching.expected(w, seed)
        pay = 0
        for a, v in c["lines"].items():
            assert v["ordered"] >= 2 and (v["billed"] == 0) == (v["delivered"] == 0)       # billed only when it came
            pay += min(v["ordered"], v["delivered"], v["billed"]) * min(v["price"], v["billed_price"])
            assert (a in want["falsche_menge"]) == (v["billed"] > min(v["ordered"], v["delivered"]))
            assert (a in want["falscher_preis"]) == (v["billed_price"] > v["price"])
            assert v["price"] % matching.ARTICLES[a][4] == 0                                # a clean price per kg
        assert want["zahlbetrag_eur"] == pay / 100 and pay > 0
        assert not set(want["nicht_bestellt"]) & set(c["order"])
        kinds[(len(want["falsche_menge"]), len(want["falscher_preis"]), len(want["nicht_bestellt"]))] += 1
        texts = [matching._papers(w, seed, depth) for depth in range(1, 7)]
        assert len(set(texts)) == 6 and len(texts[1]) < len(texts[2]) and len(texts[3]) < len(texts[4]) < len(texts[5])
        assert "RECHNUNG" not in texts[0] and all(t.count("RECHNUNG") == 1 for t in texts[1:])
        assert all(t.count("LIEFERSCHEIN") == 1 for t in texts[1:4]) and texts[4].count("LIEFERSCHEIN") == 2
        assert "Rabatt" in texts[5] and not any("Rabatt" in t for t in texts[:5])
        assert "€/kg" in texts[3] or "€/l" in texts[3]
        for t in texts:                     # the sheet never says where the papers disagree
            assert not re.search(r"Abweichung|zu viel|falsch|Fehler|stimmt nicht", t), seed
        if want["nicht_bestellt"]:          # the article that was never ordered is on the invoice, not on the order
            extra = matching.ARTICLES[want["nicht_bestellt"][0]]
            assert extra[1] in texts[5].split("RECHNUNG")[1] and extra[0] not in texts[5].split("LIEFERSCHEIN")[0]
    assert kinds[(0, 0, 0)] >= 1 and len(kinds) >= 8            # a correct invoice is among them, and many mixes
    assert not re.search(r"Rabatt|Teillieferung|Kilogramm", matching.system(w))


def test_a_delivery_plan_is_judged_by_the_conditions_of_its_level():
    w = W.World(1)
    for seed in range(1, 13):
        c = planning._case(w, seed)
        ref = {e["bestellung"]: e["tag"] for e in planning.reference(w, seed)["plan"]}
        orders = {o["nr"]: o for o in c["orders"]}
        for depth in range(1, 7):
            assert planning.violations(c, depth, ref) == []
        for edge in ("first", "last"):      # no plan by rote
            rote = {nr: planning.DAYS[o[edge]] for nr, o in orders.items()}
            assert any("höchstens" in v for v in planning.violations(c, 1, rote)), (seed, edge)
        texts = [planning._sheet(w, seed, depth) for depth in range(1, 7)]
        assert all(len(a) < len(b) for a, b in zip(texts, texts[1:])), seed
        assert "Ruhetage" in texts[1] and "Touren" in texts[2] and "kleine Wagen" in texts[3]
        assert "Vom Vertrieb" in texts[4] and "Nachträge" in texts[5]
        # each kind of condition is noticed when it is broken
        a, b = c["together"]
        apart = dict(ref, **{b: next(d for d in planning.DAYS if d != ref[a])})
        assert any("selben Tag" in v for v in planning.violations(c, 5, apart))
        assert not any("selben Tag" in v for v in planning.violations(c, 4, apart))
        later, earlier = c["after"]
        assert any("kommt nicht nach" in v for v in planning.violations(c, 5, dict(ref, **{later: ref[earlier]})))
        shop, day = next(iter(c["closed"].items()))
        nr = next(n for n, o in orders.items() if o["shop"].name == shop)
        assert any("Ruhetag" in v for v in planning.violations(c, 2, dict(ref, **{nr: planning.DAYS[day]})))
        assert not any("Ruhetag" in v for v in planning.violations(c, 1, dict(ref, **{nr: planning.DAYS[day]})))
        assert any("keinen Liefertag" in v for v in planning.violations(c, 1, {k: v for k, v in ref.items() if k != nr}))
        # the table of the deepest level shows the pieces before the note; the plan is judged by the note
        assert f"| {c['table_pieces']} |" in texts[5] and orders[c["grown"]]["pieces"] != c["table_pieces"]
    it = I.for_run(planning.build(w)[2], 3)
    plan = planning.reference(w, 3)["plan"]
    got = I.check(it, json.dumps({"ueberlegung": "", "plan": plan + [plan[0], {"bestellung": "KW-1", "tag": "montag"}]}))
    said = got["fields"][0]["got"]
    assert not got["passed"] and any("2-mal" in v for v in said) and any("keine Bestellung" in v for v in said)
