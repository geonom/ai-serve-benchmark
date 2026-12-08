"""The dimensions the benchmark runs, in this order."""
from ai_serve_benchmark.dimensions import (code, documents, extraction, game, injection, java, judging, matching, planning,
                                           planning_tools, planning_tools_fast, privacy, privacy_tools, privacy_tools_long, privacy_tools_plain,
                                           privacy_tools_shown, scans,
                                           tables,
                                           tables_tools, tables_tools_fast, tools, triage, vision, webpage)

ALL = [triage, extraction, documents, tables, tables_tools, tables_tools_fast, matching, planning, planning_tools, planning_tools_fast, tools, injection, vision, scans, code,
       webpage, game, java, judging, privacy, privacy_tools_plain, privacy_tools, privacy_tools_shown,
       privacy_tools_long]
