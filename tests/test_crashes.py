"""Kill vian with SIGKILL at every place it saves, asks or acts. A refund must never be sent twice."""
import random
import signal
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.conftest import cli
from vian import loop
from vian.pretend import Payments
from vian.store import Store


def look(home):
    store = Store(home / "vian.db")
    runs = store.runs()
    entries = store.entries(runs[0]["run_id"]) if runs else []
    store.close()
    return runs, entries, Payments(home / "pretend-payments.jsonl").sent()


def finish(home):
    """Resume until the run ends, answering as a person who checks the real ledger would."""
    for _ in range(10):
        runs, entries, sent = look(home)
        if not runs or runs[0]["status"] == "ended":
            return
        s = loop.fold(entries)
        if s.wait and s.wait["kind"] == "approval":
            cli("approve", "last", home=home)
        elif s.wait:
            happened = any(r["id"] == s.wait["action_id"] for r in sent)
            cli("settle", "last", "done" if happened else "not-done", home=home)
        cli("resume", "last", home=home)
    raise AssertionError("the run never ended")


def one(folder, script, crashes):
    home = folder / f"{script}-{'-'.join(map(str, crashes))}"
    r = cli("run", "Refund order 52", "--model", f"pretend:{script}", "--money", "1", "--time", "10m", home=home, crash=crashes[0])
    killed = r.returncode == -signal.SIGKILL
    for again in crashes[1:]:
        cli("resume", "last", home=home, crash=again)
    finish(home)
    runs, entries, sent = look(home)
    if not runs:   # killed before the run was even saved, so nothing may have happened
        assert not sent
        return killed
    s = loop.fold(entries)
    assert len(sent) <= 1, f"{script} killed at {crashes}: the refund was sent {len(sent)} times"
    assert s.ended["outcome"] == "finished", (crashes, s.ended)
    if script != "blind" or killed is False:
        assert len(sent) == 1
    assert {k: runs[0][k] for k in ("status", "outcome", "reason", "spent", "set_aside", "wake_at")} == loop.summary(entries)
    assert s.set_aside == 0 and all(a.status == "finished" for a in s.actions.values())
    return killed


@pytest.mark.parametrize("script", ["allowed", "refund", "once", "blind", "mixed"])
def test_killed_at_every_point(tmp_path, script):
    with ThreadPoolExecutor(12) as pool:
        killed = list(pool.map(lambda n: one(tmp_path, script, [n]), range(1, 41)))
    points = killed.index(False)
    assert points >= 15 and not any(killed[points:]), "every place must be reached"


def test_killed_again_while_recovering(tmp_path):
    pick = random.Random(7)
    plans = [(s, [pick.randint(1, 22), pick.randint(1, 12), pick.randint(1, 8)]) for s in ("allowed", "mixed", "once", "refund") for _ in range(20)]
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(lambda p: one(tmp_path / str(p[0]), plans[p[0]][0], plans[p[0]][1]), enumerate(plans)))


def test_random_kills_lose_no_confirmed_save(tmp_path):
    """A child saves rows as fast as it can and prints each number only after the save is confirmed."""
    import subprocess
    import sys
    import time
    code = """
import sys; from vian.store import Store; from pathlib import Path
s = Store(Path(sys.argv[1]))
r = sys.argv[2] if len(sys.argv) > 2 else s.create_run('t', {})
c = s.claim(r); n = len(s.entries(r)); print(r, flush=True)
while True:
    n = s.save(r, c, n, [(0, 'x', None, {'n': n + 1})], lambda e: dict(status='running', outcome=None, reason=None, spent=0, set_aside=0, wake_at=None))
    print(n, flush=True)
"""
    db, run, pick = tmp_path / "vian.db", None, random.Random(3)
    for _ in range(60):
        p = subprocess.Popen([sys.executable, "-c", code, str(db), *([run] if run else [])], stdout=subprocess.PIPE, text=True)
        run = p.stdout.readline().strip()
        time.sleep(pick.random() * 0.05)
        p.kill()
        lines = [x for x in p.stdout.read().split("\n") if x]
        p.wait()
        store = Store(db)
        seqs = [e["seq"] for e in store.entries(run)]
        store.close()
        assert seqs == list(range(1, len(seqs) + 1))
        assert not lines or len(seqs) >= int(lines[-1])
