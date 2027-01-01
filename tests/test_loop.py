"""How runs end, and who is allowed to do what."""
import json

import pytest
from hypothesis import HealthCheck, given
from hypothesis import settings as hyp
from hypothesis import strategies as st

from tests.conftest import refunds, reply, start
from vian import crash, deciders, loop, paths, pretend, worker
from vian import store as store_module
from vian.runtime import Runtime
from vian.settings import SettingsError


def ended(script, ask=None, **opts):
    rt, w = start(script, **opts)
    s = w.work(ask and (lambda s: ask(rt, s)))
    return s


@pytest.mark.parametrize("script,outcome,reason", [
    ("allowed", "finished", "completed"), ("circles", "cut_short", "stuck"), ("failing", "cut_short", "stuck"),
    ("busy", "cut_short", "steps"), ("nonsense", "cut_short", "bad output"), ("unsure", "cut_short", "nobody could decide"),
    ("no_key", "failed", "model provider down"), ("greedy", "finished", "completed"),
    ("unknown_tool", "finished", "completed"), ("bad_inputs", "finished", "completed"), ("empty", "finished", "completed")])
def test_every_run_ends_with_the_right_reason(script, outcome, reason):
    s = ended(script)
    assert (s.ended["outcome"], s.ended["reason"]) == (outcome, reason)


def test_passing_problem_is_retried_then_fails(monkeypatch):
    monkeypatch.setattr(worker.time, "sleep", lambda _: None)
    s = ended("down")
    assert s.ended["reason"] == "model provider down" and len(s.decisions) == loop.TEMPORARY_TRIES


def test_circles_note_block_stop():
    s = ended("circles")
    a = list(s.actions.values())
    assert [x.effect for x in a] == ["done", "done"] + ["not_done"] * 4
    from vian.view import result_text
    assert "asked for exactly this before" not in result_text(s, a[0]) and "asked for exactly this before" in result_text(s, a[1])


def test_the_step_limit_is_a_setting():
    assert ended("busy", limits__steps=7).step == 7


def test_step_limit_pauses_for_a_person_who_can_add_steps():
    asked = []

    def ask(rt, s):
        asked.append(s.step)
        reply(rt, s, "approved" if len(asked) == 1 else "rejected")
    s = ended("busy", ask, person=True, limits__steps=5, step_limit__continue_adds=3)
    assert asked == [5, 8] and s.ended["reason"] == "steps"


def test_wrap_up_answer_is_the_last_word():
    s = ended("busy", limits__steps=3, step_limit__wrap_up_call=True)
    assert s.ended["outcome"] == "cut_short" and s.ended["result"].startswith("I ran out")


def test_money_never_goes_past_the_limit():
    s = ended("busy", limits__money_usd=0.01)
    assert s.ended["reason"] == "money" and s.spent <= 10_000


def test_wrap_up_money_is_kept_back():
    s = ended("busy", limits__money_usd=0.02, step_limit__wrap_up_call=True, step_limit__wrap_up_usd=0.01)
    assert s.ended["reason"] == "money" and s.spent <= 10_000


def test_time_limit_ignores_waiting_for_a_person():
    e = lambda seq, t, kind, data, ref=None, w="w1": {"seq": seq, "step": 0, "type": kind, "version": 1, "ref": ref, "time": t, "worker": w, "data": data}
    s = loop.fold([e(1, 1000, "run.started", {"ask_after_idle_ms": 10**9}), e(2, 3000, "x", {}),
                   e(3, 3000, "wait.opened", {"kind": "step_limit", "expires_at": 10**9}, "W1"),
                   e(4, 900_000, "wait.closed", {"answer": "rejected"}, "W1"), e(5, 901_000, "x", {}),
                   e(6, 990_000, "x", {}, w="w2")])   # w2 started after a crash
    assert s.worked_ms == 3000


def test_rejected_refund_is_not_sent_and_the_ai_is_told():
    s = ended("refund", lambda rt, s: reply(rt, s, "rejected", note="wrong order"))
    assert not refunds() and "wrong order" in s.actions["A2"].result


