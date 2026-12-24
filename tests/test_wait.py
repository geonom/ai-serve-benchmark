"""The wait per task: tokens a run wrote (the model's) over the speed measured on one card (the card's)."""
from ai_serve_benchmark import wait

GPUS = {"gpus": [{"index": 0, "name": "NVIDIA GeForce RTX 3090"}, {"index": 1, "name": "NVIDIA GeForce RTX 4060 Ti"}]}


def speed(model, card, write_tps, wait_s=0.5, started="2026-12-15T10:00:00"):
    return {"kind": "speed", "model": model, "started": started, "server": GPUS, "instance": {"gpu_ids": [card]},
            "points": [{"aimed": a, "prompt_tokens": n, "ctx_size": n + 1100, "read_tps": 2000.0, "written": 200,
                        "write_tps": t, "wait_s": w}
                       for a, n, t, w in ((500, 600, write_tps * 1.1, 0.1), (2000, 2083, write_tps, wait_s),
                                          (8000, 8000, write_tps * 0.8, 3.0))]}


def result(model, attempts):
    return {"model": model, "dimensions": {"triage": {"items": {"a": {"attempts": attempts}}},
                                           "webpage": {"items": {"b": {"attempts": [{"tokens": 9000, "passed": False}]}}}}}


def test_one_model_file_however_it_is_named():
    assert wait.model_key("/m/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf") == "qwen4-35b-a3b-ud-q4_k_xl"
    assert wait.model_key("qwen4-35b-a3b-ud-q4_k_xl") == "qwen4-35b-a3b-ud-q4_k_xl"


def test_seconds_per_task_are_tokens_over_the_cards_writing_speed_plus_reading_a_prompt():
    speeds = [speed("/x/a.gguf", 0, 100.0), speed("/x/a.gguf", 1, 50.0)]
    r = result("a.gguf", [{"tokens": 1000, "passed": True}, {"tokens": 3000, "passed": False}])
    pts = wait.points([r], speeds, "RTX 3090", dims=["triage"])
    assert pts == [("a.gguf", 2000 / 100.0 + 0.5, 50.0)]
    assert wait.points([r], speeds, "RTX 4060 Ti", dims=["triage"])[0][1] == 2000 / 50.0 + 0.5
    assert wait.points([r], speeds, "RTX 3090")[0][2] == 100 / 3          # all tasks it ran: the webpage too


def test_a_model_without_a_measurement_on_that_card_is_left_out_and_the_later_measurement_wins():
    speeds = [speed("a.gguf", 0, 100.0, started="2026-12-01"), speed("a.gguf", 0, 200.0, started="2026-12-15"),
              speed("b.gguf", 1, 80.0)]
    rs = [result("a.gguf", [{"tokens": 2000, "passed": True}]), result("b.gguf", [{"tokens": 10, "passed": True}])]
    pts = wait.points(rs, speeds, "RTX 3090", dims=["triage"])
    assert [p[0] for p in pts] == ["a.gguf"] and pts[0][1] == 2000 / 200.0 + 0.5
    assert wait.best_card(speeds, rs) in ("RTX 3090", "RTX 4060 Ti")
    assert wait.best_card(speeds + [speed("b.gguf", 0, 90.0)], rs) == "RTX 3090"


def test_runs_without_an_answer_do_not_count():
    r = result("a.gguf", [{"tokens": 1000, "passed": True}, {"error": "server gone", "tokens": 0}])
    assert wait.points([r], [speed("a.gguf", 0, 100.0)], "RTX 3090", dims=["triage"])[0][2] == 100.0


def test_a_later_measurement_at_long_prompts_only_does_not_replace_one_near_the_quick_tests_prompt():
    near = speed("a.gguf", 0, 100.0, started="2026-12-01")
    long_only = dict(speed("a.gguf", 0, 60.0, started="2026-12-15"))
    long_only["points"] = [p for p in long_only["points"] if p["aimed"] == 8000]
    assert wait.card_speeds([near, long_only], "RTX 3090")["a"] == (100.0, 0.5)
    assert wait.card_speeds([long_only, near], "RTX 3090")["a"] == (100.0, 0.5)
