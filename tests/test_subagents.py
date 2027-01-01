"""Subagents: runs started by another run, paid from its money."""
import json
import signal
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.conftest import cli, real, reply
from tests.test_ui import page, until  # noqa: F401  (page is a fixture)
from vian import commands, deciders, loop, monitor, show, view
from vian.store import Store
from vian.worker import SUBAGENT, asking_subagent


def subagent(task, name="look"):
    return [SUBAGENT, {"name": name, "task": task}]


READ = [["read_file", {"path": "a"}]]


def family(rt, w):
    """The states of the subagents, in order, and a check that the money adds up."""
    s = loop.fold(rt.store.entries(w.run_id), w.run_id)
    found = [loop.fold(rt.store.entries(h), h) for h in rt.store.subagents(w.run_id)]
    own = sum(d.data["cost"] for d in s.decisions if d.kind != "open")
    over = [h for h in found if s.actions[h.started["subagent_of"]["action"]].status == "finished"]
    assert s.spent == own + sum(h.spent for h in over) and s.spent + s.set_aside <= s.started["money"]
    assert s.set_aside == sum(h.started["money"] for h in found if h not in over)
    return found


def test_three_work_side_by_side_and_report_back(tmp_path, monkeypatch):
    work = tmp_path / "work"
    rt, w = real({"": [[subagent("part ONE"), subagent("part TWO"), subagent("part THREE")], "All three are in."],
                  "ONE": [READ, "one says hi"], "TWO": [READ, "two says hi"], "THREE": [READ, "three says hi"]}, work)
    (work / "a").write_text("hello")
    together, most = [0], [0]
    ask = deciders.Pretend.ask

    def slow(self, request):
        if request.body["part"]:
            together[0] += 1
            most[0] = max(most[0], together[0])
            time.sleep(0.3)
            together[0] -= 1
        return ask(self, request)
    monkeypatch.setattr(deciders.Pretend, "ask", slow)
    s = w.work()
    assert s.wait["kind"] == "reply" and s.wait["result"] == "All three are in." and most[0] == 3
    assert [a.result.split("\n")[1] for a in s.actions.values()] == ["one says hi", "two says hi", "three says hi"]
    subagents = family(rt, w)
    assert len(subagents) == 3 and s.spent == 2000 + 3 * 2000 and s.set_aside == 0
    one = subagents[0]
    assert one.started["money"] == 200_000 and SUBAGENT not in one.started["tools"] and one.started["settings"]["limits.steps"] == 30
    assert view.build(one)[0]["text"].startswith("You are a subagent") and view.build(one)[0]["text"].endswith("part ONE")
    assert s.worked_ms < 1500, "working side by side counts once"
    t = monitor.turn(rt.store.entries(w.run_id), None, s.last_time, False)
    assert t["over"] and sum(t["totals"].values()) == t["end"] - t["start"]
    with pytest.raises(Exception, match="together with"):
        rt.delete(one.run_id)
    reply(rt, s, "closed")
    w.work()
    rt.delete(w.run_id)
    assert rt.store.runs() == [] and rt.receipts.unexplained(rt.store) == []


def test_limits_on_number_and_money(tmp_path):
    rt, w = real({"": [[subagent("X 1"), subagent("X 2"), subagent("X 3")], [subagent("X 4")], "Done."], "X": ["ok"]}, tmp_path / "work",
                 subagents__per_run=2, subagents__money_share=0.9, subagents__at_once=1)
    s = w.work()
    a = list(s.actions.values())
    assert [x.effect for x in a] == ["done", "done", "not_done", "not_done"] and "already started 2" in a[2].result
    given = [h.started["money"] for h in family(rt, w)]
    assert given[0] == (1_000_000 - 1000) // 2 and given[1] == given[0] // 2 + 1 or given[1] <= given[0] // 2 + 1
    rt, w = real({"": [[subagent("X")], "Done."], "X": ["ok"]}, tmp_path / "poor", limits__money_usd=0.01, subagents__money_share=0.01)
    assert "not enough money" in w.work().actions["A1"].result


def test_subagents_can_be_turned_off_or_only_read(tmp_path):
    rt, w = real({"": [[subagent("X")], "Done."], "X": ["ok"]}, tmp_path / "off", subagents__enabled=False)
    assert "no tool called" in w.work().actions["A1"].result and not rt.store.subagents(w.run_id)
    rt, w = real({"": [[subagent("X")], "Done."], "X": [[["write_file", {"path": "b", "text": "x"}]], "tried"]}, tmp_path / "read", subagents__permissions="read_only")
    w.work()
    h, = family(rt, w)
    assert "read_file" in h.started["tools"] and "write_file" not in h.started["tools"] and "no tool called" in h.actions["A1"].result
    assert not (tmp_path / "read/b").exists()