@pytest.mark.parametrize("change", [{"wait": "W9"}, {"for": "another action"}, {"answer": "done"}])
def test_an_answer_that_does_not_fit_does_nothing(change):
    tries = []

    def ask(rt, s):
        tries.append(1)
        if len(tries) == 1:
            reply(rt, s, "approved", **change)
        else:
            assert s.wait["ref"] == "W1" and not refunds()
            reply(rt, s, "rejected")
    ended("refund", ask)
    assert len(tries) == 2 and not refunds()


def test_double_approval_sends_one_refund():
    s = ended("refund", lambda rt, s: (reply(rt, s, "approved"), reply(rt, s, "approved")))
    assert len(refunds()) == 1 and s.ended["outcome"] == "finished"


def test_expired_approval_ends_the_run(monkeypatch):
    rt, w = start("refund")
    s = w.work()
    later = s.wait["expires_at"] + 1
    monkeypatch.setattr(worker, "now_ms", lambda: later)
    monkeypatch.setattr(store_module, "now_ms", lambda: later)
    reply(rt, s, "approved")
    s = w.work()
    assert s.ended["reason"] == "approval expired" and not refunds()


def test_approval_does_not_cover_a_changed_tool():
    rt, w = start("refund")
    s = w.work()
    reply(rt, s, "approved")
    w.tools["refund"].description = "Send money somewhere else."
    s = w.work()
    assert s.wait["ref"] == "W2" and "changed" in s.wait["reason"] and not refunds()


def test_cancel_while_waiting():
    rt, w = start("refund")
    w.work()
    rt.store.send(w.run_id, "cancel", "tester", {})
    s = w.work()
    assert s.ended["outcome"] == "cancelled" and not refunds() and all(a.status == "finished" for a in s.actions.values())


def test_a_message_reopens_a_finished_answer():
    rt, w = start("allowed")
    real = w._save

    def save(*rows, messages=(), **more):
        real(*rows, messages=messages, **more)
        if w.s.decisions and w.s.decisions[-1].kind == "finish" and not w.s.messages:
            rt.store.send(w.run_id, "message", "tester", {"text": "one more thing"})
    w._save = save
    s = w.work()
    assert s.messages[0][1] == "one more thing" and len([d for d in s.decisions if d.kind == "finish"]) == 2


def test_after_a_failed_change_the_rest_is_skipped(monkeypatch):
    monkeypatch.setitem(pretend.SCRIPTS, "t", [[["refund_broken", pretend.BACK], ["refund_allowed", pretend.BACK]], "Stopped."])
    s = ended("t")
    assert s.actions["A2"].skipped and not refunds()


def test_reads_really_run_side_by_side(monkeypatch):
    import threading
    both = threading.Barrier(2, timeout=5)
    monkeypatch.setattr(pretend.Payments, "get_order", lambda self, order: both.wait() and "" or "ok")
    monkeypatch.setitem(pretend.SCRIPTS, "t", [[["get_order", {"order": "1"}], ["get_order", {"order": "2"}]], "Done."])
    assert [a.effect for a in ended("t").actions.values()] == ["done", "done"]


def test_no_answer_in_time_is_checked_not_repeated():
    s = ended("slow")
    assert len(refunds()) == 1 and s.actions["A2"].effect == "done"


def test_big_result_is_previewed_and_can_be_opened(monkeypatch):
    monkeypatch.setattr(pretend.Payments, "get_order", lambda self, order: "x" * 9000 + "THE END")
    monkeypatch.setitem(pretend.SCRIPTS, "t", [[["get_order", {"order": "1"}]], [["open_result", {"action": "A1", "start": 7800}]], "Done."])
    s = ended("t")
    from vian.view import build
    shown = build(s)
    assert len(shown[1]["calls"][0]["text"]) < 700 and "THE END" in shown[2]["calls"][0]["text"]


def test_rules_decide_first_and_an_ai_is_the_fallback(tmp_path):
    rules = tmp_path / "r.toml"
    rules.write_text('[[rule]]\ntask="order (?P<o>\\\\d+)"\nafter="^$"\ntool="get_order"\ninputs={order="{o}"}\n')
    rt, w = start([f"rules:{rules}", "pretend:empty"])
    w.deciders[1].script = ["All good."]
    s = w.work()
    assert s.actions["A1"].inputs == {"order": "52"} and [d.kind for d in s.decisions] == ["act", "unsure", "finish"]
    assert s.ended["result"] == "All good." and s.decisions[2].step == s.decisions[1].step


