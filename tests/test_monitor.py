"""The monitor: one turn rebuilt from the journal."""
import json

import pytest

from tests.conftest import refunds, reply, start
from tests.test_chat import say
from tests.test_providers import CALL, THINK, claude, fake, go, gpt, message  # noqa: F401  (fake is a fixture)
from tests.test_ui import begin, page, until  # noqa: F401
from vian import crash, monitor


def look(rt, run_id, number=None, alive=False, now=None):
    entries = rt.store.entries(run_id)
    t = monitor.turn(entries, number, now or entries[-1]["time"], alive)
    assert sum(t["totals"].values()) == t["end"] - t["start"], "every moment is counted once"
    for a, b in zip(t["parts"], t["parts"][1:]):
        assert a["end"] == b["start"]
    return t, {s["ref"]: s for s in t["steps"]}


def names(parts):
    return {p["name"]: p["text"] for p in parts}


def test_turns_and_who_was_busy():
    rt, w = start("refund", chat=True)
    s = w.work()
    t, steps = look(rt, w.run_id, now=s.last_time + 5000)
    assert t["who"] == "you" and t["totals"]["you"] == 5000 and not t["over"]
    assert steps["W1"]["name"] == "approve refund?" and steps["A2"]["state"] == "queued" and steps["A2"]["start"] is None
    reply(rt, s, "approved")
    s = w.work()
    t, steps = look(rt, w.run_id, now=s.last_time + 10**9)
    assert t["over"] and t["who"] is None and "refunded" in t["answer"] and t["calls"] == 3 and t["cost"] == 3000
    assert all(x["state"] == "ok" for x in steps.values()) and steps["A2"]["got"]
    began = [x["start"] for x in t["steps"]]
    assert began == sorted(began) and list(steps).index("W1") < list(steps).index("A2"), "you approved it before it ran"
    say(rt, s, "thanks")
    s = w.work()
    reply(rt, s, "closed")
    w.work()
    t, _ = look(rt, w.run_id)
    assert (t["n"], t["of"], t["said"]) == (2, 2, "thanks") and t["over"]
    assert look(rt, w.run_id, 1)[0]["said"] == "Refund order 52"


@pytest.mark.parametrize("script", ["circles", "failing", "nonsense", "unsure", "no_key", "greedy", "bad_inputs", "empty", "mixed", "unknown_tool", "busy"])
def test_every_way_a_turn_can_go(script):
    rt, w = start(script, chat=True, limits__steps=8)
    w.work()
    entries = rt.store.entries(w.run_id)
    for n in range(1, len(entries) + 1):   # also as it looked at every moment on the way
        t = monitor.turn(entries[:n], None, entries[n - 1]["time"] + 7, True)
        assert sum(t["totals"].values()) == t["end"] - t["start"]
        for s in t["steps"]:
            assert monitor.behind(entries[:n], s["ref"], w.run_id)
    assert t["over"] and not [s for s in t["steps"] if s["state"] in ("open", "queued")]
    assert bool(t["why"]) == (script in ("circles", "failing", "nonsense", "unsure", "no_key", "busy"))


def test_a_crash_shows_as_time_with_no_process(monkeypatch):
    rt, w = start("allowed", chat=True)

    class Killed(BaseException):
        pass

    def point(name):
        if name == "after_act":
            raise Killed
    monkeypatch.setattr(crash, "point", point)
    with pytest.raises(Killed):
        w.work()
    t, steps = look(rt, w.run_id, now=w.s.last_time + 3000)
    assert t["who"] == "stopped" and t["totals"]["stopped"] >= 3000 and steps["A2"]["state"] == "open"
    assert look(rt, w.run_id, now=w.s.last_time + 3000, alive=True)[0]["who"] == "tool"
    monkeypatch.setattr(crash, "point", lambda _: None)
    rt.store.worker += ":2"   # a new process
    w.work()
    t, steps = look(rt, w.run_id)
    assert "stopped" in t["totals"] and steps["A2"]["state"] == "ok" and len(refunds()) == 1


def test_shows_exactly_what_the_ai_was_sent(fake, tmp_path, monkeypatch):  # noqa: F811
    (tmp_path / "hello.txt").write_text("hi")
    s = go(fake, ["claude-opus-5-5"], [claude([THINK, {"type": "text", "text": "Looking."}, CALL], "tool_use", cache_creation_input_tokens=2000),
                                       claude([{"type": "text", "text": "One file."}], cache_read_input_tokens=3000)], chat=True)
    from vian.runtime import Runtime
    entries = Runtime().store.entries(s.run_id)
    t = monitor.turn(entries, None, s.last_time, False)
    assert t["tokens"] == {"in": 7000, "cached": 3000, "out": 200}
    for ref, sent in zip(("D1", "D2"), fake.seen):
        parts = names(monitor.behind(entries, ref, s.run_id))
        assert json.loads(parts["Whole request, raw"]) == sent and "It matches" in str(parts)
    assert "It got back: hello.txt" in parts["Conversation it was sent"] and parts["System prompt"] == sent["system"]
    from vian import view
    monkeypatch.setattr(view, "RULES", "new rules")
    assert "Not certain" in names(monitor.behind(entries, "D1", s.run_id))


def test_openai_tokens(fake):  # noqa: F811
    s = go(fake, ["gpt-6.3-astra"], [gpt([message("Hi.")])], chat=True)
    from vian.runtime import Runtime
    entries = Runtime().store.entries(s.run_id)
    used = fake and monitor.turn(entries, None, s.last_time, False)["tokens"]
    assert used == {"in": 1000, "cached": 400, "out": 100}
    assert "It matches" in str(monitor.behind(entries, "D1", s.run_id))


def test_from_the_page(page):  # noqa: F811
    run_id = begin(page, "pretend:refund")
    r = until(page, run_id, lambda r: r["wait"])
    assert r["turn"]["who"] == "you" and [s["ref"] for s in r["turn"]["steps"]][-2:] == ["W1", "A2"]
    code, got = page(f"behind?run={run_id}&ref=A2")
    assert code == 200 and '"amount": 20' in names(got["parts"])["Inputs"]
    assert page("behind?run=run_none&ref=A2")[0] == 400 and page(f"behind?run={run_id}&ref=A99") == (200, {"parts": []})
    assert page(f"behind?run={run_id}&ref=A2", key="x")[0] == 403
