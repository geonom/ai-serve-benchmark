"""The benchmark's own small web server for its results pages, started by ai-serve like any app (manifest
`llama-serve.service.json`). Rules (ai_serve_benchmark/serve.py):

- it listens on loopback only -- who else may reach it is ai-serve's decision (Apps & Services), never the app's;
- it only reads: GET and HEAD, nothing else;
- it serves only files of the built site, by name from a list made at build time -- no path is ever joined from
  the request, so there is nothing to traverse; no directory listings;
- the `Host` must name this machine (a page of another site cannot read the results through a rebound name);
  more names only through BENCHMARK_ALLOWED_HOSTS;
- every answer forbids scripts and outside content (Content-Security-Policy), so even a page that held markup a
  model wrote could do nothing -- the front page (overview.py) alone may run its one script, allowed by its hash;
- the site is rebuilt when a result file was added or changed.

Threat: a web page open in the owner's browser, or another program on the machine, asking this port."""
import http.client
import json
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from ai_serve_benchmark import runner, serve
from test_runner import FakeServer


@pytest.fixture
def running(tmp_path):
    runner.run("http://127.0.0.1:1", "m.gguf", quick=True, out_dir=tmp_path / "results", transport=FakeServer(),
               only=["triage"])
    (tmp_path / "results" / "secret.txt").write_text("not for the web", encoding="utf-8")
    srv = serve.make(tmp_path / "results", tmp_path / "site", port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv, tmp_path
    srv.shutdown()


def ask(srv, path, method="GET", host=None):
    port = srv.server_address[1]
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.putrequest(method, path, skip_host=True)
    c.putheader("Host", host if host is not None else f"127.0.0.1:{port}")
    c.endheaders()
    r = c.getresponse()
    return r.status, dict(r.getheaders()), r.read()


def test_it_listens_on_loopback_only_and_refuses_another_address(tmp_path):
    assert serve.BIND == "127.0.0.1"
    with pytest.raises(ValueError):
        serve.make(tmp_path, tmp_path / "site", port=0, bind="0.0.0.0")


def test_the_pages_are_served_and_the_root_is_the_front_page(running):
    srv, _ = running
    status, headers, body = ask(srv, "/")
    assert status == 200 and b"ai-serve-benchmark" in body and headers["Content-Type"].startswith("text/html")
    assert ask(srv, "/overview.html")[2] == body and b'href="index.html"' in body     # every answer: one click
    status, _, index = ask(srv, "/index.html")                   # the site's own overview stays where it was
    assert status == 200 and b"m.gguf" in index and index != body
    assert ask(srv, "/style.css")[1]["Content-Type"].startswith("text/css")
    assert ask(srv, "/t-triage-stufe_1.html")[0] == 200
    assert ask(srv, "/health")[0] == 200
    assert ask(srv, "/", method="HEAD")[2] == b""


@pytest.mark.parametrize("path", ["/../results/secret.txt", "/..%2fresults%2fsecret.txt", "/%2e%2e/results/secret.txt",
                                  "//etc/passwd", "/secret.txt", "/results/", "/.", "/style.css/../../results/secret.txt",
                                  "/index.html%00.css", "/nope.html", "/" + "a" * 5000])
def test_nothing_but_the_built_pages_can_be_read(running, path):
    srv, _ = running
    status, _, body = ask(srv, path)
    assert status in (400, 404, 414) and b"not for the web" not in body and b"root:" not in body


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH", "OPTIONS"])
def test_it_only_reads(running, method):
    assert ask(running[0], "/", method=method)[0] in (405, 501)


def test_the_host_must_name_this_machine(running, monkeypatch):
    srv, _ = running
    port = srv.server_address[1]
    for host in (f"localhost:{port}", f"127.0.0.1:{port}", f"[::1]:{port}", "localhost"):
        assert ask(srv, "/", host=host)[0] == 200, host
    for host in ("evil.example", f"evil.example:{port}", "", "127.0.0.1.evil.example", "localhost.evil.example"):
        assert ask(srv, "/", host=host)[0] == 403, host
    monkeypatch.setenv("BENCHMARK_ALLOWED_HOSTS", "box.tailnet.example, other")
    assert ask(srv, "/", host="box.tailnet.example:18097")[0] == 200
    assert ask(srv, "/", host="evil.example")[0] == 403


def test_every_answer_forbids_scripts_and_outside_content(running):
    for path in ("/index.html", "/style.css", "/nope.html", "/t-triage-stufe_1.html"):
        headers = ask(running[0], path)[1]
        csp = headers["Content-Security-Policy"]
        assert "default-src 'none'" in csp and "script-src" not in csp and "img-src data:" in csp
        assert headers["X-Content-Type-Options"] == "nosniff" and headers["Referrer-Policy"] == "no-referrer"


def test_the_front_page_may_run_only_its_own_script(running):
    from ai_serve_benchmark import overview
    for path in ("/", "/overview.html"):
        headers = ask(running[0], path)[1]
        csp = headers["Content-Security-Policy"]
        assert "default-src 'none'" in csp and "img-src data:" in csp
        assert csp.split("script-src", 1)[1].split(";", 1)[0].strip() == f"'{overview.script_hash()}'"
        assert headers["X-Content-Type-Options"] == "nosniff" and headers["Referrer-Policy"] == "no-referrer"


def test_a_new_result_shows_up_without_a_restart(running):
    srv, tmp_path = running
    assert b'"second"' not in ask(srv, "/")[2] and b"second.gguf" not in ask(srv, "/index.html")[2]
    first = json.loads(next((tmp_path / "results").glob("*.json")).read_text(encoding="utf-8"))
    first.update(model="second.gguf", per_level=1)          # one case a level: what the front page shows
    (tmp_path / "results" / "second.json").write_text(json.dumps(first), encoding="utf-8")
    assert b'"second"' in ask(srv, "/")[2] and b"second.gguf" in ask(srv, "/index.html")[2]


def test_the_manifest_is_what_ai_serve_expects():
    manifest = json.loads((Path(__file__).parent.parent / "llama-serve.service.json").read_text(encoding="utf-8"))
    assert manifest["bind"] == "127.0.0.1" and manifest["command"] == ["./run.sh"] and manifest["id"] == "benchmark"
    assert manifest["env"]["PORT"] == "{port}" and 1024 <= manifest["port"] <= 65535 and manifest["port"] != 8030
    assert manifest["health_path"] == "/health" and len(manifest["description"]) <= 300
    assert set(manifest) <= {"$schema", "id", "name", "description", "command", "env", "port", "bind", "match",
                             "open_path", "health_path", "category", "icon", "identity", "maturity", "ui"}
    run = Path(__file__).parent.parent / "run.sh"
    assert run.exists() and "ai_serve_benchmark" in run.read_text(encoding="utf-8")
    if sys.platform != "win32":     # Windows keeps no execute bit (git's own records it: git ls-files -s run.sh)
        assert run.stat().st_mode & 0o111
