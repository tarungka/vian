"""What happened in one turn, worked out from the journal: who was busy when, for how long, and what each step saw.

A turn starts with a message from the person and ends when it is their turn again. Nothing here writes anything.
"""
import json
import re
from pathlib import Path

from . import deciders, loop, settings, show, view
from .settings import SettingsError
from .store import digest

BAD = ("lost", "unreadable", "provider_error", "unsure")


def tokens(raw) -> dict | None:
    """What the provider counted. None for answers saved before vian kept this."""
    u = raw.get("usage") if isinstance(raw, dict) else None
    if not u:
        return None
    if raw["provider"] == "anthropic":
        cached = u.get("cache_read_input_tokens") or 0
        return {"in": u["input_tokens"] + cached + (u.get("cache_creation_input_tokens") or 0), "cached": cached, "out": u["output_tokens"]}
    return {"in": u["input_tokens"], "cached": (u.get("input_tokens_details") or {}).get("cached_tokens") or 0, "out": u["output_tokens"]}


def split(entries: list[dict]) -> list[list[dict]]:
    """The journal, cut into turns. Closing a chat is part of its last turn."""
    turns, waiting = [[]], False
    for e in entries:
        if e["type"] == "input.received" and e["data"]["kind"] != "cancel" and waiting:
            turns.append([])
        waiting = e["type"] == "wait.opened" and e["data"]["kind"] == "reply" or waiting and e["type"] not in ("wait.closed", "input.received")
        turns[-1].append(e)
    return turns


def _over(e: dict) -> bool:
    return e["type"] == "run.ended" or e["type"] == "wait.opened" and e["data"]["kind"] == "reply"


