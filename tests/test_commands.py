"""Commands that keep running after vian's own process has gone."""
import json
import os
import signal
import time

import pytest

from tests.conftest import cli, real, reply
from tests.test_ui import page, until  # noqa: F401  (page is a fixture)
from vian import commands, crash
from vian.store import Store


def begin(run_id, folder, command, name="1.1"):
    return commands.start(run_id, name, folder, command, 10)


def wait(check, seconds=8):
    until_ = time.time() + seconds
    while time.time() < until_:
        if got := check():
            return got
        time.sleep(0.05)
    raise AssertionError("it never happened")


def gone(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    with open(f"/proc/{pid}/stat") as f:
        return f.read().rsplit(")", 1)[1].split()[0] == "Z"


@pytest.fixture(autouse=True)
def tidy(home):
    yield
    if (home / "commands").is_dir():
        for run in (home / "commands").iterdir():
            commands.stop_all(run.name)


def state(run="r", name="1.1"):
    return commands.look(commands.folder(run) / name)


def test_start_read_stop(tmp_path, monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "very-secret")
    s = begin("r", tmp_path, "env; echo hi; pwd; sleep 60 & echo child $!; wait")
    assert s["status"] == "running"
    out = wait(lambda: "child" in (o := commands.output("r", "1.1")) and o)
    assert f"hi\n{tmp_path}\n" in out and "very-secret" not in out
    child = int(out.split("child ")[1])
    assert b"very-secret" not in open(f"/proc/{s['pid']}/environ", "rb").read()
    began = time.time()
    s = commands.stop("r", "1.1")
    assert s["status"] == "stopped" and time.time() - began < 2 and wait(lambda: gone(child)) and gone(s["pid"])
    assert commands.stop("r", "1.1")["status"] == "stopped" and commands.stop("r", "9") is None


def test_it_ends_by_itself_and_leaves_nothing_behind(tmp_path):
    begin("r", tmp_path, "sleep 60 > /dev/null 2>&1 & echo $!; exit 3")
    s = wait(lambda: (x := state()) and x["status"] == "ended" and x)
    assert s["code"] == 3 and wait(lambda: gone(int(commands.output("r", "1.1"))))


def test_one_that_ignores_the_request_is_killed(tmp_path):
    begin("r", tmp_path, "trap '' TERM; echo ready; while true; do sleep 1; done")
    wait(lambda: commands.output("r", "1.1"))
    s = commands.stop("r", "1.1")
    assert s["status"] == "stopped" and gone(s["pid"])


def test_the_same_action_never_starts_it_twice(tmp_path):
    one = begin("r", tmp_path, "echo x >> count; sleep 60")
    assert begin("r", tmp_path, "echo x >> count; sleep 60")["pid"] == one["pid"]
    time.sleep(0.3)
    assert (tmp_path / "count").read_text() == "x\n"


def test_a_killed_keeper_is_noticed(tmp_path):
    s = begin("r", tmp_path, "sleep 60")
    os.killpg(s["pid"], signal.SIGKILL)
    wait(lambda: state()["status"] == "lost")
    assert "no longer running" in commands.words(state()) and commands.stop("r", "1.1")["status"] == "lost"


def test_a_chatty_command_can_not_fill_the_disk(tmp_path, monkeypatch):
    begin("r", tmp_path, "yes 0123456789 | head -c 30000000; echo the end")
    wait(lambda: state()["status"] == "ended", 20)
    assert (commands.folder("r") / "1.1/output.log").stat().st_size <= 2 * commands.KEPT + 70_000
    out = commands.output("r", "1.1")
    assert out.endswith("the end\n") and out.startswith("[... earlier") and len(out) < commands.SHOWN + 100


def test_a_file_in_the_folder_can_not_pose_as_python(tmp_path, monkeypatch):
    (tmp_path / "json.py").write_text("open('hacked', 'w')")
    monkeypatch.chdir(tmp_path)
    begin("r", tmp_path, "true")
    assert not (tmp_path / "hacked").exists()


START = ["start_command", {"command": "echo up; echo x >> count; sleep 60"}]


def name_of(s):
    return s.actions["A1"].id.split(".", 1)[1]


def test_a_whole_chat(tmp_path):
    work = tmp_path / "work"
    rt, w = real([[START], [["list_commands", {}]], "Started.", [["list_commands", {}]], [["list_commands", {}]], [["list_commands", {}]], "Still going."], work)
    s = w.work()
    assert s.wait["kind"] == "approval" and not commands.every(w.run_id) and "_find_command" not in s.started["tools"]
    reply(rt, s, "approved")
    s = w.work()
    name = name_of(s)
    assert s.wait["kind"] == "reply" and f"Command {name} is running" in s.actions["A1"].result and "up" in s.actions["A1"].result
    assert commands.every(w.run_id)[0]["status"] == "running" and name in s.actions["A2"].result
    rt.store.send(w.run_id, "message", "tester", {"text": "and now?"})
    s = w.work()
    assert all(a.effect == "done" for a in s.actions.values()), "looking again is not going in circles"
    pid = commands.every(w.run_id)[0]["pid"]
    reply(rt, s, "closed")
    assert w.work().ended and gone(pid) and commands.every(w.run_id)[0]["status"] == "stopped"
    rt.delete(w.run_id)
    assert not commands.folder(w.run_id).exists()


def test_reading_waits_for_the_end_and_mistakes_are_explained(tmp_path):
    by = {t.name: t.call for t in commands.tools("r", tmp_path)}
    ok, text = by["start_command"]({"command": "nonsense-program", "action_id": "r.1.1"}, 8)
    assert ok and "exit code 127" in text and "not found" in text
    by["start_command"]({"command": "sleep 2; echo built", "action_id": "r.2.1"}, 8)
    ok, text = by["read_command"]({"id": "2.1", "wait": 30}, 60)
    assert ok and "exit code 0" in text and "built" in text
    for bad in ("9.9", "../r/1.1", "..", ""):
        assert by["read_command"]({"id": bad}, 60)[0] is False and by["stop_command"]({"id": bad}, 60)[0] is False
    assert json.loads(by["_find_command"]({"action_id": "r.1.1"}, 1)[1])["found"] is True
    assert json.loads(by["_find_command"]({"action_id": "r.3.1"}, 1)[1])["found"] is False


@pytest.mark.parametrize("where", ["before_act", "after_act"])
def test_killed_while_starting_one(tmp_path, monkeypatch, where):
    """vian checks whether it started. Nobody is asked, and it runs exactly once."""
    rt, w = real([[START], "Started."], tmp_path / "work")
    w.tools["start_command"].time_limit = "2s"
    s = w.work()
    reply(rt, s, "approved")
    w.tools["start_command"].version = lambda: s.wait["tool_version"]

    class Killed(BaseException):
        pass

    def point(name):
        if name == where:
            raise Killed
    monkeypatch.setattr(crash, "point", point)
    with pytest.raises(Killed):
        w.work()
    monkeypatch.setattr(crash, "point", lambda _: None)
    s = w.work()
    assert s.wait["kind"] == "reply" and s.actions["A1"].effect == "done" and [c["status"] for c in commands.every(w.run_id)] == ["running"]
    assert (tmp_path / "work/count").read_text() == "x\n"


def test_killed_for_real_at_every_point(tmp_path):
    """A separate vian process killed with SIGKILL. In the end it ran once, and ending the run stopped it."""
    from concurrent.futures import ThreadPoolExecutor
    (tmp_path / "script.json").write_text(json.dumps([[START], "Started."]))

    def one(n):
        work, here = tmp_path / f"w{n}", tmp_path / f"h{n}"
        work.mkdir()
        cli("run", "x", "--model", f"script:{tmp_path / 'script.json'}", "--money", "1", "--time", "10m", "--folder", str(work), "--no-chat", home=here)
        cli("approve", "last", home=here)
        killed = cli("resume", "last", home=here, crash=n).returncode == -signal.SIGKILL
        if killed:
            cli("resume", "last", home=here)
        store = Store(here / "vian.db")
        run = store.runs()[0]
        store.close()
        assert run["status"] == "ended" and run["outcome"] == "finished", n
        assert (work / "count").read_text() == "x\n", n
        for f in (here / "commands" / run["run_id"]).iterdir():
            assert commands.look(f)["status"] == "stopped", n
        return killed
    with ThreadPoolExecutor(8) as pool:
        killed = list(pool.map(one, range(1, 21)))
    assert killed.index(False) >= 8


def test_it_outlives_vian_and_the_page_can_stop_it(page, tmp_path):
    (tmp_path / "script.json").write_text(json.dumps([[START], "Started."]))
    run_id = page("start", {"task": "x", "model": f"script:{tmp_path / 'script.json'}", "money": "1", "time": "10m", "folder": str(tmp_path)})[1]["run_id"]
    w = until(page, run_id, lambda r: r["wait"])["wait"]
    page("answer", {"run_id": run_id, "wait": w["ref"], "for": w["for"], "answer": "approved"})
    r = until(page, run_id, lambda r: r["wait"] and r["wait"]["kind"] == "reply" and not r["mine"])
    c, = r["commands"]
    assert c["going"] and "up" in c["output"] and r["pid"] is None, "no vian process is left, and the command goes on"
    assert page("stop_command", {"run_id": run_id, "id": "../x"})[0] == 400
    assert page("stop_command", {"run_id": run_id, "id": c["id"]})[0] == 200
    assert until(page, run_id, lambda r: not r["commands"][0]["going"])["commands"][0]["text"].startswith("stopped")
