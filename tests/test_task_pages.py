"""docs/tasks/ stays in step with the code: the request the benchmark builds today for a quick-test case is the one
its page shows (regenerate with scripts/task_pages.py)."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _pages():
    spec = importlib.util.spec_from_file_location("task_pages", ROOT / "scripts" / "task_pages.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_compared_task_has_a_page():
    from ai_serve_benchmark import runner
    for dim in runner.COMPARED:
        assert (ROOT / "docs" / "tasks" / f"{dim}.md").exists(), dim


def test_the_recorded_requests_are_todays():
    tp = _pages()
    for dim in ("triage", "tools"):
        items = tp.record([dim])
        assert len(items) == 3
        for iid, reqs in items.items():
            name = iid.split("/", 1)[1]
            saved = json.loads((ROOT / "docs" / "tasks" / "files" / dim / name / "request.json").read_text())
            assert tp.strip_images(reqs[0], dim, name) == saved, f"{iid}: run scripts/task_pages.py"
