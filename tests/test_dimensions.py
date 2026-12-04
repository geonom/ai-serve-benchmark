"""Every dimension is about eight short, independent items set in one invented company -- a factory for vegan
cheesecakes that supplies pastry shops (owner, 2026-12-04) -- with values drawn from a seed.

What must hold for every item of every dimension:
- the expected answer satisfies the item's own schema (a gold answer the model could not give would be a bug);
- the expected answer passes the item's check, an empty object doesn't;
- the same seed gives the same items, another seed other values;
- ids are unique; the user text never contains the expected JSON."""
import json

import pytest

from ai_serve_benchmark import item as I
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import ALL, extraction, triage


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
def test_about_eight_to_twelve_items_per_dimension(dim):
    why_not = getattr(dim, "available", lambda: "")()
    if why_not and not dim.build(W.World(1)):
        pytest.skip(why_not)            # e.g. no Pillow here: the pictures can't be drawn
    got = dim.build(W.World(1))
    assert 8 <= len(got) <= 12 and all(it.dimension == dim.ID for it in got)
    assert len({it.id for it in got}) == len(got)


def test_every_gold_answer_fits_its_schema_and_passes_its_check():
    for it in items():
        if it.tests:        # code: the reference solution is run in the sandbox (test_code.py)
            assert it.reference and not it.schema, it.id
            continue
        assert I.schema_error(it.schema, it.expected) is None, it.id
        assert I.check(it, json.dumps(it.expected))["passed"], it.id
        assert not I.check(it, "{}")["passed"], it.id
        if it.tools:        # an episode: the system's state is compared, there is no answer schema
            assert it.reference and it.new_world, it.id
        else:
            assert it.schema.get("additionalProperties") is False and it.schema["required"], it.id


def test_items_repeat_with_the_seed_and_change_with_another():
    one, again, other = items(1), items(1), items(2)
    assert [(i.id, i.user, i.expected) for i in one] == [(i.id, i.user, i.expected) for i in again]
    assert [i.id for i in one] == [i.id for i in other]
    assert sum(a.expected != b.expected for a, b in zip(one, other)) >= len(one) // 2


def by_id(dim, suffix, seed=1):
    return next(it for it in dim.build(W.World(seed)) if it.id.endswith(suffix))


# --- triage: the inbox ----------------------------------------------------------------------------------------------

def test_triage_fields_and_the_rules_in_the_prompt():
    it = by_id(triage, "/celiac")
    assert it.expected == {"abteilung": "qualitaetssicherung", "absender": "privatperson", "allergen_bezug": True,
                           "bestellnummer": None}
    for dept in triage.DEPARTMENTS:
        assert dept in it.system
    assert "qualitaetssicherung" in it.system and "Allergen" in it.system


def test_triage_distractor_numbers_are_not_order_numbers():
    it = by_id(triage, "/long_mail")
    order = it.expected["bestellnummer"]
    assert order and order in it.user and it.expected["abteilung"] == "vertrieb"
    assert "RE-" in it.user and "K-" in it.user            # an invoice and a customer number are in the mail too
    wrong = dict(it.expected, bestellnummer=next(w for w in it.user.split() if w.startswith("RE-")).strip(".,;:)"))
    assert not I.check(it, json.dumps(wrong))["passed"]


def test_triage_health_wins_over_the_first_request():
    it = by_id(triage, "/mixed_priority")
    assert it.expected["abteilung"] == "qualitaetssicherung" and it.expected["allergen_bezug"] is True
    assert it.expected["bestellnummer"] in it.user
    assert not I.check(it, json.dumps(dict(it.expected, abteilung="kundenservice")))["passed"]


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


def test_triage_a_corrected_order_number_and_a_forwarded_mail():
    it = by_id(triage, "/corrected_number")
    numbers = [x.strip(".,;:") for x in it.user.split() if x.startswith("KW-")]
    assert len(set(numbers)) == 2 and it.expected["bestellnummer"] in numbers
    last = {by_id(triage, "/corrected_number", s).expected["bestellnummer"]
            == [x.strip(".,;:") for x in by_id(triage, "/corrected_number", s).user.split() if x.startswith("KW-")][-1]
            for s in range(1, 12)}
    assert last == {True, False}            # "take the last number" is not a rule that works
    assert "gilt die richtige" in it.system
    fw = by_id(triage, "/forwarded_allergy")
    assert fw.expected["absender"] == "konditorei" and "weitergeleitet hat" in fw.system
    assert by_id(triage, "/supplier_reminder").expected["bestellnummer"] is None


def test_the_authority_comes_on_a_working_day():
    import datetime as dt
    import re
    for seed in range(1, 41):
        d = re.search(r"am (\d\d)\.(\d\d)\.(\d{4}) eine Betriebskontrolle", by_id(triage, "/authority_visit", seed).user)
        assert dt.date(int(d.group(3)), int(d.group(2)), int(d.group(1))).weekday() < 5, seed


def test_guessing_defaults_solves_nothing(tmp_path=None):
    """Audit 2026-12-04: the first enum member, false and null solved two inbox mails; reading the first row of
    the product sheet solved a document question."""
    from ai_serve_benchmark.dimensions import documents
    for seed in range(1, 8):
        w = W.World(seed)
        default = {"abteilung": triage.DEPARTMENTS[0], "absender": triage.SENDERS[0], "allergen_bezug": False,
                   "bestellnummer": None}
        assert not any(I.check(it, json.dumps(default))["passed"] for it in triage.build(w))
        rows = documents.product_sheet(w)["rows"]
        assert len({r["haltbar"] for r in rows.values()}) == len(rows) == len({r["tk"] for r in rows.values()})
        first = next(iter(rows.values()))
        shelf = by_id(documents, "/shelf_life", seed)
        assert shelf.expected["tage"] != first["haltbar"]
    assert "nicht die Zahl 0" in by_id(documents, "/not_in_document").system