def turn(entries: list[dict], number: int | None, now: int, alive: bool, asking: bool = False) -> dict:
    """One turn, the latest if `number` is None. `alive` says whether a process is working on the run right now.
    `asking` says whether one of its subagents waits for the person."""
    turns = split(entries)
    n = min(max(number or len(turns), 1), len(turns))
    mine, steps, parts = turns[n - 1], {}, []
    first, over, open_now, before = mine[0], None, {}, None

    def step(ref, **new):
        return steps.setdefault(ref, {"ref": ref, "start": None, "end": None, "state": "queued", "note": "", **new})

    def busy() -> str:
        """Who the run is waiting for."""
        return next((k for k in ("you", "ai", "tool") if k in open_now.values()), "vian")

    def part(who, start, end):
        if parts and parts[-1]["who"] == who:
            parts[-1]["end"] = end
        elif end > start:
            parts.append({"who": who, "start": start, "end": end})

    for e in mine:
        d, ref, kind, at = e["data"], e["ref"], e["type"], e["time"]
        if before:
            died = before["worker"] != e["worker"] and busy() != "you" and before["type"] != "wait.closed"
            part("stopped" if died else busy(), before["time"], at)
        before = e
        if kind == "decide.started":
            step(ref, who="ai", name=d["name"]).update(start=at, state="open", note="" if d["why"] == "first choice" else d["why"])
            open_now[ref] = "ai"
        elif kind == "decide.finished":
            open_now.pop(ref, None)
            said = {"act": lambda: d["say"], "finish": lambda: d["result"]}.get(d["kind"], lambda: d["why"])()
            asked = "asked for " + ", ".join(a["tool"] for a in d["actions"]) if d["kind"] == "act" else ""
            step(ref).update(end=at, state="bad" if d["kind"] in BAD else "ok", cost=d["cost"], tokens=tokens(d["raw"]),
                             note=": ".join(x for x in (asked or ("" if d["kind"] == "finish" else d["kind"].replace("_", " ")), show.short(said)) if x))
            for a in d["actions"] if d["kind"] == "act" else ():
                step(a["ref"], who="tool", name=a["tool"], note=show.short(a["inputs"]))
        elif kind == "check.finished" and ref in steps and d["verdict"] in ("blocked", "stop"):
            steps[ref].update(state="bad", note=d["reason"])
        elif kind == "action.started":
            step(ref, who="tool", name=d["tool"])
            steps[ref].update(start=steps[ref]["start"] or at, state="open", limit_ms=d["time_limit_ms"],
                              note=show.short(d["inputs"]) + (f" (try {d['try']})" if d["try"] > 1 else ""))
            open_now[ref] = "tool"
        elif kind == "action.finished":
            open_now.pop(ref, None)
            if ref in steps:
                steps[ref].update(end=at, state="ok" if d["effect"] == "done" else "skipped" if d.get("skipped") else "bad", cost=d.get("cost", 0))
                if d["effect"] != "done":
                    steps[ref]["note"] = show.short(d["result"])
                else:
                    steps[ref]["got"] = show.short(d["result"], 300) or "(nothing)"
        elif kind == "wait.opened" and d["kind"] != "reply":
            what = steps.get(d.get("action"), {}).get("name") or d.get("action")
            step(ref, who="you", name={"approval": f"approve {what}?", "unknown_result": f"did {what} happen?"}.get(d["kind"], "more steps?")
                 ).update(start=at, state="open", note=d["reason"])
            open_now[ref] = "you"
        elif kind == "wait.closed" and ref in steps:
            open_now.pop(ref, None)
            steps[ref].update(end=at, state="ok" if d["answer"] in ("approved", "done", "not_done") else "bad",
                              note=d["answer"].replace("_", " ") + (f": {show.short(d['note'])}" if d.get("note") else ""))
        elif kind == "input.received":
            step(f"M{e['seq']}", who="you", name="asked to cancel" if d["kind"] == "cancel" else "said").update(start=at, end=at, state="ok", note=show.short(d["text"]))
        if _over(e):
            over = e
            break

    end = over["time"] if over else max(now, before["time"])
    who = None
    if not over:
        who = busy() if alive or busy() == "you" else "you" if asking else "stopped"
        part(who, before["time"], end)
    totals = {}
    for p in parts:
        totals[p["who"]] = totals.get(p["who"], 0) + p["end"] - p["start"]
    asked, counted = [s for s in steps.values() if s["who"] == "ai"], [s["tokens"] for s in steps.values() if s.get("tokens")]
    done = over["data"] if over else {}
    # In the order things happened. What was asked for but hasn't started comes last.
    in_order = sorted(steps.values(), key=lambda s: (s["start"] is None, s["start"] or 0))
    return {"n": n, "of": len(turns), "start": first["time"], "end": end, "over": bool(over), "who": who, "since": before["time"],
            "said": first["data"].get("task") or first["data"].get("text", ""),
            "answer": done.get("result"), "why": None if not over or done["outcome"] == "finished" else show.short(
                f"{done.get('ended') or done['reason']}" + (f": {done['detail']}" if done.get("detail") else ""), 300),
            "steps": in_order, "parts": parts, "totals": totals, "calls": len(asked), "cost": sum(s.get("cost", 0) for s in steps.values()),
            "tokens": {k: sum(t[k] for t in counted) for k in ("in", "cached", "out")} if counted else None}


# What is behind one step

def _pretty(value) -> str:
    # A picture is millions of letters, which nobody can read
    return re.sub(r'[A-Za-z0-9+/=]{5000,}', lambda m: f"[{len(m[0])} characters of picture]", json.dumps(value, indent=2, ensure_ascii=False))


def _thinking(raw) -> str:
    """The AI's own notes, where its provider shares them as text."""
    if not isinstance(raw, dict):
        return ""
    if raw.get("provider") == "anthropic":
        return "\n".join(b.get("thinking", "") for b in raw["content"] if b["type"] == "thinking").strip()
    return "\n".join(c.get("text", "") for o in raw.get("output", []) if o["type"] == "reasoning"
                     for c in (o.get("summary") or []) + (o.get("content") or [])).strip()


