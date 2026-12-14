"""The engines page: the same model file through several inference engines on rented boxes of a few graphics cards."""
import json

from ai_serve_benchmark import engines


def _box(root, label, card, vram, cpu, runs, full_log=""):
    d = root / label
    d.mkdir(parents=True)
    (d / "box.json").write_text(json.dumps({"card": card, "vram_gb": vram, "cpu": cpu, }))
    (d / "full.log").write_text(full_log)
    for (engine, model, ctx), points in runs.items():
        r = d / f"{engine}-{model}-{ctx}"
        r.mkdir()
        (r / "info.txt").write_text(f"engine={engine} model={model} ctx={ctx} base=x name=y\n")
        (r / f"speed-20261214-120000-{model}.json").write_text(json.dumps({
            "kind": "speed", "model": model, "timed": "client",
            "points": [{"aimed": a, "prompt_tokens": a, "read_tps": rd, "write_tps": wr,
                        "runs": [{"prompt_tokens": a, "read_tps": rd, "write_tps": wr}] if wr is not None else
                                [{"prompt_tokens": None, "read_tps": None, "write_tps": None}]}
                       for a, rd, wr in points]}))
    return d


def test_runs_are_read_with_their_box_and_failures_keep_their_reason(tmp_path):
    _box(tmp_path, "b8", "RTX 3060 Ti", 8, "Core i7-12700",
         {("llamacpp", "q4", 131072): [(8000, 252.0, 28.3), (120000, 259.0, 26.4)],
          ("polystrata", "q4", 262144): [(120000, 1410.0, 57.7), (250000, None, None)]},
         full_log="FAIL ollama q4 131072: create\nFAIL lmstudio q4 131072: load\n")
    runs = engines.load(tmp_path)
    ok = {(r["engine"], r["ctx"]): r for r in runs}
    assert ok[("llamacpp", 131072)]["card"] == "RTX 3060 Ti" and ok[("llamacpp", 131072)]["vram_gb"] == 8
    assert engines.cell(ok[("llamacpp", 131072)], 8000) == (28.3, 252.0)
    # a size the server answered without a single token is no figure: it is shown as refused, not as zero
    assert engines.cell(ok[("polystrata", 262144)], 250000) is None
    assert ok[("polystrata", 262144)]["refused"] == {250000: "answered without a token"}
    failed = {(r["engine"], r["ctx"]): r for r in runs if r["failed"]}
    assert failed[("ollama", 131072)]["failed"] == "create" and failed[("lmstudio", 131072)]["failed"] == "load"


def test_a_later_success_hides_an_earlier_failure_of_the_same_run(tmp_path):
    _box(tmp_path, "b16", "RTX 4060 Ti", 16, "Ryzen 5 3600XT",
         {("ollama", "q4", 131072): [(8000, 290.0, 25.9)]},
         full_log="FAIL ollama q4 131072: create\nDONE ollama q4 131072\n")
    runs = engines.load(tmp_path)
    assert len(runs) == 1 and not runs[0]["failed"] and engines.cell(runs[0], 8000) == (25.9, 290.0)


def test_the_page_groups_by_card_size_and_names_engines_and_models_plainly(tmp_path):
    _box(tmp_path, "b8", "RTX 3060 Ti", 8, "Core i7-12700",
         {("llamacpp", "q4", 131072): [(8000, 252.0, 28.3)], ("polystrata", "q4", 131072): [(8000, 1184.0, 80.3)]},
         full_log="FAIL lmstudio q4 131072: load\n")
    _box(tmp_path, "b12", "RTX 3060", 12, "Xeon E5-2696 v3",
         {("llamacpp", "q4", 131072): [(8000, 196.0, 4.6)]})
    html = engines.page(engines.load(tmp_path))
    assert html.index("8 GB") < html.index("12 GB")
    assert "Qwen4-35B-A3B UD-Q4_K_XL" in html and "PolyStrata" in html and "llama.cpp" in html
    assert "80.3" in html and "1,184" in html and "did not load" in html
    assert "<script" not in html


def test_nothing_a_box_wrote_becomes_markup(tmp_path):
    _box(tmp_path, "b8", "RTX <b>3060</b>", 8, "<img src=x>", {("llamacpp", "q4", 131072): [(8000, 1.0, 1.0)]})
    html = engines.page(engines.load(tmp_path))
    assert "<img" not in html and "<b>3060" not in html


def test_the_same_card_on_two_machines_is_put_side_by_side(tmp_path):
    _box(tmp_path, "xeon", "RTX 3060", 12, "Xeon E5-2696 v3", {("llamacpp", "q4", 131072): [(8000, 196.0, 4.6)]})
    _box(tmp_path, "ryzen", "RTX 3060", 12, "Ryzen 5 3600X", {("llamacpp", "q4", 131072): [(8000, 464.0, 34.8)]})
    pairs = engines.same_card(engines.load(tmp_path))
    (card, boxes), = pairs.items()
    assert card == ("RTX 3060", 12) and {b["cpu"] for b in boxes} == {"Xeon E5-2696 v3", "Ryzen 5 3600X"}


def test_llamacpp_is_named_with_its_draft_head_only_where_it_had_one():
    assert engines.engine_name("llamacpp", "g26") == "llama.cpp, MTP draft head"
    assert engines.engine_name("llamacpp", "q4") == "llama.cpp"
    assert engines.engine_name("llamacpp-nomtp", "g26") == "llama.cpp"


def test_the_computers_table_names_the_bandwidths_the_parts_allow(tmp_path):
    d = _box(tmp_path, "b8", "RTX 5060", 8, "AMD EPYC 7K62", {("llamacpp", "q4", 131072): [(8000, 364.0, 19.2)]})
    (d / "box.json").write_text(json.dumps({"card": "RTX 5060", "vram_gb": 8, "cpu": "AMD EPYC 7K62", "host": {
        "ram_gb": 64, "vram_bw_gbs": 448, "pcie": "4.0 x8", "pcie_gbs": 15.8, "ram_max": "8 x DDR4-3200: 205 GB/s", "disk_read_gbs": 3.62}}))
    html = engines.page(engines.load(tmp_path))
    assert "448 GB/s" in html and "PCIe 4.0 x8: 15.8 GB/s" in html and "205 GB/s" in html and "64 GB" in html and "3.62 GB/s" in html


def test_basalt_runs_its_own_packs_and_gets_tables_of_its_own(tmp_path):
    _box(tmp_path, "bb16", "RTX 5060 Ti", 16, "Xeon", {("basalt", "g26", 131072): [(8000, 3000.0, 108.9)],
                                                     ("llamacpp", "g26", 131072): [(8000, 800.0, 40.0)]})
    runs = engines.load(tmp_path)
    assert {r["model"] for r in runs} == {"basalt-g26", "g26"}
    html = engines.page(runs)
    assert "Basalt&#x27;s NVFP4 pack" in html or "Basalt's NVFP4 pack" in html


def test_a_failed_basalt_run_stays_with_basalt_s_packs(tmp_path):
    _box(tmp_path, "bb16", "RTX 5060 Ti", 16, "Xeon", {("llamacpp", "q4", 131072): [(8000, 280.0, 46.8)]},
         full_log="FAIL basalt q4 131072: no start\n")
    runs = engines.load(tmp_path)
    assert {(r["engine"], r["model"]) for r in runs} == {("llamacpp", "q4"), ("basalt", "basalt-q4")}
