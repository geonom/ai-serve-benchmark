"""The dimensions the benchmark runs, in this order."""
from ai_serve_benchmark.dimensions import code, documents, extraction, tables, tools, triage, vision

ALL = [triage, extraction, documents, tables, tools, vision, code]