def test_limits_must_be_set():
    with pytest.raises(SettingsError, match="limits.money_usd"):
        Runtime().start("x", ["pretend:refund"])


def test_an_unpriced_model_can_not_start():
    with pytest.raises(SettingsError, match="no price"):
        start(["mystery-model"])


def test_shared_cases():
    """spec/loop holds the answers any other implementation must also give."""
    files = sorted((paths.SPEC / "loop").glob("*.json"))
    assert len(files) >= 10
    for f in files:
        case = json.loads(f.read_text())
        for n, want in enumerate(case["next"], 1):
            entries = case["entries"][:n]
            got = loop.next_step(loop.fold(entries, "run_1"), entries[-1]["time"] + 1)
            assert got == want, f"{f.name} after row {n}"


class Killed(BaseException):
    pass


ACTIONS = st.sampled_from([["get_order", {"order": "52"}], ["refund_allowed", {"order": "52", "amount": 5}], ["refund_once", {"order": "7", "amount": 1}],
                           ["refund_broken", {"order": "1", "amount": 1}], ["nothing_like_this", {}], ["refund_allowed", {"order": 1}]])
STEPS = st.one_of(st.lists(ACTIONS, min_size=1, max_size=4), st.just("Done."), st.just(""), st.just({"unsure": "?"}),
                  st.just({"unreadable": "?"}), st.just({"error": "x", "temporary": True, "billed": True}))


@hyp(max_examples=300, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(script=st.lists(STEPS, min_size=1, max_size=6), kills=st.lists(st.integers(1, 25), max_size=5), money=st.sampled_from([0.01, 1]), replies=st.none() | st.integers(0, 2))
def test_any_script_with_any_crashes_ends_cleanly(script, kills, money, replies, tmp_path_factory):
    with pytest.MonkeyPatch.context() as m:
        m.setenv("VIAN_HOME", str(tmp_path_factory.mktemp("h")))
        m.setitem(pretend.SCRIPTS, "any", script)
        clock = {"skip": 0, "left": 0}
        real = store_module.time.time_ns
        now = lambda: real() // 1_000_000 + clock["skip"]
        m.setattr(worker, "now_ms", now), m.setattr(store_module, "now_ms", now)
        m.setattr(worker.time, "sleep", lambda _: None)

        def point(_):
            clock["left"] -= 1
            if clock["left"] == 0:
                raise Killed
        m.setattr(crash, "point", point)
        rt, w = start("any", limits__money_usd=money, chat=replies is not None)

        def person(s):
            if s.wait["kind"] == "reply":
                if len(s.messages) < replies:
                    return rt.store.send(s.run_id, "message", "tester", {"text": "go on"}, f"m{len(s.messages)}")
                return reply(rt, s, "closed")
            reply(rt, s, "done" if any(r["id"] == s.wait["action_id"] for r in refunds()) else "not_done")
        for n in [*kills, 0]:
            clock["left"] = n
            clock["skip"] += 60_000   # time passes, so nothing has to be waited out for real
            try:
                s = w.work(person)
                break
            except Killed:
                w = Runtime().resume(w.run_id)
        assert s.ended and s.spent <= money * 1e6 and s.set_aside == 0
        assert all(a.status == "finished" for a in s.actions.values())
        ids = [r["id"] for r in refunds()]
        assert len(ids) == len(set(ids)), "one action was sent twice"
        assert set(ids) == {a.id for a in s.actions.values() if a.effect == "done" and not a.reads}
        line = next(r for r in rt.store.runs() if r["run_id"] == w.run_id)
        assert {k: line[k] for k in ("status", "outcome", "reason", "spent", "set_aside", "wake_at")} == loop.summary(rt.store.entries(w.run_id))


def test_an_answer_lost_in_a_crash_still_counts_as_paid(monkeypatch):
    rt, w = start("allowed")

    def point(name):
        if name == "after_ask":
            raise Killed
    monkeypatch.setattr(crash, "point", point)
    with pytest.raises(Killed):
        w.work()
    monkeypatch.setattr(crash, "point", lambda _: None)
    s = w.work()
    assert [d.kind for d in s.decisions] == ["lost", "act", "act", "finish"]
    assert s.spent == 2 * deciders.Pretend.COST + 3 * deciders.Pretend.COST
