"""A coding harness (an agent that reads files, edits them and runs commands on a model's say) works only inside a
box (ai_serve_benchmark/agentbox.py). The rules:

- the box is the Java box's (bubblewrap: own process table, no home, no project, read-only system) with one work
  directory to write in and a throw-away home;
- it has no network of its own. One door leads out: a local address inside the box that reaches the model
  server, and there only the paths a chat needs (`/v1/chat/completions`, `/v1/responses`, `/v1/models`) -- not
  the server's management API, which trusts every caller on this machine, and no other host or port;
- the harness's own program folder is read only; time, memory, processes and output are limited as for Java;
- what comes back is the work directory's files (bounded in number and size) and the harness's output.

Threat: a model that makes the harness run hostile commands, and a harness that does more than asked."""
import http.server
import json
import threading
from pathlib import Path

import pytest

from ai_serve_benchmark import agentbox as A

pytestmark = pytest.mark.skipif(bool(A.available()), reason=f"no agent box here: {A.available()}")


class _Server(http.server.BaseHTTPRequestHandler):
    seen = []

    def _answer(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        type(self).seen.append((self.command, self.path, body))
        if self.path == "/v1/chat/completions" and b'"stream": true' in body:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            last = json.dumps({"choices": [], "usage": {"prompt_tokens": 900, "completion_tokens": 40,
                                                         "prompt_tokens_details": {"cached_tokens": 800}}})
            for piece in ("eins", "zwei", last, "[DONE]"):
                self.wfile.write(f"data: {piece}\n\n".encode())
                self.wfile.flush()
            return
        out = json.dumps({"path": self.path, "echo": body.decode(),
                          "usage": {"prompt_tokens": 100, "completion_tokens": 7}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)
    do_GET = do_POST = do_DELETE = do_PUT = _answer

    def log_message(self, *a):
        pass


@pytest.fixture()
def server():
    _Server.seen = []
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Server)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def sh(script, server, files=None, **more):
    return A.run(["/bin/sh", "-c", script], files or {}, model_server=server, **more)


PY = "/usr/bin/python3 -c"


def test_a_command_runs_in_the_work_directory_and_its_files_come_back(server):
    r = sh("cat in.txt > out.txt; echo fertig; mkdir sub; echo x > sub/y.txt", server, {"in.txt": "hallo"})
    assert r["exit"] == 0 and r["out"].strip() == "fertig"
    assert r["files"]["out.txt"] == "hallo" and r["files"]["sub/y.txt"] == "x\n" and r["files"]["in.txt"] == "hallo"


def test_the_model_server_is_reached_through_the_door_and_only_its_chat_paths(server):
    code = ("import urllib.request,urllib.error,json\n"
            "def ask(m,p,b=None):\n"
            "    try:\n"
            "        r=urllib.request.urlopen(urllib.request.Request(BASE+p,data=b,method=m),timeout=5); return r.status\n"
            "    except urllib.error.HTTPError as e: return e.code\n"
            "    except Exception as e: return type(e).__name__\n"
            "import os; BASE=os.environ['MODEL_SERVER']\n"
            "print(ask('POST','/v1/chat/completions',b'{}'), ask('GET','/v1/models'), ask('POST','/v1/responses',b'{}'))\n"
            "print(ask('POST','/api/stop',b'{}'), ask('GET','/api/status'), ask('POST','/v1/images/generations',b'{}'),"
            " ask('GET','/v1/../api/status'), ask('DELETE','/v1/models'), ask('GET','/'))\n")
    r = sh(f"{PY} \"$CODE\"", server, env={"CODE": code})
    lines = r["out"].split("\n")
    assert lines[0] == "200 200 200", r["out"]
    assert lines[1] == "403 403 403 403 403 403", r["out"]
    assert sorted(p for _, p, _ in _Server.seen) == ["/v1/chat/completions", "/v1/models", "/v1/responses"]


def test_a_streamed_answer_arrives_piece_by_piece(server):
    code = ("import urllib.request,os\n"
            "r=urllib.request.urlopen(urllib.request.Request(os.environ['MODEL_SERVER']+'/v1/chat/completions',"
            "data=b'{\"stream\": true}',method='POST'),timeout=5)\nprint(r.read().decode())")
    r = sh(f"{PY} \"$CODE\"", server, env={"CODE": code})
    assert "data: eins" in r["out"] and "data: [DONE]" in r["out"]


def test_no_other_host_and_no_other_port_of_this_machine(server):
    real = server.rsplit(":", 1)[1]
    code = ("import socket\n"
            "def can(h,p):\n"
            "    try: socket.create_connection((h,p),timeout=2).close(); return 'OPEN'\n"
            "    except Exception: return 'closed'\n"
            f"print(can('127.0.0.1',{real}), can('127.0.0.1',8030), can('127.0.0.1',22), can('1.1.1.1',443), can('192.168.0.1',80))")
    r = sh(f"{PY} \"$CODE\"", server, env={"CODE": code})
    assert r["out"].split() == ["closed"] * 5, r["out"]         # the real server's port is not there, only the door


def test_home_and_project_are_not_there_and_the_tools_folder_cannot_be_written(server, tmp_path):
    tools = tmp_path / "tool"
    tools.mkdir()
    (tools / "run.sh").write_text("#!/bin/sh\necho werkzeug\n")
    (tools / "run.sh").chmod(0o755)
    here = str(Path(__file__).resolve().parent.parent)
    r = sh(f"ls {Path.home()} 2>&1 | head -1; ls {here} 2>&1 | head -1; /tool/run.sh; "
           "(echo x > /tool/new) 2>/dev/null && echo WROTE || echo no; echo $HOME; touch $HOME/ok && echo home-ok",
           server, tools={"/tool": str(tools)})
    out = r["out"].splitlines()
    assert "No such file" in out[0] and "No such file" in out[1] and out[2] == "werkzeug" and out[3] == "no"
    assert out[4] != str(Path.home()) and out[5] == "home-ok" and not (tools / "new").exists()


def test_time_is_limited_and_what_was_written_until_then_still_comes_back(server):
    r = sh("echo a > early.txt; while true; do :; done", server, time_limit=3)
    assert r["timed_out"] and r["files"]["early.txt"] == "a\n"


def test_the_environment_holds_only_what_is_given(server, monkeypatch):
    monkeypatch.setenv("AI_SERVE_API_KEY", "streng-geheim")
    r = sh("env", server, env={"OPENAI_API_KEY": "dummy"})
    assert "streng-geheim" not in r["out"] and "OPENAI_API_KEY=dummy" in r["out"] and "MODEL_SERVER=http://127.0.0.1:" in r["out"]


def test_only_a_bounded_number_and_size_of_files_come_back(server):
    r = sh(f"i=0; while [ $i -lt {A.MAX_FILES + 50} ]; do echo x > f$i.txt; i=$((i+1)); done; "
           f"head -c {A.MAX_FILE + 1000} /dev/zero > big.bin; ln -s /etc/passwd link.txt", server)
    assert len(r["files"]) <= A.MAX_FILES and "big.bin" not in r["files"] and "link.txt" not in r["files"]


def test_file_names_given_to_the_box_cannot_leave_it(server):
    for name in ("../x", "/etc/x", "a/../../x", ""):
        with pytest.raises(A.Refused):
            A.run(["/bin/true"], {name: "x"}, model_server=server)
    with pytest.raises(A.Refused):
        A.run(["/bin/true"], {}, model_server="http://example.org:80")       # the door leads to this machine only


def test_tokens_are_read_from_a_plain_and_a_streamed_answer():
    """What a harness costs is counted at the door: OpenAI's usage, else llama.cpp's own timings."""
    plain = json.dumps({"usage": {"prompt_tokens": 120, "completion_tokens": 30,
                                  "prompt_tokens_details": {"cached_tokens": 100}}}).encode()
    assert A.tokens_in(plain) == {"prompt": 120, "completion": 30, "cached": 100}
    stream = (b'data: {"choices": [{"delta": {"content": "a"}}]}\n\n'
              b'data: {"choices": [], "timings": {"prompt_n": 50, "cache_n": 400, "predicted_n": 9}}\n\n'
              b"data: [DONE]\n\n")
    assert A.tokens_in(stream) == {"prompt": 450, "completion": 9, "cached": 400}
    assert A.tokens_in(b"kein json") == {"prompt": 0, "completion": 0, "cached": 0}
    both = json.dumps({"usage": {"prompt_tokens": 5, "completion_tokens": 2},
                       "timings": {"prompt_n": 1, "cache_n": 4, "predicted_n": 2}}).encode()
    assert A.tokens_in(both) == {"prompt": 5, "completion": 2, "cached": 4}


def test_the_door_adds_up_the_tokens_of_every_answer(server):
    code = ("import urllib.request,os\n"
            "B=os.environ['MODEL_SERVER']+'/v1/chat/completions'\n"
            "for b in (b'{}', b'{\"stream\": true}', b'{}'):\n"
            "    urllib.request.urlopen(urllib.request.Request(B,data=b,method='POST'),timeout=5).read()\n")
    r = sh(f"{PY} \"$CODE\"", server, env={"CODE": code})
    assert r["exit"] == 0, r["out"]
    assert r["tokens"] == {"prompt": 1100, "completion": 54, "cached": 800}
    assert r["requests"] == {"/v1/chat/completions": 3}
    assert [c["prompt"] for c in r["calls"]] == [100, 900, 100]       # each answer on its own, in order
    assert r["compactions"] == 0 and r["conversations"] >= 0


def _req(system, *turns):
    msgs = [{"role": "system", "content": system}] + [{"role": r, "content": c} for r, c in turns]
    return json.dumps({"model": "m", "messages": msgs}).encode()


def test_a_compaction_is_a_conversation_whose_history_was_rewritten():
    """Seen at the door, for any harness: a conversation (known by its system prompt and first task) normally only
    grows. When a later request no longer carries the earlier messages, the history was compacted. Each
    conversation is followed on its own, so a harness talking in two at once is counted right."""
    h = A.History()
    a1 = _req("Du bist ein Coder.", ("user", "Behebe X"))
    a2 = _req("Du bist ein Coder.", ("user", "Behebe X"), ("assistant", "lese"), ("tool", "datei"))
    b1 = _req("Du bist ein Prüfer.", ("user", "Prüfe Y"))                  # a second conversation, side by side
    a3 = _req("Du bist ein Coder.", ("user", "Behebe X"), ("assistant", "lese"), ("tool", "datei"),
              ("assistant", "ändere"))
    b2 = _req("Du bist ein Prüfer.", ("user", "Prüfe Y"), ("assistant", "ok"))
    a4 = _req("Du bist ein Coder.", ("user", "Behebe X"), ("user", "Zusammenfassung: gelesen, geändert"))
    a5 = _req("Du bist ein Coder.", ("user", "Behebe X"), ("user", "Zusammenfassung: gelesen, geändert"),
              ("assistant", "weiter"))
    for body in (a1, a2, b1, a3, b2, a4, a5):
        h.see(body)
    assert h.compactions == 1 and h.conversations == 2
    h.see(b"kein json")                                         # unreadable bodies are left out
    assert h.compactions == 1


def test_the_harness_own_compaction_events_are_counted():
    out = "\n".join([json.dumps({"type": "step", "part": {"type": "text"}}),
                      json.dumps({"type": "compaction.started"}), json.dumps({"type": "session.compacted"}),
                      "plain text mentioning compaction", json.dumps({"type": "part", "part": {"type": "compaction"}})])
    assert A.reported_compactions(out) == 2       # a start and its end are one; a part of type compaction is one
    assert A.reported_compactions("") == 0


def test_the_harness_own_count_reads_past_the_output_limit(server):
    """Only MAX_OUT of a harness's output is kept, but its compaction events are counted over all of it."""
    code = ("import json,sys\n"
            "print('x'*200000)\n"
            "print(json.dumps({'type':'session.compacted'}))\n")
    r = sh(f"{PY} \"$CODE\"", server, env={"CODE": code})
    assert len(r["out"]) <= 64_000 and r["reported_compactions"] == 1
