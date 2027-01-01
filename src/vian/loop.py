"""The loop. It reads the journal and says what to do next.

Nothing here touches a clock, the network, the disk or an AI. The same entries and the same `now`
always give the same answer, so a restarted process reaches the same place, and a port can be
checked against the cases in spec/loop.
"""
from dataclasses import dataclass, field

TEMPORARY_TRIES = 3   # times to ask the same AI again when its provider has a passing problem
ACTION_TRIES = 3      # times to start the same action before giving up or asking a person


@dataclass
class Action:
    ref: str
    id: str
    tool: str
    inputs: dict
    digest: str
    reads: bool
    call_id: str
    decision: str
    seq: int
    status: str = "pending"   # pending, open, asking (a person was asked what happened), finished
    tries: int = 0
    started_at: int = 0
    time_limit_ms: int = 0
    approved: dict | None = None   # the approval that allows it
    effect: str | None = None      # done, not_done, unknown
    result: str = ""
    images: list = field(default_factory=list)   # [{"type", "data"}], the data in base64
    skipped: bool = False
    rejected: bool = False
    subagent: bool = False     # the work is done by a subagent: another run, with its own journal
    run: str | None = None   # that run, once it has started
    set_aside: int = 0       # the money it was given, or the most it can cost


@dataclass
class Decision:
    ref: str
    seq: int
    step: int
    decider: int
    wrap_up: bool
    set_aside: int
    kind: str = "open"   # open, act, finish, unsure, lost, unreadable, provider_error
    data: dict = field(default_factory=dict)
    refused: str | None = None   # why a "finish" was not accepted


@dataclass
class State:
    run_id: str = ""
    started: dict = field(default_factory=dict)
    ended: dict | None = None
    last_seq: int = 0
    step: int = 0
    extra_steps: int = 0
    spent: int = 0
    set_aside: int = 0
    worked_ms: int = 0
    last_time: int = 0
    last_worker: str = ""
    cancelled: bool = False
    expired: str | None = None      # the kind of wait that ran out
    declined_more: bool = False     # a person said no to more steps
    stuck: str | None = None
    stale: bool = False             # the run sat still for a long time and nobody has confirmed since
    wait: dict | None = None
    waits: int = 0
    turn: int = 0                   # in a chat, the entry where the person's latest turn began
    closed: dict | None = None      # in a chat, the last answer, once the person has closed the chat
    subagents: int = 0                # started so far
    subagents_open: int = 0                # open now
    subagent_ms: int = 0              # time already counted for the subagents that are open together
    always: dict = field(default_factory=dict)   # what a person always allows in this run -> the wait where they said so
    failures: int = 0
    unreadable: int = 0
    messages: list = field(default_factory=list)    # (seq, text) from the person
    decisions: list = field(default_factory=list)
    actions: dict = field(default_factory=dict)     # ref -> Action, in order

    def setting(self, name):
        return self.started["settings"][name]

    def of(self, decision: Decision) -> list[Action]:
        return [a for a in self.actions.values() if a.decision == decision.ref]


def fold(entries: list[dict], run_id: str = "") -> State:
    s = State(run_id=run_id)
    for e in entries:
        apply(s, e)
    return s