@pytest.mark.parametrize("script,options,says", [
    ([{"error": "401: no key", "temporary": False}], {}, "stopped early: model provider down"),
    ([[["list_files", {"folder": f"{n}"}]] for n in range(99)], {"limits__failures_in_a_row": 50, "subagents__steps": 3}, "stopped early: steps"),
    ([[subagent("more")], "no luck"], {}, "no tool called")])
def test_a_subagent_that_fails_is_only_a_result(tmp_path, script, options, says):
    rt, w = real({"": [[subagent("X"), subagent("FINE")], "I saw what happened."], "X": script, "FINE": ["fine"]}, tmp_path / "work", **options)
    s = w.work()
    assert s.wait["outcome"] == "finished" and says in s.actions["A1"].result and "fine" in s.actions["A2"].result
    if "steps" in says:
        assert "ran out of steps" in s.actions["A1"].result, "it still gives its best answer"
    family(rt, w)


WRITE = lambda path, text="x": [["write_file", {"path": path, "text": text}]]


def test_a_subagent_asks_the_person_while_others_go_on(tmp_path):
    rt, w = real({"": [[subagent("ONE", "writer"), subagent("TWO")], "Both done."], "ONE": [WRITE("one"), "wrote it"], "TWO": ["two"]}, tmp_path / "work")
    s = w.work()
    assert not s.wait and not s.ended and s.actions["A2"].status == "finished" and s.actions["A1"].status == "open"
    assert loop.next_step(s, s.last_time)["do"] == "subagents" and rt.store.runs()[0]["status"] == "running"
    h = asking_subagent(rt.store, w.run_id)
    assert show.question(h).startswith("Subagent A1 (writer) asks:") and "+x" in show.question(h)
    family(rt, w)
    assert w.work().actions["A1"].status == "open", "asking again changes nothing"
    reply(rt, h, "approved")
    s = w.work()
    assert s.wait["kind"] == "reply" and (tmp_path / "work/one").read_text() == "x" and s.set_aside == 0
    family(rt, w)


def test_always_allow_is_passed_on(tmp_path):
    rt, w = real({"": [WRITE("main"), [subagent("ONE")], "Done."], "ONE": [WRITE("one"), "wrote it"]}, tmp_path / "work")
    reply(rt, w.work(), "approved", always=True)
    assert w.work().wait["kind"] == "reply" and (tmp_path / "work/one").exists()


@pytest.mark.parametrize("ask", [True, False])
def test_two_subagents_making_the_same_change(tmp_path, ask):
    rt, w = real({"": [WRITE("main"), [subagent("ONE"), subagent("TWO")], "Done."], "ONE": [WRITE("same"), "a"], "TWO": [WRITE("same"), "b"]}, tmp_path / "work",
                 subagents__ask_on_same_change=ask)
    reply(rt, w.work(), "approved", always=True)
    s = w.work()
    h = asking_subagent(rt.store, w.run_id)
    assert bool(h) is ask
    if ask:
        assert "already did exactly this" in h.wait["reason"]
        reply(rt, h, "rejected")
        s = w.work()
    assert s.wait["kind"] == "reply"


def test_cancel_stops_the_subagents_first(tmp_path):
    rt, w = real({"": [[subagent("ONE"), subagent("TWO")], "Done."], "ONE": [WRITE("one"), "x"], "TWO": [WRITE("two"), "x"]}, tmp_path / "work")
    w.work()
    rt.store.send(w.run_id, "cancel", "tester", {"text": ""})
    s = w.work()
    assert s.ended["outcome"] == "cancelled" and all(h.ended["outcome"] == "cancelled" for h in family(rt, w)) and not list((tmp_path / "work").iterdir())


def test_cancel_while_one_is_thinking(tmp_path, monkeypatch):
    rt, w = real({"": [[subagent("ONE")], "Done."], "ONE": [[["list_files", {"folder": "."}]], "x"]}, tmp_path / "work")
    ask = deciders.Pretend.ask
    monkeypatch.setattr(deciders.Pretend, "ask", lambda self, r: (time.sleep(1.5 if r.body["part"] else 0), ask(self, r))[1])
    threading.Timer(0.5, lambda: Store().send(w.run_id, "cancel", "tester", {"text": ""})).start()
    s = w.work()
    assert s.ended["outcome"] == "cancelled" and family(rt, w)[0].ended["outcome"] == "cancelled"


def test_a_question_that_expires(tmp_path):
    rt, w = real({"": [[subagent("ONE")], "Done."], "ONE": [WRITE("one"), "x"]}, tmp_path / "work", approvals__expire_after="1s")
    w.work()
    time.sleep(1.1)
    assert "approval expired" in w.work().actions["A1"].result


