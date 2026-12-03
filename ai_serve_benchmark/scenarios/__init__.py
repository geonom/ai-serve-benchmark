"""Every test the benchmark runs, in this order."""
from ai_serve_benchmark.scenarios import chat_rules, support_tools

ALL = [support_tools.SCENARIO, chat_rules.SCENARIO]
