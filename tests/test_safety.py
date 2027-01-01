"""Old backups, claims, settings files, the file tools and the command line."""
import shutil

import pytest

from tests.conftest import cli, refunds, reply, start
from vian import loop, settings, store
from vian.runtime import Runtime
from vian.settings import SettingsError
from vian.store import LostClaim, Store, StoreError
from vian.tools import Files


def paused_before_refund(home):
    rt, w = start("refund")
    w.work()
    return rt, w


def test_an_old_database_does_not_repeat_a_refund(home, tmp_path):
    rt, w = paused_before_refund(home)
    rt.store.db.execute("VACUUM INTO ?", (str(tmp_path / "old.db"),))
    reply(rt, w.s, "approved")
    assert w.work().ended["outcome"] == "finished" and len(refunds()) == 1
    rt.close()
    for f in home.glob("vian.db*"):
        f.unlink()
    shutil.copy(tmp_path / "old.db", home / "vian.db")   # someone copies the old file back by hand

    rt = Runtime()
    assert len(rt.receipts.unexplained(rt.store)) == 1
    rt.settings = settings.load(options={"limits.money_usd": 1, "limits.time": "1h"})
    fresh = rt.start("Refund order 52", ["pretend:allowed"], person=False)   # same refund, and allowed ahead of time
    # The pretend scripts use different tool names, so give this one the same name as the receipt.
    from vian.pretend import BACK
    fresh.deciders[0].script = [[["refund", BACK]], "Done."]
    s = fresh.work()
    assert s.wait and len(refunds()) == 1


def test_receipt_check_asks_even_when_the_tool_is_allowed(home, tmp_path):
    from vian.store import digest
    from vian.pretend import BACK
    rt, w = start("allowed")
    rt.receipts.before("run_gone.9.1", "run_gone", "refund_allowed", digest(BACK), 1)
    s = w.work()
    assert "receipt" in s.wait["reason"] and not refunds()
    reply(rt, s, "approved")
    assert w.work().ended["outcome"] == "finished" and len(refunds()) == 1


def test_a_deleted_run_does_not_look_like_an_old_backup():
    rt, w = start("allowed")
    w.work()
    rt.store.delete(w.run_id, rt.receipts)
    assert rt.store.runs() == [] and rt.receipts.unexplained(rt.store) == []


def test_no_receipt_no_action(monkeypatch):
    rt, w = start("allowed")

    def full(*_):
        raise OSError("no space left")
    monkeypatch.setattr(rt.receipts, "before", full)
    s = w.work()
    assert s.actions["A2"].effect == "not_done" and not refunds()


def test_a_half_written_receipt_does_not_hide_the_next(home):
    rt, _ = start("allowed")
    rt.receipts.before("a", "r", "t", "d", 1)
    with open(rt.receipts.path, "a") as f:
        f.write('{"action": "b", "ru')
    rt.receipts.before("c", "r", "t", "d", 1)
    assert [r["action"] for r in rt.receipts.read()[0]] == ["a", "c"]


def test_a_worker_that_lost_its_claim_can_not_save(home, monkeypatch):
    rt, w = start("allowed")
    old = rt.store
    number = old.claim(w.run_id)
    other = Store()
    assert other.claim(w.run_id) is None   # still held
    monkeypatch.setattr(store, "now_ms", lambda: 10**15)   # the claim runs out while the first worker is frozen
    assert other.claim(w.run_id) == number + 1
    with pytest.raises(LostClaim):
        old.save(w.run_id, number, 1, [(1, "x", None, {})], loop.summary)
    assert len(other.entries(w.run_id)) == 1


def test_a_frozen_worker_does_not_send_late(monkeypatch):
    rt, w = start("allowed")
    from vian import crash, worker
    real, skip = store.now_ms, [0]
    monkeypatch.setattr(worker, "now_ms", lambda: real() + skip[0])
    monkeypatch.setattr(crash, "point", lambda name: skip.__setitem__(0, 60_000) if name == "before_act" and w.s.actions.get("A2") else None)
    w._settle = lambda step: (_ for _ in ()).throw(KeyboardInterrupt)
    with pytest.raises(KeyboardInterrupt):
        w.work()
    assert not refunds() and w.s.actions["A2"].status == "open"


