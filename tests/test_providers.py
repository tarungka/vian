"""The real Anthropic, OpenAI and MCP libraries, talking to fakes on this computer. Nothing is billed."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from tests.conftest import start
from vian.runtime import Runtime


@pytest.fixture
def fake(monkeypatch):
    """A server that plays back `replies` and remembers what it was sent."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            counting = self.path.endswith(("count_tokens", "input_tokens"))
            if counting:
                status, reply = 200, {"input_tokens": 1000, "object": "response.input_tokens"}
            else:
                server.seen.append(body)
                status, reply = server.replies.pop(0)
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.seen, server.replies = [], []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setenv("ANTHROPIC_BASE_URL", url), monkeypatch.setenv("OPENAI_BASE_URL", url + "/v1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-anthropic"), monkeypatch.setenv("OPENAI_API_KEY", "test-key-openai")
    from vian import worker
    monkeypatch.setattr(worker.time, "sleep", lambda _: None)
    yield server
    server.shutdown()


def claude(content, stop="end_turn", **usage):
    return 200, {"id": "m", "type": "message", "role": "assistant", "model": "claude-opus-5-5", "content": content, "stop_reason": stop,
                 "stop_sequence": None, "usage": {"input_tokens": 1000, "output_tokens": 100, **usage}}


def gpt(output, status="completed"):
    return 200, {"id": "r", "object": "response", "created_at": 1, "model": "gpt-6.3-astra", "status": status, "output": output, "error": None,
                 "incomplete_details": None, "instructions": None, "metadata": {}, "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
                 "temperature": 1, "top_p": 1, "usage": {"input_tokens": 1000, "input_tokens_details": {"cached_tokens": 400, "cache_write_tokens": 100},
                                                         "output_tokens": 100, "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 1100}}


THINK = {"type": "thinking", "thinking": "", "signature": "keep-me-exactly"}
CALL = {"type": "tool_use", "id": "toolu_1", "name": "list_files", "input": {}}
REASON = {"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "keep-me-exactly"}
FCALL = {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "list_files", "arguments": "{}", "status": "completed"}


def message(text):
    return {"type": "message", "id": "msg_1", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": text, "annotations": []}]}


def go(fake, models, replies, **opts):
    fake.replies = replies
    rt, w = start(models, **opts)
    return w.work()


def test_claude(fake, tmp_path):
    (tmp_path / "hello.txt").write_text("hi")
    s = go(fake, ["claude-opus-5-5"], [claude([THINK, {"type": "text", "text": "Looking."}, CALL], "tool_use", cache_creation_input_tokens=2000),
                                       claude([{"type": "text", "text": "There is one file."}], cache_read_input_tokens=3000)])
    assert s.ended["result"] == "There is one file."
    one, two = fake.seen
    assert one["max_tokens"] == 16000 and [t["name"] for t in one["tools"]] == ["list_files", "read_file", "write_file", "run_command", "open_result"]
    assert two["messages"][1]["content"][0] == THINK   # saved reasoning goes back unchanged
    assert two["messages"][2]["content"][0] == {"type": "tool_result", "tool_use_id": "toolu_1", "content": "hello.txt\nhome/", "is_error": False}
    assert two["messages"][:1] == one["messages"] and two["tools"] == one["tools"] and two["system"] == one["system"]
    # input 1000x$4 + write 2000x$5 + output 100x$20, then input 1000x$4 + read 3000x$0.20 + output 100x$20, in millionths
    assert s.spent == (4000 + 10000 + 2000) + (4000 + 600 + 2000)


def test_openai(fake, tmp_path):
    (tmp_path / "hello.txt").write_text("hi")
    s = go(fake, ["gpt-6.3-astra"], [gpt([REASON, FCALL]), gpt([message("There is one file.")])])
    assert s.ended["result"] == "There is one file."
    one, two = fake.seen
    assert one["store"] is False and one["include"] == ["reasoning.encrypted_content"]
    assert [i.get("encrypted_content") for i in two["input"][1:2]] == ["keep-me-exactly"]
    assert two["input"][-1] == {"type": "function_call_output", "call_id": "call_1", "output": "hello.txt\nhome/"}
    assert s.spent == 2 * (500 * 8 + 400 * 0.4 + 100 * 10 + 100 * 40)


def test_claude_is_down_so_openai_takes_over(fake, tmp_path):
    down = (529, {"type": "error", "error": {"type": "overloaded_error", "message": "busy"}})
    s = go(fake, ["claude-opus-5-5", "gpt-6.3-astra"],
           [claude([THINK, CALL], "tool_use"), down, down, down, gpt([message("Done by the other one.")])])
    assert s.ended["result"] == "Done by the other one."
    calls = [i for i in fake.seen[-1]["input"] if i.get("type", "").startswith("function_call")]
    assert calls[0]["call_id"] == calls[1]["call_id"] and "keep-me" not in json.dumps(fake.seen[-1])


@pytest.mark.parametrize("models,reply,reason", [
    (["claude-opus-5-5"], (401, {"type": "error", "error": {"type": "authentication_error", "message": "bad key"}}), "model provider down"),
    (["gpt-6.3-astra"], (401, {"error": {"message": "bad key", "type": "invalid_request_error", "code": "invalid_api_key"}}), "model provider down"),
    (["claude-opus-5-5"], claude([], "refusal"), "nobody could decide"),
    (["claude-opus-5-5"], claude([{"type": "text", "text": "half a sen"}], "max_tokens"), "bad output"),
    (["gpt-6.3-astra"], gpt([message("half")], "incomplete"), "bad output"),
    (["gpt-6.3-astra"], gpt([{**FCALL, "arguments": "{oops"}]), "bad output")])
def test_bad_replies_end_with_the_right_reason(fake, models, reply, reason):
    assert go(fake, models, [reply] * 3).ended["reason"] == reason


def test_the_answer_length_shrinks_to_fit_the_money(fake):
    s = go(fake, ["claude-opus-5-5"], [claude([{"type": "text", "text": "ok"}])], limits__money_usd=0.10)
    assert fake.seen[0]["max_tokens"] < 5000 and s.ended["outcome"] == "finished"
    assert go(fake, ["claude-opus-5-5"], [], limits__money_usd=0.02).ended["reason"] == "money"


def test_no_sign_in_is_a_clear_failure(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    rt, w = start(["gpt-6.3-astra"])
    s = w.work()
    assert s.ended["reason"] == "model provider down" and "OPENAI_API_KEY" in s.ended["detail"] and s.spent == 0


def test_a_real_mcp_server(home, tmp_path, monkeypatch):
    ledger = tmp_path / "ledger.jsonl"
    home.mkdir()
    (home / "config.toml").write_text(f"""
[tools.payments]
command = [{json.dumps(sys.executable)}, "-m", "vian.pretend", {json.dumps(str(ledger))}]
[tools.payments.get_order]
only_reads = true
[tools.payments.find_refund]
only_reads = true
[tools.payments.refund]
approval = "allow"
lookup = "complete"
lookup_with = "find_refund"
id_input = "request_id"
time_limit = "20s"
""")
    from vian import deciders, pretend
    monkeypatch.setitem(pretend.SCRIPTS, "mcp", [])
    rt = Runtime(options={"limits.money_usd": 1, "limits.time": "1h"})
    monkeypatch.setattr(rt, "_deciders", lambda names: [deciders.Pretend("mcp", [
        [["payments__get_order", {"order": "52"}]], [["payments__refund", {"order": "52", "amount": 20}]], "Refunded."])])
    w = rt.start("Refund order 52", ["any"], person=False)
    s = w.work()
    assert s.ended["result"] == "Refunded.", s.ended
    sent = pretend.Payments(ledger).sent()
    assert len(sent) == 1 and sent[0]["id"] == s.actions["A2"].id
    assert "request_id" not in s.started["tools"]["payments__refund"]["schema"]["properties"]
    from vian.tools import look_up
    assert look_up(w.tools["payments__refund"], w.tools, sent[0]["id"]) is True
    assert look_up(w.tools["payments__refund"], w.tools, "nope") is False
    rt.close()
