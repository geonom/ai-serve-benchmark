"""Sampling as the maker recommends it (owner, 2026-12-04: temperature 0 is not interesting; the standard is the
recommendation for the model and the kind of task, where the maker's model card gives one).

Each entry of the table was read on the maker's page and names it. A model without an entry gets no sampling
parameters at all: the server's defaults apply -- with llama.cpp those are the settings the model file itself
carries (`general.sampling.*`, written from the maker's generation config)."""
from ai_serve_benchmark import sampling as S


def test_qwen3_follows_its_card_by_thinking_mode():
    off = S.recommended("Qwen3-0.6B-Q8_0.gguf", thinking=False, task="general")
    on = S.recommended("Qwen3-0.6B-Q8_0.gguf", thinking=True, task="general")
    assert off.params == {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0}
    assert on.params == {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0}
    assert "huggingface.co/Qwen/Qwen3-0.6B" in off.source


def test_qwen35_differs_by_task():
    general = S.recommended("Qwen3.5-4B-Q8_0.gguf", thinking=False, task="general")
    assert general.params == {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5}
    coding = S.recommended("Qwen3.5-4B-Q8_0.gguf", thinking=True, task="coding")
    assert coding.params["temperature"] == 0.6 and coding.params["presence_penalty"] == 0.0
    # the card gives no coding set without thinking: the general one applies
    assert S.recommended("Qwen3.5-4B-Q8_0.gguf", thinking=False, task="coding").params == general.params


def test_names_are_matched_as_families_not_as_substrings():
    assert S.recommended("qwen3.5-9b-q6_k.gguf", False, "general").params["presence_penalty"] == 1.5
    assert "presence_penalty" not in S.recommended("Qwen3-4B-Q8_0.gguf", False, "general").params
    assert S.recommended("/models/Qwen3.5-4B-UD-Q4_K_XL.gguf", False, "general").params["top_k"] == 20


def test_a_model_without_an_entry_gets_nothing_and_says_so():
    r = S.recommended("granite-4.2-8b-q4_k_m.gguf", thinking=False, task="general")
    assert r.params == {} and "server default" in r.source
    assert S.recommended("some-new-model.gguf", False, "general").params == {}


def test_no_entry_ever_uses_greedy_decoding():
    for e in S.TABLE:
        assert e.params.get("temperature", 1) > 0 and e.source.startswith("https://")


def test_names_with_a_prefix_or_an_ollama_tag_are_recognised():
    """Audit 2026-12-04: bartowski's and Ollama's names start differently and silently got no parameters."""
    for name in ("Qwen_Qwen3-8B-Q4_K_M.gguf", "qwen3:8b", "unsloth_Qwen3.5-4B.gguf", "qwen3.5:4b"):
        assert S.recommended(name, False, "general").params.get("top_k") == 20, name
    assert "presence_penalty" in S.recommended("qwen3.5:4b", False, "general").params
    assert "presence_penalty" not in S.recommended("qwen3:8b", False, "general").params
    assert S.recommended("myqwen3-clone.gguf", False, "general").params == {}


def test_gemma_4_gets_googles_one_set_in_both_modes_also_by_other_names():
    """2026-12-14: without it PolyStrata decoded Gemma greedily (llama.cpp read the same values from the file)."""
    for name in ("gemma-4-12b-it-qat-q4_0.gguf", "/models/gemma-4-26B-A4B-it-UD-Q4_K_M.gguf",
                 "gemma4:26b-a4b-it-mtp-q4_K_M", "gemma-4-26b-a4b-ud-q4_k_m"):
        for thinking in (False, True):
            assert S.recommended(name, thinking, "coding").params == {"temperature": 1.0, "top_p": 0.95, "top_k": 64}
    assert S.recommended("gemma-3-12b-it.gguf", False, "general").params == {}


def test_lfm25_8b_gets_liquids_set_and_other_lfm_sizes_nothing():
    for thinking in (False, True):
        r = S.recommended("LFM2.5-8B-A1B-Q4_K_M.gguf", thinking, "coding")
        assert r.params == {"temperature": 0.2, "top_k": 80, "repetition_penalty": 1.05}
        assert "LiquidAI/LFM2.5-8B-A1B" in r.source
    assert S.recommended("LFM2.5-24B-A2B-QAD-Q4_0.gguf", False, "general").params == {}