def apply(s: State, e: dict) -> None:
    d, ref, kind = e["data"], e["ref"], e["type"]
    gap = max(0, e["time"] - s.last_time) if s.last_time else 0
    waiting_for_person = s.wait is not None
    # Time only counts while one process was working. Waiting for a person, or for a restart, is free. Subagents count their own.
    if e["worker"] == s.last_worker and not waiting_for_person and not s.subagents_open:
        s.worked_ms += gap
    if s.started and gap > s.started["ask_after_idle_ms"]:
        s.stale = True
    s.last_time, s.last_worker, s.last_seq = e["time"], e["worker"], e["seq"]
    s.step = max(s.step, e["step"])

    if kind == "run.started":
        s.started, s.always = d, dict(d.get("always", {}))   # a subagent starts with what the main run may always do
    elif kind == "input.received":
        if d["kind"] == "cancel":
            s.cancelled = True
        else:
            s.messages.append((e["seq"], d["text"]))
            s.failures = s.unreadable = 0
            if s.wait and s.wait["kind"] == "reply":
                _new_turn(s, e["seq"])
    elif kind == "decide.started":
        s.decisions.append(Decision(ref, e["seq"], e["step"], d["decider"], d["wrap_up"], d["set_aside"]))
        s.set_aside += d["set_aside"]
    elif kind == "decide.finished":
        c = s.decisions[-1]
        s.set_aside -= c.set_aside
        s.spent += d["cost"]
        c.kind, c.data, c.seq = d["kind"], d, e["seq"]
        if d["kind"] == "act":
            s.unreadable = 0
            for a in d["actions"]:
                s.actions[a["ref"]] = Action(a["ref"], a["id"], a["tool"], a["inputs"], a["digest"], a["reads"],
                                             a["call_id"], ref, e["seq"], subagent=a.get("subagent", False))
        elif d["kind"] == "unreadable":
            s.unreadable += 1
    elif kind == "check.finished":
        if ref in s.actions:
            if d["verdict"] == "stop":
                s.stuck = d["reason"]
        elif d["verdict"] == "blocked":
            s.decisions[-1].refused = d["reason"]
            s.unreadable += 1
    elif kind == "wait.opened":
        s.wait, s.waits = {**d, "ref": ref}, s.waits + 1
        if d["kind"] == "unknown_result":
            s.actions[d["action"]].status = "asking"
    elif kind == "wait.closed":
        w, s.wait = s.wait, None
        if d["answer"] == "expired":
            s.expired = w["kind"]
        elif d["answer"] == "approved":
            s.stale = False
            if w["kind"] == "approval":
                s.actions[w["action"]].approved = w
                if d.get("always"):
                    s.always[w["always_key"]] = w["ref"]
            elif w["kind"] == "step_limit":
                s.extra_steps += d["steps"]
        elif d["answer"] == "rejected" and w["kind"] == "step_limit":
            s.declined_more = True
        elif d["answer"] == "closed":
            s.closed = w
    elif kind == "action.started":
        a = s.actions[ref]
        _lost_money(s, a)   # started again after a crash, and the first try may have been billed
        a.status, a.tries, a.started_at, a.time_limit_ms = "open", d["try"], e["time"], d["time_limit_ms"]
        if a.subagent:
            a.run = d["subagent_run"]
            s.subagents, s.subagents_open = s.subagents + 1, s.subagents_open + 1
        a.set_aside = d.get("money", 0)
        s.set_aside += a.set_aside
    elif kind == "action.finished":
        a = s.actions[ref]
        if a.status == "open":   # what it didn't spend comes back
            s.set_aside, s.spent, a.set_aside = s.set_aside - a.set_aside, s.spent + d.get("cost", 0), 0
        if a.subagent and a.status == "open":
            s.worked_ms += max(0, d["worked_ms"] - s.subagent_ms)   # side by side, so only the longest counts
            s.subagents_open -= 1
            s.subagent_ms = max(s.subagent_ms, d["worked_ms"]) if s.subagents_open else 0
        a.status, a.effect, a.result, a.images = "finished", d["effect"], d["result"], d.get("images", [])
        a.skipped, a.rejected = d.get("skipped", False), d.get("rejected", False)
        if a.effect == "done" and not d.get("failed"):
            s.failures = 0
        elif not a.skipped and not a.rejected:
            s.failures += 1
    elif kind == "run.ended":
        for a in s.actions.values():
            _lost_money(s, a)
        s.ended = d


def _lost_money(s: State, a: Action) -> None:
    """vian was stopped during a paid action, so count the most it can have cost."""
    if a.status == "open" and not a.subagent:
        s.set_aside, s.spent, a.set_aside = s.set_aside - a.set_aside, s.spent + a.set_aside, 0


def _new_turn(s: State, seq: int) -> None:
    """The person replied in a chat. Steps and time start again. Money never does."""
    s.wait, s.turn, s.extra_steps, s.worked_ms = None, seq, s.step, 0
    s.stuck = s.expired = None
    s.declined_more = s.stale = False


def summary(entries: list[dict]) -> dict:
    """The line in the runs table. It can always be rebuilt from the journal."""
    s = fold(entries)
    status = "ended" if s.ended else "paused" if s.wait else "running"
    return {"status": status, "outcome": s.ended and s.ended["outcome"], "reason": s.ended and s.ended["reason"],
            "spent": s.spent, "set_aside": s.set_aside, "wake_at": s.wait["expires_at"] if s.wait else None}


def repeats(s: State, a: Action) -> int:
    """How often this exact action has been asked for, counting this time.

    Starts again after a message from the person or after a different change went through, since the
    same read can then give a new answer.
    """
    if s.started["tools"].get(a.tool, {}).get("can_repeat"):
        return 1
    since = max([seq for seq, _ in s.messages if seq < a.seq], default=0)
    count = 1
    for b in reversed(s.actions.values()):
        if b.seq > a.seq or (b.seq == a.seq and _place(b) >= _place(a)):
            continue
        same = b.digest == a.digest and b.tool == a.tool
        if b.seq < since or (not b.reads and b.effect == "done" and not same):
            break
        count += same and not b.skipped
    return count


