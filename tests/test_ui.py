"""The debugging page's server: who may use it, and the whole path from a click to a refund."""
import http.client
import json
import threading
import time

import pytest

from tests.conftest import refunds
from vian import ui


@pytest.fixture
def page(tmp_path):
    (tmp_path / "logs").mkdir()
    web, address = ui.server(0, tmp_path / "logs")
    threading.Thread(target=web.serve_forever, daemon=True).start()

    def call(path, body=None, key=address.split("#")[1]):
        c = http.client.HTTPConnection("127.0.0.1", web.server_port, timeout=60)
        c.request("POST" if body is not None else "GET", "/api/" + path, json.dumps(body) if body is not None else None, {"X-Vian-Key": key})
        r = c.getresponse()
        return r.status, json.loads(r.read())
    yield call
    web.shutdown()
    web.server_close()


def begin(page, model, **more):
    code, got = page("start", {"task": "Refund order 52", "model": model, "money": "1", "time": "10m", **more})
    assert code == 200, got
    return got["run_id"]


def until(page, run_id, fits):
    for _ in range(200):
        r = page(f"poll?run={run_id}")[1]["run"]
        if fits(r):
            return r
        time.sleep(0.1)
    raise AssertionError(f"never got there: {r}")


def finish(page, run_id):
    """Reply once, then end the chat."""
    until(page, run_id, lambda r: r["wait"] and r["wait"]["kind"] == "reply")
    assert page("say", {"run_id": run_id, "text": "thanks"})[0] == 200
    w = until(page, run_id, lambda r: r["wait"] and any(e["type"] == "input.received" for e in r["entries"]))["wait"]
    assert page("answer", {"run_id": run_id, "wait": w["ref"], "for": None, "answer": "closed"})[0] == 200
    return until(page, run_id, lambda r: r["ended"])


def test_only_the_printed_address_works(page):
    assert page("poll", key="guess")[0] == 403
    assert page("start", {"task": "x", "model": "pretend:refund"}, key="")[0] == 403
    assert page("poll") == (200, {"runs": [], "run": None})


def test_approve_from_the_page(page):
    run_id = begin(page, "pretend:refund")
    w = until(page, run_id, lambda r: r["wait"])["wait"]
    assert '"amount": 20' in w["question"] and not refunds()
    ok = {"run_id": run_id, "wait": w["ref"], "for": w["for"], "answer": "approved"}
    assert page("answer", {**ok, "wait": "W9"})[0] == 400       # not the question that is open
    assert page("answer", {**ok, "for": "other"})[0] == 400     # not the action that was shown
    assert page("answer", ok)[0] == 200                         # sent at once, while the old process may still be leaving
    r = finish(page, run_id)
    assert r["ended"]["outcome"] == "finished" and r["refunds"] == len(refunds()) == 1
    assert page("answer", ok)[0] == 400
    assert page("delete", {"run_id": run_id})[0] == 200 and page("poll")[1]["runs"] == []


def test_kill_then_resume_pays_once(page):
    run_id = begin(page, "pretend:allowed", kill="after_act")
    r = until(page, run_id, lambda r: not r["mine"])
    assert r["status"] == "running" and r["pid"] is None and r["refunds"] == 1
    assert page("kill", {"run_id": run_id})[0] == 400
    assert page("resume", {"run_id": run_id})[0] == 200
    r = finish(page, run_id)
    assert r["ended"]["outcome"] == "finished" and r["refunds"] == 1
    assert len({e["worker"] for e in r["entries"]}) == 4   # started, resumed, replied, closed


def test_kill_button_and_cancel(page):
    run_id = begin(page, "pretend:slow")
    until(page, run_id, lambda r: any(e["type"] == "action.started" and e["ref"] == "A2" for e in r["entries"]))
    assert page("kill", {"run_id": run_id})[0] == 200
    until(page, run_id, lambda r: r["pid"] is None and not r["mine"])
    assert page("cancel", {"run_id": run_id})[0] == 200
    assert until(page, run_id, lambda r: r["ended"])["ended"]["outcome"] == "cancelled"
    assert len(refunds()) == 1


def test_mistakes_are_explained(page):
    ok = {"task": "x", "model": "pretend:refund", "money": "1", "time": "10m"}
    for change, words in (({"money": ""}, "limits.money_usd"), ({"model": ""}, "model"), ({"folder": "/nowhere"}, "folder"),
                          ({"task": " "}, "task"), ({"kill": "later"}, "kill")):
        code, got = page("start", {**ok, **change})
        assert code == 400 and words in got["error"]
    assert page("resume", {"run_id": "run_none"})[0] == 400
    assert begin(page, "pretend:refund", task="--help")          # a task can't turn into an option


def test_entries_say_which_turn_they_belong_to(page):
    run_id = begin(page, "pretend:allowed")
    r = finish(page, run_id)
    turns = {e["turn"] for e in r["entries"] if e["type"] != "input.received"}
    said = next(e for e in r["entries"] if e["type"] == "input.received")
    assert turns == {1, 2} and said["turn"] == 2 and r["entries"][0]["turn"] == 1


def test_the_page_starts_on_a_model_with_a_key(page, monkeypatch):
    monkeypatch.setattr(ui.deciders, "ollama_models", lambda: ["ollama:x"])
    assert page("about")[1]["first"] == "ollama:x"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-key")
    assert page("about")[1]["first"] == "claude-haiku-5-5"
    monkeypatch.setenv("OPENAI_API_KEY", "a-key")
    assert page("about")[1]["first"] == "gpt-6-luna"
