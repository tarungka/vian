"""Carries out what the loop says. Saves before anything leaves, and after anything comes back."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import apsw

from . import commands, crash, guards, loop
from .deciders import NoMoney, ProviderError, TooLong, Unreadable
from .settings import micros, seconds
from .store import BUSY_MS, CLAIM_SECONDS, RENEW_SECONDS, LostClaim, digest, now_ms
from .tools import NoAnswer, NotSent, Tool, look_up, timed


def open_result_tool(state) -> Tool:
    """Lets a decider read the rest of a result that was too long to show. `state` returns the current State."""
    def call(inputs, _limit):
        s = state()
        a = s.actions.get(inputs["action"])
        if not a or a.status != "finished":
            return False, f"there is no finished action {inputs['action']}"
        start, size = inputs.get("start", 0), s.setting("history.big_result_chars") - 200
        part = a.result[start:start + size]
        more = f"\n[Continue with start={start + size}]" if start + size < len(a.result) else "\n[End]"
        return True, part + more
    return Tool("open_result", "Read the full result of an earlier action, a part at a time.",
                {"type": "object", "properties": {"action": {"type": "string", "description": "Such as A3"},
                                                  "start": {"type": "integer", "minimum": 0, "description": "First character to show"}},
                 "required": ["action"], "additionalProperties": False}, call, only_reads=True, time_limit="30s")


def _result(effect: str, text: str, images=()) -> dict:
    return {"effect": effect, "result": text, **({"images": list(images)} if images else {})}


class Worker:
    def __init__(self, store, receipts, run_id: str, tools: dict[str, Tool], deciders: list, on_entry=lambda s, e: None,
                 on_note=lambda text: None):
        self.store, self.receipts, self.run_id = store, receipts, run_id
        self.tools = {**tools, "open_result": open_result_tool(lambda: self.s)}
        self.deciders, self.on_entry, self.on_note = deciders, on_entry, on_note
        self.s = loop.State(run_id=run_id)
        self.claim_no = 0
        self._stop, self._lost = threading.Event(), threading.Event()

    # Working

    def work(self, ask=None) -> loop.State | None:
        """Move the run until it ends, or pauses and `ask` is None. Returns None if someone else has the run.

        `ask(state)` is called about once a second while the run is paused.
        """
        claim = self.store.claim(self.run_id)
        if claim is None:
            s = loop.fold(self.store.entries(self.run_id), self.run_id)
            return s if s.ended else None
        self.claim_no = claim
        self.s = loop.State(run_id=self.run_id)
        self._stop, self._lost = threading.Event(), threading.Event()
        threading.Thread(target=self._keep_claim, daemon=True).start()
        try:
            for e in self.store.entries(self.run_id):
                loop.apply(self.s, e)
            while True:
                if self._lost.is_set():
                    raise LostClaim(f"another worker has taken over {self.run_id}")
                self._take_messages()
                step = loop.next_step(self.s, now_ms())
                if step["do"] == "nothing":
                    return self.s
                if step["do"] == "wait":
                    if ask is None:
                        return self.s
                    ask(self.s)
                    continue
                getattr(self, "_" + step["do"])(step)
        finally:
            self._stop.set()
            self.store.release(self.run_id, self.claim_no)

    def _keep_claim(self):
        stop, lost = self._stop, self._lost
        # Its own connection, so a renewal can never land inside one of the main thread's saves.
        db = apsw.Connection(str(self.store.path))
        db.set_busy_timeout(BUSY_MS)
        while not stop.wait(RENEW_SECONDS):
            try:
                db.execute("UPDATE runs SET claim_until=? WHERE run_id=? AND owner=? AND claim_no=?",
                           (now_ms() + CLAIM_SECONDS * 1000, self.run_id, self.store.worker, self.claim_no))
                if db.changes() != 1:
                    lost.set()
                    return
            except apsw.Error:
                pass   # try again at the next renewal. Every save checks the claim anyway

    def _save(self, *rows, messages=()):
        before = self.s.last_seq
        rows = [r if len(r) == 4 else (self.s.step, *r) for r in rows]
        self.store.save(self.run_id, self.claim_no, before, rows, loop.summary, messages)
        for e in self.store.entries(self.run_id, before):
            loop.apply(self.s, e)
            self.on_entry(self.s, e)

    def _take_messages(self):
        for m in self.store.inbox(self.run_id):
            rows = []
            if m["type"] == "answer":
                rows = loop.closing_rows(self.s, m)
            elif not self.s.ended:
                rows = [("input.received", None, {"message": m["id"], "kind": m["type"], "sender": m["sender"],
                                                  "text": m["data"].get("text", "")})]
            if rows:
                self._save(*rows, messages=[m["id"]])
            else:
                self.store.drop_messages([m["id"]])

    # One method per thing the loop can ask for

    def _end(self, step):
        for c in commands.stop_all(self.run_id):   # before the end is saved, so a crash here can't leave one behind
            self.on_note(f"Stopped the command {c['command']}")
        self._save(*loop.ending_rows(self.s, step))

    def _hand_over(self, step):
        self._save(*loop.hand_over_rows(self.s, step))

    def _expire(self, step):
        self._save(("wait.closed", step["wait"], {"answer": "expired", "by": "vian"}))

    def _skip(self, step):
        self._save(*[("action.finished", ref, {"effect": "not_done", "skipped": True, "result": f"Skipped, because {step['why']}."})
                     for ref in step["actions"]])

    def _give_up(self, step):
        self._save(*[("action.finished", ref, {"effect": "not_done", "result": "vian stopped each time it tried this."})
                     for ref in step["actions"]])

    def _refuse_finish(self, step):
        self._save(("check.finished", step["decision"], {"verdict": "blocked", "rule": "result", "reason": step["why"]}))

    def _count_lost_answer(self, step):
        self._save(("decide.finished", step["decision"],
                    {"kind": "lost", "cost": self.s.decisions[-1].set_aside, "model": None, "raw": None,
                     "why": "vian stopped before the answer was saved"}))

    def _ask_for_steps(self, step):
        self._open_wait("step_limit", reason=f"{self.s.step} steps are used up")

    def _open_wait(self, kind, a: loop.Action | None = None, reason="", before=()):
        tool, more = self.tools.get(a.tool) if a else None, {}
        if kind == "approval" and tool:
            if tool.always and tool.needs_approval():
                more = {"always": tool.always, "always_key": tool.always_key(a.digest)}
            if tool.preview:
                try:
                    shown, more["saw"] = tool.preview(a.inputs)
                    more |= {"preview": shown} if shown else {}
                except (OSError, ValueError):
                    more["saw"] = "gone"   # it changed this very moment. The approval won't fit, so the AI has to look again
        self._save(*before, ("wait.opened", f"W{self.s.waits + 1}", {
            "kind": kind, "reason": reason, "who": "anyone using this computer account",
            "expires_at": now_ms() + int(seconds(self.s.setting("approvals.expire_after")) * 1000),
            **({"action": a.ref, "action_id": a.id, "tool": a.tool, "inputs": a.inputs, "digest": a.digest,
                "tool_version": tool.version() if tool else None, **more} if a else {})}))

    def _decide(self, step):
        s, started = self.s, self.s.started
        time.sleep(step["delay_ms"] / 1000)
        decider = self.deciders[step["decider"]]
        kept = micros(s.setting("step_limit.wrap_up_usd")) if s.setting("step_limit.wrap_up_call") and not step["wrap_up"] else 0
        ref, n, seq = f"D{len(s.decisions) + 1}", step["step"], s.last_seq
        opening = {"decider": step["decider"], "name": decider.name, "why": step["why"], "wrap_up": step["wrap_up"],
                   "set_aside": 0, "recipe": {"entries_through": seq}}
        try:
            request = decider.prepare(s, started["tools"], started["money"] - s.spent - kept, step["wrap_up"])
        except NoMoney:
            return self._end(loop.end("cut_short", "money", "not enough left for another answer"))
        except TooLong as e:
            return self._end(loop.end("cut_short", "history too long", str(e)))
        except ProviderError as e:
            return self._save((n, "decide.started", ref, opening), (n, "decide.finished", ref, self._failed(e, 0)))
        opening |= {"set_aside": request.set_aside, "fingerprint": digest(request.body)}
        if s.setting("storage.save_full_view"):
            opening["view"] = request.body
        self._save((n, "decide.started", ref, opening))
        crash.point("before_ask")
        try:
            answer = decider.ask(request)
            crash.point("after_ask")
            data = self._answered(answer)
        except ProviderError as e:
            data = self._failed(e, request.set_aside if e.may_be_billed else 0)
        except Unreadable as e:
            data = {"kind": "unreadable", "cost": e.cost, "model": e.model, "raw": e.raw, "why": str(e)}
        self._save((n, "decide.finished", ref, data))

    def _failed(self, e: ProviderError, cost: int) -> dict:
        return {"kind": "provider_error", "cost": cost, "model": None, "raw": None, "why": str(e), "temporary": e.temporary}

    def _answered(self, answer) -> dict:
        data = {"kind": answer.kind, "cost": answer.cost, "model": answer.model, "raw": answer.raw}
        if answer.kind == "finish":
            return data | {"result": answer.result}
        if answer.kind == "unsure":
            return data | {"why": answer.why}
        most = self.s.setting("limits.actions_per_decision")
        if len(answer.actions) > most:
            raise Unreadable(f"it asked for {len(answer.actions)} actions at once, and the most is {most}",
                             answer.cost, answer.model, answer.raw)
        seq, first, restored = self.s.last_seq + 1, len(self.s.actions) + 1, self.store.restored()
        return data | {"say": answer.say, "actions": [
            {"ref": f"A{first + i}", "id": f"{self.run_id}.{seq}.{i + 1}" + (f".r{restored}" if restored else ""),
             "tool": a["tool"], "inputs": a["inputs"], "digest": digest(a["inputs"]), "call_id": a["call_id"],
             "reads": self.s.started["tools"].get(a["tool"], {}).get("only_reads", False)}
            for i, a in enumerate(answer.actions)]}

    # Acting

    def _act(self, step):
        rows, ready = [], []
        for ref in step["actions"]:
            a = self.s.actions[ref]
            tool = self.tools.get(a.tool)
            unexplained = [] if a.reads else self.receipts.unexplained(self.store)
            verdict = guards.check(self.s, a, tool, now_ms(), unexplained)
            if verdict["verdict"] == "ask":
                if rows:
                    break   # finish what comes before it first. The loop comes back to this one
                return self._open_wait("approval", a, verdict["reason"], before=[("check.finished", ref, verdict)])
            rows.append(("check.finished", ref, verdict))
            if verdict["verdict"] == "allowed":
                rows.append(self._starting(a, tool))
                ready.append(a)
            else:
                rows.append(("action.finished", ref, {"effect": "not_done", "result": f"Blocked: {verdict['reason']}."}))
        self._save(*rows)
        if ready and not ready[0].reads:
            self._change(ready[0])
        elif ready:
            self._read(ready)

    def _starting(self, a, tool):
        more = {}
        if tool.preview and not a.approved:   # nobody was shown the change, so keep it for the journal
            try:
                more = {"preview": tool.preview(a.inputs)[0]}
            except (OSError, ValueError):
                pass
        return ("action.started", a.ref, {
            "action_id": a.id, "tool": a.tool, "inputs": a.inputs, "digest": a.digest, "try": a.tries + 1,
            "time_limit_ms": tool.limit_ms(), "only_reads": tool.only_reads, "can_undo": tool.can_undo,
            "lookup": tool.lookup, "ignores_repeat_id": tool.ignores_repeat_id, **more})

    def _call(self, a, limit):
        tool = self.tools[a.tool]
        inputs = {**a.inputs, tool.id_input: a.id} if tool.id_input else a.inputs
        return timed(lambda: tool.call(inputs, limit), limit + 1)

    def _read(self, actions):
        def one(a):
            try:
                ok, text, *images = self._call(a, a.time_limit_ms / 1000)
            except Exception as e:
                ok, text, images = False, str(e) or type(e).__name__, []
            return _result("done" if ok else "not_done", text, *images)
        crash.point("before_act")
        with ThreadPoolExecutor(self.s.setting("parallel.reads_at_once")) as pool:
            waiting = {pool.submit(one, a): a for a in actions}
            for f in as_completed(waiting):
                self._save(("action.finished", waiting[f].ref, f.result()))

    def _change(self, a):
        """Send one change. If no clear answer comes back, the action stays open and the loop settles it."""
        try:
            self.receipts.before(a.id, self.run_id, a.tool, a.digest, now_ms())
        except OSError as e:
            return self._save(("action.finished", a.ref, {"effect": "not_done", "result": f"Not started: the receipt could not be saved ({e})."}))
        crash.point("before_act")
        left = a.started_at + a.time_limit_ms - now_ms()
        if left <= 0 or self._lost.is_set():
            return   # this process was frozen. Someone else may be settling the action by now
        try:
            ok, text, *images = self._call(a, left / 1000)
        except NotSent as e:
            ok, text, images = False, str(e), []
        except Exception as e:
            self.on_note(f"No clear answer from {a.tool}: {str(e) or type(e).__name__}")
            return
        crash.point("after_act")
        if not ok and look_up(self.tools[a.tool], self.tools, a.id):
            ok, text = True, f"The tool reported an error, but a check shows it happened. It said: {text}"
        self._finish_change(a, "done" if ok else "not_done", text, *images)

    def _finish_change(self, a, effect, text, images=()):
        self._save(("action.finished", a.ref, _result(effect, text, images)))
        try:
            self.receipts.after(a.id, effect)
        except OSError:
            pass   # the first receipt line is the one that protects

    def _settle(self, step):
        a = self.s.actions[step["action"]]
        tool = self.tools.get(a.tool)
        until = a.started_at + a.time_limit_ms
        if until > now_ms():
            self.on_note(f"{a.ref} may still be on its way. Waiting {(until - now_ms()) / 1000:.0f} seconds before checking")
        while until > now_ms():
            if self._lost.wait(min(1, max(0.001, (until - now_ms()) / 1000))):
                return
        found = look_up(tool, self.tools, a.id) if tool else None
        if found:
            return self._finish_change(a, "done", "It happened. vian checked with the service.")
        if self.s.cancelled:
            return self._finish_change(a, "not_done" if found is False else "unknown", "The run was cancelled before this was clear.")
        safe_to_resend = tool and (found is False or tool.ignores_repeat_id) and a.tries < loop.ACTION_TRIES
        if not safe_to_resend:
            return self._open_wait("unknown_result", a, f"vian was stopped {a.tries} times while trying this. The service says it has not happened"
                                   if found is False else "vian can't tell whether this happened")
        self.on_note(f"{a.ref} " + ("did not happen" if found is False else "may have happened, but repeats are ignored")
                     + ". Sending it again with the same ID")
        self._save(self._starting(a, tool))
        self._change(a)