def _sent(entries: list[dict], e: dict, run_id: str) -> list[dict]:
    """What the AI was sent, built again from the journal as it stood then."""
    d = e["data"]
    s = loop.fold([x for x in entries if x["seq"] <= d["recipe"]["entries_through"]], run_id)
    turns, tools = view.build(s, d["wrap_up"]), s.started["tools"]
    body, same = d.get("view"), True
    if not body:
        try:
            decider = deciders.make(d["name"], settings.prices(settings.load(Path(s.started["folder"]))))
            if isinstance(decider, deciders.Model):
                body = decider.body(turns, tools, d["wrap_up"]) | {decider.limit_field: deciders.MAX_ANSWER}
            else:
                body = decider.prepare(s, tools, s.started["money"], d["wrap_up"]).body
        except (SettingsError, deciders.NoMoney, OSError):
            body = None
        same = body is not None and digest(body) == d.get("fingerprint")
    out = [{"name": "Checked against the fingerprint saved at the time", "text": "It matches: this is exactly what was sent."}] if same else [
        {"name": "Not certain", "bad": True, "text": "This was built again just now and doesn't match the fingerprint saved at the time. "
         "vian's instructions may have changed since, a secret may have been removed, or the answer length was cut to fit your money."}]
    if not isinstance(body, dict) or not ("instructions" in body or "system" in body):
        return out + ([{"name": "The request", "text": _pretty(body)}] if body else [])
    lines = []
    for t in turns:
        lines.append(f"{ {'person': 'You', 'decider': 'AI', 'vian': 'vian'}[t['from']] }: {t['text']}".rstrip())
        lines += [f"  AI asked for {c['tool']} {json.dumps(c['inputs'], ensure_ascii=False)}\n  It got back: {c['text'] or '(empty)'}{' [and a picture]' * bool(c['images'])}" for c in t.get("calls", ())]
    return out + [{"name": "Conversation it was sent", "text": "\n\n".join(lines)},
                  {"name": "System prompt", "text": body.get("instructions") or body.get("system")},
                  {"name": f"Tools it could use ({len(tools)})", "text": "\n".join(f"{n}: {t['description']}" for n, t in tools.items())},
                  {"name": "Whole request, raw", "text": _pretty(body)}]


def behind(entries: list[dict], ref: str, run_id: str) -> list[dict]:
    """Everything the journal knows about one step, as [{name, text, open, bad}]."""
    out, sent = [], []

    def add(name, text, **more):
        if text:
            out.append({"name": name, "text": text, **more})
    for e in entries:
        d, kind = e["data"], e["type"]
        if e["ref"] != ref and not (kind == "input.received" and ref == f"M{e['seq']}"):
            if kind in ("wait.opened", "wait.closed") and d.get("action") == ref:
                add("Asked you", d["reason"], open=True)
            continue
        if kind == "decide.finished":
            t = tokens(d["raw"])
            add("Thinking", _thinking(d["raw"]), open=True)
            add("Said", d.get("say") or d.get("result"), open=True)
            add("Asked for", "\n".join(f"{a['tool']} {json.dumps(a['inputs'], ensure_ascii=False)}" for a in d.get("actions", ())), open=True)
            add("Problem", d.get("why"), open=True, bad=True)
            add("Tokens", t and f"{t['in']} in, {t['cached']} of them from the cache. {t['out']} out.", open=True)
            add("Reply, raw", d["raw"] and _pretty(d["raw"]))
        elif kind == "decide.started":
            sent = _sent(entries, e, run_id)
        elif kind == "check.finished":
            add("Check", f"{d['verdict']}: {d['reason']} ({d['rule']})", open=True, bad=d["verdict"] in ("blocked", "stop"))
        elif kind == "action.started":
            if d["try"] == 1:
                add("Inputs", _pretty(d["inputs"]), open=True)
                add("Change", d.get("preview"), open=True)
            else:
                add(f"Try {d['try']}", "Sent again with the same ID.", open=True)
        elif kind == "action.finished":
            add("Result", d["result"], open=True, bad=d["effect"] != "done", images=d.get("images", []))
        elif kind == "wait.opened":
            add("Question", d["reason"] + (f"\n{d['tool']} {d.get('preview') or _pretty(d['inputs'])}" if d.get("inputs") is not None else ""), open=True)
        elif kind == "wait.closed":
            add("Answer", f"{d['answer'].replace('_', ' ')} by {d['by']}" + (f": {d['note']}" if d.get("note") else ""), open=True)
        elif kind == "input.received":
            add("Message", d["text"], open=True)
    if not any(x["name"] == "Inputs" for x in out):   # asked for, but never started
        for e in entries:
            for a in e["data"].get("actions", ()) if e["type"] == "decide.finished" else ():
                if a["ref"] == ref:
                    out.insert(0, {"name": "Inputs", "text": _pretty(a["inputs"]), "open": True})
    return out + sent
