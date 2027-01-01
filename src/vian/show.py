"""Turn journal entries into lines a person can read."""
import json
import time

from . import loop


def money(micros: int) -> str:
    return f"${micros / 1e6:.4f}".rstrip("0").rstrip(".") if micros else "$0"


def short(value, most=100) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    # Text from tools and AIs may hold control codes that would change the terminal, so drop them.
    text = "".join(c if c.isprintable() else " " for c in text)
    return text if len(text) <= most else text[:most - 1] + "…"


def clean(text: str) -> str:
    return "".join(c for c in text if c.isprintable() or c in "\n\t")


def words(e: dict) -> str:
    """One entry in plain words."""
    d, ref, kind = e["data"], e["ref"], e["type"]
    if kind == "run.started":
        text = f"Task: {short(d['task'], 200)}  (most: {d['settings']['limits.steps']} steps, {money(d['money'])})"
    elif kind == "input.received":
        text = "You asked to cancel" if d["kind"] == "cancel" else f"You said: {short(d['text'])}"
    elif kind == "decide.started":
        text = f"{ref} asks {d['name']}" + (f" ({d['why']})" if d["why"] != "first choice" else "")
    elif kind == "decide.finished":
        text = f"{ref} " + {"act": lambda: "wants: " + ", ".join(f"{a['ref']} {a['tool']} {short(a['inputs'], 70)}" for a in d["actions"]),
                            "finish": lambda: "answers", "unsure": lambda: f"is unsure: {short(d['why'])}",
                            "lost": lambda: "was lost in a crash. Counted as paid",
                            "unreadable": lambda: f"gave an unusable answer: {short(d['why'])}",
                            "provider_error": lambda: f"got no answer: {short(d['why'], 200)}"}[d["kind"]]()
        text += f"  ({money(d['cost'])})" if d["cost"] else ""
    elif kind == "check.finished":
        text = {"allowed": f"{ref} is allowed ({d['rule']})", "ask": f"{ref} needs you: {d['reason']}"}.get(
            d["verdict"], f"{ref} is blocked: {d['reason']}")
    elif kind == "wait.opened":
        text = f"{ref} your turn: {d['reason']}" if d["kind"] == "reply" else f"{ref} waits for you: {d['reason']}"
    elif kind == "wait.closed":
        text = f"{ref} {d['answer'].replace('_', ' ')}{', and ' + d['always'] + ' always allowed' if d.get('always') else ''} by {d['by']}" + (f": {short(d['note'])}" if d.get("note") else "")
    elif kind == "action.started":
        text = f"{ref} {d['tool']} starts" + (f" (try {d['try']}, same ID)" if d["try"] > 1 else "")
    elif kind == "action.finished":
        text = f"{ref} {d['effect'].replace('_', ' ')}: {short(d['result'])}" + (f"  ({money(d['cost'])})" if d.get("cost") else "")
    elif kind == "run.ended":
        text = f"{d['outcome'].replace('_', ' ').capitalize()}: {d['reason']}" + (f" ({short(d['detail'], 200)})" if d["detail"] else "") + f". Cost {money(d['cost'])}"
    else:
        text = kind
    return text


def line(e: dict, subagent: str = "") -> str:
    return (f"      subagent {subagent}" if subagent else "") + f"{e['seq']:>4}  {time.strftime('%H:%M:%S', time.localtime(e['time'] / 1000))}  {words(e)}"


def timeline(entries: list[dict]) -> list[str]:
    return [line(e) for e in entries]


def question(s: loop.State) -> str:
    """What the person is being asked, with the exact action."""
    w, mine = s.wait, s.started.get("subagent_of")
    if mine:
        return f"Subagent {mine['action']} ({short(mine['name'] or s.started['task'])}) asks:\n" + _question(s, w)
    return _question(s, w)


def _question(s: loop.State, w: dict) -> str:
    if w["kind"] == "reply":
        return clean(w["result"]) if w["result"] else f"{short(w['reason'], 400)}. You can still reply."
    if w["kind"] == "step_limit":
        return f"All {s.step} steps are used up. Allow {s.setting('step_limit.continue_adds')} more?"
    # Show every character of the inputs, escaped, so nothing in them can hide or pose as something else.
    inputs = json.dumps(w["inputs"], indent=2, ensure_ascii=True)
    if w.get("preview"):   # the change itself, already escaped, says all that the inputs do
        inputs = f"{json.dumps(w['inputs']['path'])}\n{w['preview']}"
    about = f"{w['action']} {w['tool']}\n{inputs}\nWhy you are asked: {w['reason']}"
    return about + ("\nDid it happen?" if w["kind"] == "unknown_result" else "\nAllow it?")