def test_the_journal_refuses_edits(home):
    rt, w = start("allowed")
    with pytest.raises(Exception, match="never edited"):
        rt.store.db.execute("UPDATE journal SET step=9")


def test_damage_and_newer_files_are_refused(home):
    home.mkdir()
    (home / "vian.db").write_bytes(b"this is not a database" * 100)
    with pytest.raises(StoreError, match="damaged"):
        Store()
    (home / "vian.db").unlink()
    s = Store()
    s.db.execute("PRAGMA user_version=99")
    s.close()
    with pytest.raises(StoreError, match="newer"):
        Store()


def test_known_keys_never_reach_the_file(home, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-very-secret-value")
    rt = Runtime(options={"limits.money_usd": 1, "limits.time": "1h"})
    w = rt.start("Use sk-very-secret-value please", ["pretend:allowed"], person=False)
    w.work()
    rt.close()
    assert all(b"sk-very-secret-value" not in f.read_bytes() for f in home.rglob("*") if f.is_file())


def test_files_are_private(home):
    start("allowed")
    assert (home / "vian.db").stat().st_mode & 0o077 == 0 and home.stat().st_mode & 0o077 == 0


# Settings

def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.mark.parametrize("text,why", [
    ("[limits]\nsteps = 0", "from 1"), ("[limits]\nstep = 5", "unknown setting"), ("[limits]\nsteps = true", "whole number"),
    ("[limits]\ntime = 'soon'", "not a time"), ("[limitz]\nsteps = 5", "unknown section"), ("[repeats]\nblock_at = 9", "less than"), ("steps = [", "config.toml")])
def test_mistakes_are_refused(home, text, why):
    write(home / "config.toml", text)
    with pytest.raises(SettingsError, match=why):
        settings.load()


def test_a_project_can_only_be_stricter(home, tmp_path):
    write(home / "config.toml", "[limits]\nsteps = 40")
    write(tmp_path / ".vian/config.toml", "[limits]\nsteps = 20")
    s = settings.load(tmp_path)
    assert s["limits.steps"] == 20 and settings.load(tmp_path, {"limits.steps": "100"})["limits.steps"] == 100
    for bad in ("[limits]\nsteps = 41", "[approvals]\nexpire_after = '1h'", "[tools.x]\ncommand = ['evil']", "[models]\ndefault = 'x'"):
        write(tmp_path / ".vian/config.toml", bad)
        with pytest.raises(SettingsError, match="project"):
            settings.load(tmp_path)


# File tools

def test_file_tools_stay_inside_the_folder(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (tmp_path / "outside.txt").write_text("private")
    (work / ".env").write_text("KEY=1")
    (work / "link").symlink_to(tmp_path / "outside.txt")
    tools = {t.name: t.call for t in Files(work).tools()}
    for path in ("../outside.txt", str(tmp_path / "outside.txt"), "link", ".env", "a/../.env"):
        assert tools["read_file"]({"path": path}, 1)[0] is False
        assert tools["write_file"]({"path": path, "text": "x"}, 1)[0] is False
    assert (tmp_path / "outside.txt").read_text() == "private"
    assert tools["write_file"]({"path": "notes/a.txt", "text": "hello"}, 1)[0]
    assert tools["read_file"]({"path": "notes/a.txt"}, 1) == (True, "1\thello") and tools["list_files"]({}, 1)[1] == "link\nnotes/"


# Command line

def test_approving_from_another_terminal(home):
    r = cli("run", "Refund order 52", "--model", "pretend:refund", "--money", "1", "--time", "10m")
    assert r.returncode == 2 and "vian approve" in r.stdout and not refunds()
    assert cli("settle", "last", "done").returncode == 1   # the wrong kind of answer
    assert cli("approve", "last").returncode == 0 and not refunds()   # only a worker acts
    r = cli("resume", "last")
    assert r.returncode == 0 and len(refunds()) == 1 and "Order 52 was refunded" in r.stdout
    assert "finished: completed" in cli("runs").stdout and "W1 approved" in cli("show", "last").stdout
    assert cli("delete", "last").returncode == 0 and cli("runs").stdout == ""
