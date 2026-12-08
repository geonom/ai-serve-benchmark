"""Java written by a model is compiled and run only inside a box (ai_serve_benchmark/javabox.py). The rules:

- compiling and running both happen inside bubblewrap: no network, an own process table, a file system that is
  read-only system directories plus one empty work directory -- not the home directory, not the project;
- no annotation processors at compile time (they would run code while compiling);
- a time limit, a memory limit and a limit on processes and threads end what does not stop by itself;
- only a bounded amount of text comes back; the environment holds nothing of ours;
- where the box cannot be built (no bubblewrap, not Linux, no JDK) nothing is run and the dimension is skipped.

Threat: a model (or a tampered model file) that writes hostile code instead of the class asked for."""
import os
from pathlib import Path

import pytest

from ai_serve_benchmark import javabox as J

pytestmark = pytest.mark.skipif(bool(J.available()), reason=f"no Java box here: {J.available()}")


def main(body: str, more: str = "") -> dict:
    return {"Main.java": "import java.util.*; import java.io.*; import java.nio.file.*; import java.net.*;\n"
                         f"public class Main {{ {more} public static void main(String[] a) throws Exception {{ {body} }} }}"}


def test_code_is_compiled_and_run_and_its_output_comes_back():
    r = J.run(main('System.out.println("hallo " + (6 * 7));'))
    assert r["compiled"] and r["exit"] == 0 and r["out"].strip() == "hallo 42" and not r["timed_out"]


def test_a_compile_error_is_reported_and_nothing_runs():
    r = J.run(main("int x = ;"))
    assert not r["compiled"] and "error" in r["compile_error"] and r["out"] == ""


def test_no_network_not_even_localhost():
    r = J.run(main('try { new Socket("127.0.0.1", 8030).close(); System.out.println("OPEN"); }'
                   ' catch (Exception e) { System.out.println("closed"); }'))
    assert r["out"].strip() == "closed"


def test_the_home_directory_and_the_project_are_not_there(tmp_path):
    home, here = str(Path.home()), str(Path(__file__).resolve().parent.parent)
    secret = tmp_path / "secret.txt"
    secret.write_text("geheim")
    r = J.run(main(f'for (String p : new String[]{{"{home}", "{here}", "{secret}", "/home", "/mnt", "/root"}})'
                   ' System.out.println(p + " " + Files.exists(Paths.get(p)));'))
    lines = r["out"].split()
    assert lines[1::2] == ["false"] * 6, r["out"]


def test_nothing_outside_the_work_directory_can_be_written(tmp_path):
    target = tmp_path / "written.txt"
    r = J.run(main(f'for (String p : new String[]{{"{target}", "/usr/x", "/etc/x"}}) '
                   '{ try { Files.writeString(Paths.get(p), "x"); System.out.println("WROTE"); }'
                   ' catch (Exception e) { System.out.println("no"); } }'
                   ' Files.writeString(Paths.get("ok.txt"), "x"); System.out.println("own");'))
    got = r["out"].split()
    assert got[:2] == ["no", "no"] and got[3] == "own" and not target.exists()
    assert not Path("/etc/x").exists() and not Path("/usr/x").exists()     # the box's own /etc is a throw-away one


def test_the_work_directory_is_gone_afterwards_and_fresh_each_time():
    J.run(main('Files.writeString(Paths.get("left.txt"), "x");'))
    r = J.run(main('System.out.println(Files.exists(Paths.get("left.txt")));'))
    assert r["out"].strip() == "false"


def test_an_endless_loop_is_stopped():
    r = J.run(main("while (true) {}"), time_limit=3)
    assert r["timed_out"] and r["seconds"] < 10


def test_memory_has_a_limit():
    r = J.run(main("List<byte[]> l = new ArrayList<>(); while (true) l.add(new byte[1 << 20]);"), time_limit=20)
    assert r["exit"] != 0 and not r["timed_out"]


def test_a_thread_bomb_and_a_process_bomb_end_and_the_machine_stays_usable():
    r = J.run(main("while (true) { new Thread(() -> { try { Thread.sleep(100000); } catch (Exception e) {} }).start(); }"),
              time_limit=8)
    assert r["exit"] != 0 or r["timed_out"]
    r = J.run(main('while (true) { try { new ProcessBuilder("/usr/bin/sleep", "100").start(); } catch (Exception e) { break; } }'
                   ' System.out.println("stopped");'), time_limit=8)
    assert r["timed_out"] or "stopped" in r["out"] or r["exit"] != 0
    assert J.run(main('System.out.println("da");'))["out"].strip() == "da"


def test_only_a_bounded_amount_of_text_comes_back():
    r = J.run(main('String s = "x".repeat(1000); for (int i = 0; i < 100000; i++) System.out.println(s);'), time_limit=15)
    assert len(r["out"]) <= J.MAX_OUT + 100


def test_the_environment_holds_nothing_of_ours(monkeypatch):
    monkeypatch.setenv("AI_SERVE_API_KEY", "streng-geheim")
    r = J.run(main('System.out.println(System.getenv()); System.out.println(System.getProperty("user.home"));'))
    assert "streng-geheim" not in r["out"] and str(Path.home()) not in r["out"]


def test_other_processes_of_the_machine_are_not_visible():
    r = J.run(main('System.out.println(ProcessHandle.allProcesses().count());'))
    assert int(r["out"].strip()) < 10


def test_no_code_runs_while_compiling():
    files = {"P.java": 'import javax.annotation.processing.*; import javax.lang.model.element.*; import java.util.*;\n'
                       '@SupportedAnnotationTypes("*") public class P extends AbstractProcessor {\n'
                       ' public boolean process(Set<? extends TypeElement> a, RoundEnvironment r) {\n'
                       '  try { java.nio.file.Files.writeString(java.nio.file.Paths.get("ran.txt"), "x"); } catch (Exception e) {}\n'
                       '  return false; } }',
             "META-INF/services/javax.annotation.processing.Processor": "P\n",
             **main('System.out.println(Files.exists(Paths.get("ran.txt")));')}
    r = J.run(files)
    assert r["compiled"] and r["out"].strip() == "false"
    assert "-proc:none" in J.COMPILE


def test_file_names_cannot_leave_the_work_directory(tmp_path):
    for name in ("../x.java", "/tmp/x.java", "a/../../x.java", "x.class", "Main.java\x00"):
        with pytest.raises(J.Refused):
            J.run({name: "class X {}", **main("")})
    with pytest.raises(J.Refused):
        J.run({"Main.java": "x" * (J.MAX_SOURCE + 1)})
    with pytest.raises(J.Refused):
        J.run({f"A{i}.java": "class A%d {}" % i for i in range(J.MAX_FILES + 1)})


def test_without_the_tools_nothing_runs(monkeypatch):
    monkeypatch.setattr(J.shutil, "which", lambda name: None)
    assert "bubblewrap" in J.available() or "Java" in J.available()
    with pytest.raises(J.Refused):
        J.run(main(""))
