"""A whole run of the web page dimension: the runner opens its own browser sandbox (so this file has none of its
own -- two sync browsers in one thread do not go together)."""
import pytest

from ai_serve_benchmark import item as I
from ai_serve_benchmark import sandbox
from ai_serve_benchmark import world as W
from ai_serve_benchmark.dimensions import webpage

pytestmark = pytest.mark.skipif(bool(sandbox.available()), reason=sandbox.available() or "")


def test_a_run_opens_the_answered_pages_and_scores_them_by_their_checks(tmp_path):
    from ai_serve_benchmark import runner
    gold = {}
    for it in webpage.build(W.World(1)):
        for seed in range(1, 6):
            v = I.for_run(it, seed)
            gold[v.user] = v

    def server(url, body, headers, timeout):
        if body is None:
            return 404, {}
        v = gold[body["messages"][-1]["content"]]
        page = v.reference if body["seed"] != 2 else webpage.original(webpage._case(W.World(1), 2))
        return 200, {"choices": [{"message": {"role": "assistant", "content": f"```html\n{page}\n```"},
                                  "finish_reason": "stop"}], "usage": {"completion_tokens": 900}}
    r = runner.run("http://x", "m", quick=True, out_dir=tmp_path, transport=server, only=["webpage"])
    items = r["dimensions"]["webpage"]["items"]
    assert [it["passed"] for it in items.values()] == [4, 4, 4] and all(it["runs"] == 5 for it in items.values())
    spoiled = next(a for a in items["webpage/stufe_3"]["attempts"] if a["seed"] == 2)
    assert spoiled["tests"][0] is True and not any(spoiled["tests"][1:])
