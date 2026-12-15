"""Sampling parameters as the model's maker recommends them, by model family, thinking mode and kind of task.

Every entry was read on the maker's own page (`source`) on the date given. A model without an entry gets no
parameters: the server's defaults apply -- with llama.cpp those are the settings the model file carries
(`general.sampling.*`, which converters write from the maker's generation config; Gemma 4 and MiniCPM5 files have
them). Greedy decoding (temperature 0) is never used: nobody runs these models that way, and Qwen's cards warn
against it."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

NONE_FOUND = "server default (the model file's own settings, where it carries them) -- no recommendation in the table"


@dataclass(frozen=True)
class Entry:
    family: str                      # regex searched in the model's name (lower case, without the path);
                                     # "Qwen_Qwen3-8B" (a prefix) and "qwen3:8b" (Ollama) are the same family
    thinking: Optional[bool]         # None: both modes
    tasks: Tuple[str, ...]           # "general", "coding", "reasoning"
    params: Dict[str, float]
    source: str
    read_on: str


@dataclass(frozen=True)
class Recommendation:
    params: Dict[str, float]
    source: str


_QWEN3 = "https://huggingface.co/Qwen/Qwen3-0.6B#best-practices"
_QWEN35 = "https://huggingface.co/Qwen/Qwen3.5-4B"
_QWEN4 = "https://huggingface.co/Qwen/Qwen4-35B-A3B"
_GEMMA4 = "https://huggingface.co/google/gemma-4-26B-A4B-it#1-sampling-parameters"
_LFM25_8B = "https://huggingface.co/LiquidAI/LFM2.5-8B-A1B"
TABLE = (
    # Qwen3 (the card of every size carries the same two sets)
    Entry(r"(?:^|[_/])qwen3[-:]", False, ("general", "coding", "reasoning"),
          {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0}, _QWEN3, "2026-12-04"),
    Entry(r"(?:^|[_/])qwen3[-:]", True, ("general", "coding", "reasoning"),
          {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0}, _QWEN3, "2026-12-04"),
    # Qwen3.5: by mode and task. Without thinking the card names "general" and "reasoning" sets but gives two
    # different "reasoning" sets in two places; only "general" is used, also for coding.
    Entry(r"(?:^|[_/])qwen3\.5[-:]", False, ("general", "coding", "reasoning"),
          {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5}, _QWEN35,
          "2026-12-04"),
    Entry(r"(?:^|[_/])qwen3\.5[-:]", True, ("general", "reasoning"),
          {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5}, _QWEN35,
          "2026-12-04"),
    Entry(r"(?:^|[_/])qwen3\.5[-:]", True, ("coding",),
          {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "presence_penalty": 0.0}, _QWEN35,
          "2026-12-04"),
    # Qwen4: one set per mode, not split by task (card: Quickstart and Best Practices; the unsloth GGUF page says
    # the same)
    Entry(r"(?:^|[_/])qwen4[-:]", False, ("general", "coding", "reasoning"),
          {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5}, _QWEN4,
          "2026-12-05"),
    Entry(r"(?:^|[_/])qwen4[-:]", True, ("general", "coding", "reasoning"),
          {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "presence_penalty": 0.0}, _QWEN4,
          "2026-12-05"),
    # Gemma 4: one set "across all use cases", both modes (card: Best Practices, 1. Sampling Parameters). The same
    # values stand in the GGUF files (general.sampling.*), so llama.cpp used them before this entry; servers that
    # read nothing from the file (PolyStrata decodes greedily when a request names no temperature) did not
    # (2026-12-14: Gemma there fell into loops like "1. 1. 1." until the token limit).
    Entry(r"(?:^|[_/])gemma-?4[-:]", None, ("general", "coding", "reasoning"),
          {"temperature": 1.0, "top_p": 0.95, "top_k": 64}, _GEMMA4, "2026-12-14"),
    # LFM2.5-8B-A1B: one set (card, Model Details: "Generation parameters"); a reasoning model, no split by mode or
    # task. Its GGUF files carry no general.sampling.*. llama.cpp takes repetition_penalty as its repeat_penalty.
    # Only this size: the 24B-A2B card was not read.
    Entry(r"(?:^|[_/])lfm2\.5-8b-a1b", None, ("general", "coding", "reasoning"),
          {"temperature": 0.2, "top_k": 80, "repetition_penalty": 1.05}, _LFM25_8B, "2026-12-15"),
)


def recommended(model: str, thinking: bool, task: str) -> Recommendation:
    name = re.split(r"[\\/]", model)[-1].lower()
    for e in TABLE:
        if re.search(e.family, name) and e.thinking in (None, thinking) and task in e.tasks:
            return Recommendation(dict(e.params), f"{e.source} (read {e.read_on})")
    return Recommendation({}, NONE_FOUND)