def test_a_subagents_command_stops_with_the_subagent(tmp_path):
    rt, w = real({"": [[subagent("ONE")], "Done."], "ONE": [[["start_command", {"command": "sleep 60"}]], "x"]}, tmp_path / "work")
    w.work()
    reply(rt, asking_subagent(rt.store, w.run_id), "approved")
    w.work()
    assert [c["status"] for c in commands.every(rt.store.subagents(w.run_id)[0])] == ["stopped"]


def test_killed_for_real_at_every_point(tmp_path):
    """SIGKILL anywhere: the same subagents report back, each writes once, and the money adds up."""
    add = lambda n: [["run_command", {"command": f"echo {n} >> log{n}"}]]
    file = tmp_path / "script.json"
    file.write_text(json.dumps({"": [[subagent("ONE"), subagent("TWO"), subagent("THREE")], "Done."], **{k: [READ, add(k), "done"] for k in ("ONE", "TWO", "THREE")}}))

    def one(n):
        work, here = tmp_path / f"w{n}", tmp_path / f"h{n}"
        work.mkdir()
        (work / "a").write_text("a")
        killed = cli("run", "x", "--model", f"script:{file}", "--money", "1", "--time", "10m", "--set", "actions.time_limit=1s", "--folder", str(work), "--no-chat",
                     home=here, crash=n).returncode == -signal.SIGKILL
        for turn in range(12):
            store = Store(here / "vian.db")
            runs = {r["run_id"]: loop.fold(store.entries(r["run_id"]), r["run_id"]) for r in store.runs()}
            store.close()
            main = next((s for s in runs.values() if "subagent_of" not in s.started), None)
            if main is None:
                return killed
            if main.ended:
                break
            if s := next((s for s in runs.values() if s.wait), None):
                happened = s.wait["kind"] == "unknown_result" and (work / s.wait["inputs"]["command"].split(">> ")[1]).exists()
                r = cli("settle", "last", "done" if happened else "not-done", home=here) if s.wait["kind"] == "unknown_result" else cli("approve", "last", home=here)
                assert r.returncode == 0, r.stderr
            again = cli("resume", "last", home=here, crash=n if turn == 1 else None)
            killed |= again.returncode == -signal.SIGKILL
        assert main.ended and main.ended["outcome"] == "finished", (n, main.ended)
        subagents = [s for s in runs.values() if "subagent_of" in s.started]
        assert len(subagents) == 3 and all(h.ended["outcome"] == "finished" for h in subagents), n
        for h in subagents:   # it ran once, or the person said that it didn't happen
            log, a = work / f"log{h.started['task']}", h.actions["A2"]
            assert (log.read_text() if log.exists() else "") == {"done": f"{h.started['task']}\n", "not_done": ""}[a.effect], (n, h.run_id)
        own = sum(d.data["cost"] for d in main.decisions)
        assert main.spent == own + sum(h.spent for h in subagents) <= main.started["money"] and main.set_aside == 0
        return killed
    with ThreadPoolExecutor(8) as pool:
        killed = list(pool.map(one, range(1, 61, 2)))
    assert sum(killed) > 20


def test_on_the_page(page, tmp_path):
    file = tmp_path / "script.json"
    file.write_text(json.dumps({"": [[subagent("ONE", "writer"), subagent("TWO", "writer 2")], "Done."], "ONE": [WRITE("one"), "a"], "TWO": [WRITE("two"), "b"]}))
    main = page("start", {"task": "x", "model": f"script:{file}", "money": "1", "time": "10m", "folder": str(tmp_path)})[1]["run_id"]
    for _ in range(2):
        r = until(page, main, lambda r: r["wait"])
        w = r["wait"]
        assert w["run"].startswith(main + "-A") and w["question"].startswith("Subagent A") and w["kind"] == "approval"
        assert page("answer", {"run_id": main, "wait": w["ref"], "for": w["for"], "answer": "approved"})[0] == 400, "the answer must name the subagent"
        assert page("answer", {"run_id": w["run"], "wait": w["ref"], "for": w["for"], "answer": "approved"})[0] == 200
        until(page, main, lambda r: not r["wait"] or r["wait"]["run"] != w["run"])
    r = until(page, main, lambda r: r["wait"] and r["wait"]["kind"] == "reply")
    assert [h["outcome"] for h in r["subagents"]] == ["finished", "finished"] and (tmp_path / "one").exists() and (tmp_path / "two").exists()
    runs = page("poll")[1]["runs"]
    assert len(runs) == 3 and page(f"poll?run={r['subagents'][0]['run_id']}")[1]["run"]["subagent_of"]["run"] == main
    assert page("delete", {"run_id": r["subagents"][0]["run_id"]})[0] == 400
