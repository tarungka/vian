"""Editing, reading part of a file, searching, the to-do list, and "always allow"."""
import json
import os
import signal
import stat

import pytest

from tests.conftest import cli, real, reply
from tests.test_chat import say
from vian import crash, loop, show
from vian.store import Store
from vian.tools import MOST_MATCHES, Files, Tool, update_todo


@pytest.fixture
def box(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    return work, {t.name: t for t in Files(work).tools()}


def test_edit_changes_one_place_and_nothing_else(box):
    work, tools = box
    f = work / "a.sh"
    f.write_bytes(b"one\r\ntwo\r\nthree\r\n")
    f.chmod(0o755)
    edit = lambda old, new: tools["edit_file"].call({"path": "a.sh", "old": old, "new": new}, 5)
    assert edit("two\nthree", "2\n3") == (True, "Changed a.sh at line 2")
    assert f.read_bytes() == b"one\r\n2\r\n3\r\n" and stat.S_IMODE(f.stat().st_mode) == 0o755
    for old, new, why in (("four", "x", "not in"), ("\n", "x", "more than once"), ("", "x", "empty"), ("one", "one", "the same")):
        ok, text = edit(old, new)
        assert not ok and why in text
    (work / "b").write_text("aaa")
    assert not tools["edit_file"].call({"path": "b", "old": "aa", "new": "x"}, 5)[0], "overlapping places count too"
    (work / "c").write_bytes(b"\xff\xfe")
    assert not tools["edit_file"].call({"path": "c", "old": "a", "new": "x"}, 5)[0]
    assert sorted(os.listdir(work)) == ["a.sh", "b", "c"]


def test_the_preview_shows_every_change(box):
    work, tools = box
    (work / "a").write_text("".join(f"line {n}\n" for n in range(1, 101)))
    text, _ = tools["edit_file"].preview({"path": "a", "old": "line 50\nline 51", "new": "fifty\u202e\nline 51\nnew"})
    assert text.split("\n") == ["@@ line 47 @@", " line 47", " line 48", " line 49", "-line 50", "+fifty\\u202e", " line 51", "+new", " line 52", " line 53", " line 54"]
    text, _ = tools["edit_file"].preview({"path": "a", "old": "line 100\n", "new": "line 100"})
    assert "+line 100\n\\ no line break at the end" in text
    assert tools["edit_file"].preview({"path": "a", "old": "line 1\n", "new": ""})[0].startswith("@@ line 1 @@\n-line 1\n line 2")
    assert tools["write_file"].preview({"path": "new", "text": "--- x\n"})[0].endswith("+--- x")
    assert tools["write_file"].preview({"path": "a", "text": "x\n" * 5000})[0] is None, "too long to compare, so the whole text is shown"


def test_read_some_lines(box):
    work, tools = box
    (work / "a").write_text("a\nb\nc\nd\n")
    (work / "empty").write_text("")
    read = lambda **i: tools["read_file"].call(i, 5)
    assert read(path="a") == (True, "1\ta\n2\tb\n3\tc\n4\td")
    assert read(path="a", first=2, last=3) == (True, "2\tb\n3\tc\n[Lines 2 to 3 of 4]")
    assert read(path="a", first=4, last=99)[1].startswith("4\td")
    assert not read(path="a", first=5)[0] and not read(path="a", first=3, last=2)[0] and read(path="empty")[1] == "(empty)"


def test_search(box, tmp_path):
    work, tools = box
    for path, text in {"a.py": "x = 1\nTODO one", "src/b.py": "todo two", "src/c.txt": "TODO", ".secret": "todo", ".git/x": "todo",
                       "node_modules/m.py": "todo", "bin.dat": "todo\0"}.items():
        (work / path).parent.mkdir(exist_ok=True)
        (work / path).write_text(text)
    (tmp_path / "outside").write_text("todo")
    (work / "link").symlink_to(tmp_path / "outside")
    os.mkfifo(work / "pipe")
    find = lambda **i: tools["search_files"].call(i, 30)[1]
    assert find(name="*.py") == "a.py\nsrc/b.py" and find(name="src/*.py") == "src/b.py"
    assert find(text="todo") == "a.py:2: TODO one\nsrc/b.py:1: todo two\nsrc/c.txt:1: TODO"
    assert find(text="TODO", name="*.py") == "a.py:2: TODO one" and find(text="t.do") == "(nothing found)"
    assert find(text="todo", folder="src").startswith("src/b.py")
    assert not tools["search_files"].call({}, 30)[0] and not tools["search_files"].call({"text": "x", "folder": "../"}, 30)[0]
    (work / "many").write_text("hit\n" * 1000)
    out = find(text="hit").split("\n")
    assert len(out) == MOST_MATCHES + 1 and "Stopped at" in out[-1]
    assert "too long" in tools["search_files"].call({"text": "x"}, 0)[1]


def test_older_runs_still_recognise_their_tools():
    plain = Tool("x", "y", {})
    assert plain.version() == Tool("x", "y", {}, preview=lambda i: None).version() != Tool("x", "y", {}, always="z").version()
    assert Tool("refund", "a", {"properties": {}}).version() == "5088f3f783631213"


EDIT = ["edit_file", {"path": "a", "old": "one", "new": "two"}]


def test_an_edit_shows_the_change_and_asks(tmp_path):
    work = tmp_path / "work"
    rt, w = real([[EDIT], "Done."], work)
    (work / "a").write_text("one\n")
    s = w.work()
    assert s.wait["preview"] == "@@ line 1 @@\n-one\n+two" and "-one\n+two" in show.question(s) and (work / "a").read_text() == "one\n"
    reply(rt, s, "approved")
    s = w.work()
    assert (work / "a").read_text() == "two\n" and s.wait["kind"] == "reply" and not s.always


def test_an_edit_that_can_not_work_is_never_asked_about(tmp_path):
    rt, w = real([[EDIT], "Done."], tmp_path / "work")
    (tmp_path / "work/a").write_text("three")
    s = w.work()
    assert s.wait["kind"] == "reply" and s.waits == 1 and "not in a" in s.actions["A1"].result


@pytest.mark.parametrize("call", [EDIT, ["write_file", {"path": "a", "text": "new"}]])
def test_a_file_that_changed_after_the_approval_is_left_alone(tmp_path, call):
    rt, w = real([[call], "Done."], tmp_path / "work")
    f = tmp_path / "work/a"
    f.write_text("one\n")
    s = w.work()
    f.write_text("one\nand something you typed\n")
    reply(rt, s, "approved")
    s = w.work()
    assert "typed" in f.read_text() and "changed after" in s.actions["A1"].result


def test_always_allow_covers_file_changes_but_not_commands(tmp_path):
    script = [[EDIT], [["write_file", {"path": "b", "text": "x"}]], [["run_command", {"command": "echo 1 >> c"}]], [["run_command", {"command": "echo 1 >> c"}]],
              [["run_command", {"command": "echo 2 >> c"}]], "Done."]
    rt, w = real(script, tmp_path / "work")
    work = tmp_path / "work"
    (work / "a").write_text("one")
    s = w.work()
    reply(rt, s, "approved", always=True)
    s = w.work()
    assert (work / "b").read_text() == "x" and s.wait["tool"] == "run_command" and s.wait["always"] == "this exact command"
    started = next(e for e in rt.store.entries(w.run_id) if e["type"] == "action.started" and e["ref"] == "A2")
    assert "+x" in started["data"]["preview"], "the journal still shows what changed"
    reply(rt, s, "approved", always=True)
    s = w.work()
    assert (work / "c").read_text() == "1\n1\n" and "echo 2" in s.wait["inputs"]["command"], "a different command asks again"
    reply(rt, s, "rejected", always=True)
    s = w.work()
    assert len(s.always) == 2 and loop.fold(rt.store.entries(w.run_id)).always == s.always


def test_always_is_refused_where_it_was_not_offered():
    from tests.conftest import start
    rt, w = start("refund")
    s = w.work()
    reply(rt, s, "approved", always=True)
    assert w.work().always == {}


def test_an_edit_killed_halfway_asks_what_happened(tmp_path, monkeypatch):
    rt, w = real([[EDIT], "Done."], tmp_path / "work")
    w.tools["edit_file"].time_limit = "1s"
    (tmp_path / "work/a").write_text("one")
    s = w.work()

    class Killed(BaseException):
        pass

    def point(name):
        if name == "after_act":
            raise Killed
    w.tools["edit_file"].version = lambda: s.wait["tool_version"]
    reply(rt, s, "approved")
    monkeypatch.setattr(crash, "point", point)
    with pytest.raises(Killed):
        w.work()
    monkeypatch.setattr(crash, "point", lambda _: None)
    s = w.work()
    assert s.wait["kind"] == "unknown_result" and (tmp_path / "work/a").read_text() == "two"
    reply(rt, s, "done")
    assert w.work().wait["kind"] == "reply"


def test_killed_for_real_at_every_point(tmp_path, home):
    """A separate vian process, killed with SIGKILL, never edits twice and never loses an edit it reported."""
    (tmp_path / "script.json").write_text(json.dumps([[["read_file", {"path": "a"}]], [["write_file", {"path": "a", "text": "one\n"}]], "Done."]))
    for n in range(1, 40):
        work, here = tmp_path / f"w{n}", tmp_path / f"h{n}"
        work.mkdir()
        (work / "a").write_text("zero\n")
        r = cli("run", "x", "--model", f"script:{tmp_path / 'script.json'}", "--money", "1", "--time", "10m", "--folder", str(work), "--no-chat", home=here, crash=n)
        if r.returncode == 2:
            assert cli("approve", "last", "--always", home=here).returncode == 0
            if cli("resume", "last", home=here, crash=n).returncode != -signal.SIGKILL:
                break
        store = Store(here / "vian.db")
        runs = store.runs()
        store.close()
        if runs and runs[0]["status"] != "ended":
            cli("approve", "last", home=here)
            cli("resume", "last", home=here)
            cli("approve", "last", home=here)
            cli("resume", "last", home=here)
            assert (work / "a").read_text() == "one\n", n
    assert n > 10


def test_the_todo_list(tmp_path):
    items = [{"text": "look", "state": "done"}, {"text": "fix", "state": "doing"}]
    tool = update_todo()
    assert tool.call({"items": items}, 1) == (True, "Saved. 1 of 2 done.") and not tool.needs_approval()
    rt, w = real([[["update_todo", {"items": items}]], [["update_todo", {"items": [{"text": "x", "state": "maybe"}]}]], "Done."], tmp_path / "work")
    s = w.work()
    assert s.actions["A1"].effect == "done" and "not valid" in s.actions["A2"].result
    say(rt, s)
