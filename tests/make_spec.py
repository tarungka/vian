"""Rewrites spec/loop and spec/entries from scripted runs. Read the difference before you keep it.

    uv run python -m tests.make_spec
"""
import json
import os
import tempfile
from pathlib import Path

from vian import loop, paths

SCRIPTS = ["allowed", "refund", "blind", "mixed", "circles", "failing", "nonsense", "unsure", "down", "no_key", "greedy", "bad_inputs", "empty", "steps", "wrap_up", "chat", "subagents"]
SUBAGENTS = {"": [[["start_subagent", {"name": "look", "task": "ONE"}], ["start_subagent", {"name": "write", "task": "TWO"}]], "Done."], "ONE": ["one"], "TWO": ["two"]}


def main():
    os.environ["VIAN_PRETEND_LIMIT"] = "1s"
    seen = {}
    for name in SCRIPTS:
        with tempfile.TemporaryDirectory() as home:
            os.environ["VIAN_HOME"] = home
            from tests.conftest import real, reply, start
            opts = {"steps": {"limits__steps": 3, "person": True, "step_limit__continue_adds": 2}, "chat": {"chat": True}, "wrap_up": {"limits__steps": 3, "step_limit__wrap_up_call": True}}.get(name, {})
            rt, w = real(SUBAGENTS, Path(home) / "work", subagents__at_once=1) if name == "subagents" else start({"steps": "busy", "wrap_up": "busy", "chat": "allowed"}.get(name, name), **opts)

            def person(s):
                if s.wait["kind"] != "reply":
                    reply(rt, s, "approved" if s.step < 4 else "rejected")
                elif s.messages:
                    reply(rt, s, "closed")
                else:
                    rt.store.send(s.run_id, "message", "tester", {"text": "Thanks. Anything else?"}, "m1")
            w.work(person)
            entries = rt.store.entries(w.run_id)
        for e in entries:
            e["time"] = 1_000_000 + 100 * e["seq"]
            e["worker"] = "worker_1"
        text = json.dumps(entries).replace(w.run_id, "run_1").replace(f"script:{home}/work-script.json", "script:script.json")
        entries = json.loads(text)
        first = entries[0]["data"]
        first["asked_by"], first["folder"] = "someone", "/work"
        for e in entries:
            if e["type"] == "wait.opened":
                e["data"]["expires_at"] = e["data"]["expires_at"] and e["time"] + 86_400_000
            seen.setdefault(e["type"], e)
        steps = [loop.next_step(loop.fold(entries[:n], "run_1"), entries[n - 1]["time"] + 1) for n in range(1, len(entries) + 1)]
        (paths.SPEC / "loop" / f"{name}.json").write_text(json.dumps({"entries": entries, "next": steps}, indent=1) + "\n")
    for kind, e in seen.items():
        (paths.SPEC / "entries" / f"{kind}.json").write_text(json.dumps(e, indent=1) + "\n")


if __name__ == "__main__":
    main()