def _place(a: Action) -> int:
    return int(a.ref[1:])


def next_step(s: State, now: int) -> dict:
    """What to do next. In a chat, a run that would end hands the turn back to the person instead."""
    step = _next_step(s, now)
    if step["do"] == "end" and s.started.get("chat") and not s.closed and step["reason"] not in ("cancelled", "money"):
        return {**step, "do": "hand_over"}
    return step


def _next_step(s: State, now: int) -> dict:
    """The order of these checks matters, and matches the implementation plan."""
    if s.ended:
        return {"do": "nothing"}

    # 1. Settle anything a crash left open.
    if s.decisions and s.decisions[-1].kind == "open":
        return {"do": "count_lost_answer", "decision": s.decisions[-1].ref}
    for a in s.actions.values():
        if a.status == "open" and not a.reads:
            if a.subagent:   # also when cancelled: the subagents have to stop first
                return {"do": "subagents", "actions": [b.ref for b in s.actions.values() if b.subagent and b.status == "open"]}
            return {"do": "settle", "action": a.ref}

    # 2. Someone asked to stop.
    if s.cancelled:
        return end("cancelled", "cancelled")

    # 3. A pause.
    if s.wait:
        late = s.wait["expires_at"] is not None and now > s.wait["expires_at"]
        return {"do": "expire" if late else "wait", "wait": s.wait["ref"]}
    if s.closed:
        return end(s.closed["outcome"], s.closed["ended"], s.closed["detail"], s.closed["result"])
    if s.expired:
        return end("cut_short", "steps" if s.expired == "step_limit" else "approval expired")
    if s.stuck:
        return end("cut_short", "stuck", s.stuck)

    last = s.decisions[-1] if s.decisions and s.decisions[-1].seq > s.turn else None

    # 4. This decision still has actions to do.
    if last and last.kind == "act":
        mine = s.of(last)
        left = [a for a in mine if a.status != "finished"]
        if left:
            if last.wrap_up:
                return {"do": "skip", "actions": [a.ref for a in left], "why": "no more actions were allowed"}
            if any(a.status == "finished" and not a.reads and a.effect != "done" for a in mine):
                return {"do": "skip", "actions": [a.ref for a in left], "why": "an earlier change did not go through"}
            group = [left[0]]
            if left[0].reads or left[0].subagent:
                for a in mine[mine.index(left[0]) + 1:]:
                    if (a.reads, a.subagent) != (left[0].reads, left[0].subagent):
                        break
                    if a.status != "finished":
                        group.append(a)
                given_up = [a.ref for a in group if a.tries >= ACTION_TRIES]
                if given_up:
                    return {"do": "give_up", "actions": given_up}
            return {"do": "act", "actions": [a.ref for a in group]}

    # 5. The decider said it is finished. A newer message from the person means there is more to do.
    answered = last and all(seq < last.seq for seq, _ in s.messages)
    if last and last.wrap_up:
        return end("cut_short", "steps", result=last.data.get("result") if last.kind == "finish" else None)
    if last and last.kind == "finish" and not last.refused and answered:
        if last.data["result"].strip():
            return end("finished", "completed", result=last.data["result"], check=last.ref)
        return {"do": "refuse_finish", "decision": last.ref, "why": "the result was empty"}

    # 6. Limits.
    if s.unreadable >= s.setting("limits.unreadable_answers"):
        return end("cut_short", "bad output")
    if s.failures >= s.setting("limits.failures_in_a_row"):
        return end("cut_short", "stuck", f"{s.failures} actions failed in a row")
    if s.worked_ms >= s.started["time_ms"]:
        return end("cut_short", "time")
    if s.spent >= s.started["money"]:
        return end("cut_short", "money")

    # 7. Ask. First work out whom: the same decider, the next one, or the first one for a new step.
    decider, new_step, delay, why = 0, True, 0, "first choice"
    if last and last.kind in ("unsure", "provider_error"):
        new_step, decider = False, last.decider
        tries = 0
        for d in reversed(s.decisions):
            if d.kind != "provider_error" or d.decider != last.decider or not d.data["temporary"]:
                break
            tries += 1
        if 0 < tries < TEMPORARY_TRIES:
            delay, why = 1000 * 4 ** (tries - 1), "trying again after a passing problem"
        else:
            decider, why = last.decider + 1, "the one before was unsure or unavailable"
        if decider >= len(s.started["deciders"]) or decider > s.setting("limits.fallbacks_per_step"):
            if last.kind == "provider_error":
                return end("failed", "model provider down", last.data["why"])
            return end("cut_short", "nobody could decide", last.data["why"])
    step = s.step + 1 if new_step else s.step
    if step > s.setting("limits.steps") + s.extra_steps:
        if s.started["person"] and s.setting("step_limit.person_present") == "pause" and not s.declined_more:
            return {"do": "ask_for_steps"}
        if s.setting("step_limit.wrap_up_call") and not s.declined_more:
            return {"do": "decide", "decider": decider, "step": step, "delay_ms": 0, "wrap_up": True, "why": "last answer"}
        return end("cut_short", "steps")
    return {"do": "decide", "decider": decider, "step": step, "delay_ms": delay, "wrap_up": False, "why": why}


