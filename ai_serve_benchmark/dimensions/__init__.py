"""The dimensions the benchmark runs, in this order."""
from ai_serve_benchmark.dimensions import documents, extraction, tables, tools, triage

ALL = [triage, extraction, documents, tables, tools]
