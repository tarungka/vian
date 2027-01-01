"""Chats: the run stays open for replies. And the command tool."""
import os
import time

import pytest

from tests.conftest import refunds, reply, start
from vian import loop, view, worker
from vian.tools import run_command


def say(rt, s, text="go on"):
    rt.store.send(s.run_id, "message", "tester", {"text": text})


def test_a_reply_continues_with_the_whole_history():
    rt, w = start("allowed", chat=True)
    s = w.work()
    assert s.wait["kind"] == "reply" and "refunded" in s.wait["result"] and not s.ended
    say(rt, s, "and order 53?")
    s = w.work()
    turns = view.build(s)
    assert turns[-2] == {"from": "person", "text": "and order 53?"} and turns[-3]["from"] == "decider" and turns[0]["text"] == "Refund order 52"
    reply(rt, s, "closed")
    s = w.work()
    assert (s.ended["outcome"], s.ended["reason"]) == ("finished", "completed") and s.ended["result"] and len(refunds()) == 1


@pytest.mark.parametrize("script,reason", [("circles", "stuck"), ("busy", "steps"), ("nonsense", "bad output"), ("no_key", "model provider down"), ("unsure", "nobody could decide")])
def test_a_turn_that_goes_wrong_does_not_end_the_chat(script, reason):
    rt, w = start(script, chat=True, limits__steps=8)
    for turn in (1, 2):
        s = w.work()
        assert s.wait["kind"] == "reply" and s.wait["ended"] == reason and s.waits == turn, "each reply gets a fresh start"
        assert all(a.status == "finished" for a in s.actions.values())
        say(rt, s)
    s = w.work()
    reply(rt, s, "closed")
    assert w.work().ended["reason"] == reason


def test_money_covers_the_whole_chat():
    rt, w = start("busy", chat=True, limits__steps=4, limits__money_usd=0.01)
    for _ in range(5):
        s = w.work()
        if s.ended:
            break
        say(rt, s)
    assert s.ended["reason"] == "money" and s.spent <= 10_000


def test_a_chat_waits_as_long_as_it_takes(monkeypatch):
    rt, w = start("allowed", chat=True)
    w.work()
    assert loop.next_step(w.s, w.s.last_time + 10**12)["do"] == "wait"
    assert next(r for r in rt.store.runs())["status"] == "paused"


def test_commands(tmp_path, monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "very-secret")
    tool = run_command(tmp_path)
    run = lambda c, limit=20: tool.call({"command": c}, limit)
    assert tool.needs_approval() and not tool.only_reads
    assert run("echo hi; pwd") == (True, f"hi\n{tmp_path}\n")
    assert run("exit 3") == (True, "Exit code 3\n")
    assert "very-secret" not in run("env")[1]
    assert "the middle was left out" in run("seq 100000")[1] and run("seq 100000")[1].endswith("100000\n")
    began = time.time()
    assert run("sleep 30 & echo $!; sleep 30", 1)[1].startswith("Killed after 1 seconds")
    assert time.time() - began < 5


def test_a_command_needs_approval_and_is_never_repeated_after_a_crash(tmp_path, monkeypatch):
    from vian import crash, deciders, pretend
    monkeypatch.setitem(pretend.SCRIPTS, "cmd", [])
    rt, w = start("allowed")
    tool = run_command(tmp_path)
    tool.time_limit = "1s"
    # A run whose decider asks for a command, on the real tools.
    first = {**w.store.entries(w.run_id)[0]["data"], "pretend": False}
    first["tools"]["run_command"] = tool.describe()
    run_id = rt.store.create_run("x", first)
    ask = deciders.Pretend("pretend:cmd", [[["run_command", {"command": "echo x >> count"}]], "Done."])
    w = worker.Worker(rt.store, rt.receipts, run_id, {"run_command": tool}, [ask])
    s = w.work()
    assert s.wait["kind"] == "approval" and not (tmp_path / "count").exists()
    reply(rt, s, "approved")

    class Killed(BaseException):
        pass

    def point(name):
        if name == "after_act":
            raise Killed
    monkeypatch.setattr(crash, "point", point)
    with pytest.raises(Killed):
        w.work()
    monkeypatch.setattr(crash, "point", lambda _: None)
    s = w.work()
    assert s.wait["kind"] == "unknown_result" and (tmp_path / "count").read_text() == "x\n"


def test_another_address_never_gets_the_openai_key(monkeypatch):
    from vian import deciders
    monkeypatch.setenv("OPENAI_API_KEY", "the-real-key"), monkeypatch.setenv("OTHER_KEY", "the-other-key")
    price = {"input": 0, "output": 0, "base_url": "http://127.0.0.1:1/v1"}
    assert deciders.make("ollama:x", {}).client.api_key == "none"
    assert deciders.OpenAI("x", price).client.api_key == "none"
    assert deciders.OpenAI("x", {**price, "key": "OTHER_KEY"}).client.api_key == "the-other-key"
    assert os.environ["OPENAI_API_KEY"] == deciders.OpenAI("x", {"input": 1, "output": 1}).client.api_key


def test_a_resumed_run_keeps_its_time_limit(tmp_path):
    from tests.conftest import real
    rt, w = real(["hi"], tmp_path / "work", actions__time_limit="7s")
    rt.settings.values["actions.time_limit"] = "5m"   # what another vian process would start with
    assert rt.resume(w.run_id).tools["run_command"].time_limit == "7s"