def end(outcome: str, reason: str, detail: str | None = None, result: str | None = None, check: str | None = None) -> dict:
    return {"do": "end", "outcome": outcome, "reason": reason, "detail": detail, "result": result, "check": check}


def _settled_rows(s: State, step: dict) -> list[tuple]:
    """Gives every action that is left one recorded outcome, and accepts the last answer."""
    rows = []
    for a in s.actions.values():
        if a.status == "asking":
            rows.append((s.step, "action.finished", a.ref, {"effect": "unknown", "result": "Nobody could say whether it happened."}))
        elif a.status != "finished":
            rows.append((s.step, "action.finished", a.ref, {"effect": "not_done", "result": "vian stopped before doing this.", "skipped": True}))
    if step["check"]:
        rows.append((s.step, "check.finished", step["check"], {"verdict": "allowed", "rule": "result", "reason": "the result is valid"}))
    return rows


def hand_over_rows(s: State, step: dict) -> list[tuple]:
    """In a chat: the answer is ready, or this turn can't go on, so it is the person's turn. It waits as long as it takes."""
    why = "vian answered" if step["outcome"] == "finished" else f"this turn stopped early: {step['reason']}" + (f" ({step['detail']})" if step["detail"] else "")
    return [*_settled_rows(s, step), (s.step, "wait.opened", f"W{s.waits + 1}", {
        "kind": "reply", "reason": why, "who": "anyone using this computer account", "expires_at": None,
        "outcome": step["outcome"], "ended": step["reason"], "detail": step["detail"], "result": step["result"]})]


def ending_rows(s: State, step: dict) -> list[tuple]:
    """The last rows of a run."""
    rows = [(s.step, "wait.closed", s.wait["ref"], {"answer": "cancelled", "by": "vian"})] if s.wait else []
    rows += _settled_rows(s, step)
    rows.append((s.step, "run.ended", None, {"outcome": step["outcome"], "reason": step["reason"], "detail": step["detail"],
                                             "result": step["result"], "cost": s.spent}))
    return rows


def closing_rows(s: State, message: dict) -> list[tuple]:
    """Rows for an answer to the open wait, or [] if the answer doesn't fit it (late, repeated or wrong)."""
    w, d = s.wait, message["data"]
    if not w or d.get("wait") != w["ref"] or d.get("for") != w.get("digest") or (w["expires_at"] is not None and message["time"] > w["expires_at"]):
        return []
    answer, by, note = d["answer"], message["sender"], d.get("note") or ""
    if answer not in {"approval": ("approved", "rejected"), "step_limit": ("approved", "rejected"),
                      "unknown_result": ("done", "not_done"), "reply": ("closed",)}[w["kind"]]:
        return []
    closed = {"answer": answer, "by": by, "note": note}
    if w["kind"] == "step_limit" and answer == "approved":
        closed["steps"] = s.setting("step_limit.continue_adds")
    if answer == "approved" and d.get("always") and w.get("always"):
        closed["always"] = w["always"]
    rows = [(s.step, "wait.closed", w["ref"], closed)]
    if w["kind"] == "approval" and answer == "rejected":
        rows.append((s.step, "action.finished", w["action"],
                     {"effect": "not_done", "rejected": True, "result": "A person said no." + (f" They said: {note}" if note else "")}))
    if w["kind"] == "unknown_result":
        text = "A person checked: it happened." if answer == "done" else "A person checked: it did not happen."
        rows.append((s.step, "action.finished", w["action"], {"effect": answer, "result": text + (f" They said: {note}" if note else "")}))
    return rows
