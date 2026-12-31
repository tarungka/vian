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


def line(s: loop.State, e: dict) -> str:
    """One entry in plain words. `s` is the state just after it."""
    d, ref, kind = e["data"], e["ref"], e["type"]
    if kind == "run.started":
        text = f"Task: {short(d['task'], 200)}  (most: {d['settings']['limits.steps']} steps, {money(d['money'])})"
    elif kind == "input.received":
        text = "You asked to cancel" if d["kind"] == "cancel" else f"You said: {short(d['text'])}"
    elif kind == "decide.started":
        text = f"{ref} asks {d['name']}" + (f" ({d['why']})" if d["why"] != "first choice" else "")
    elif kind == "decide.finished":
        text = f"{ref} " + {"act": lambda: "wants: " + ", ".join(f"{a['ref']} {a['tool']} {short(a['inputs'], 70)}" for a in d["actions"]),
                            "finish": lambda: "says it is finished", "unsure": lambda: f"is unsure: {short(d['why'])}",
                            "lost": lambda: "was lost in a crash. Counted as paid",
                            "unreadable": lambda: f"gave an unusable answer: {short(d['why'])}",
                            "provider_error": lambda: f"got no answer: {short(d['why'], 200)}"}[d["kind"]]()
        text += f"  ({money(d['cost'])})" if d["cost"] else ""
    elif kind == "check.finished":
        text = {"allowed": f"{ref} is allowed ({d['rule']})", "ask": f"{ref} needs you: {d['reason']}"}.get(
            d["verdict"], f"{ref} is blocked: {d['reason']}")
    elif kind == "wait.opened":
        text = f"{ref} waits for you: {d['reason']}"
    elif kind == "wait.closed":
        text = f"{ref} {d['answer'].replace('_', ' ')} by {d['by']}" + (f": {short(d['note'])}" if d.get("note") else "")
    elif kind == "action.started":
        text = f"{ref} {d['tool']} starts" + (f" (try {d['try']}, same ID)" if d["try"] > 1 else "")
    elif kind == "action.finished":
        text = f"{ref} {d['effect'].replace('_', ' ')}: {short(d['result'])}"
    elif kind == "run.ended":
        text = f"{d['outcome'].replace('_', ' ').capitalize()}: {d['reason']}" + (f" ({short(d['detail'], 200)})" if d["detail"] else "") + f". Cost {money(d['cost'])}"
    else:
        text = kind
    return f"{e['seq']:>4}  {time.strftime('%H:%M:%S', time.localtime(e['time'] / 1000))}  {text}"


def timeline(entries: list[dict]) -> list[str]:
    s, out = loop.State(), []
    for e in entries:
        loop.apply(s, e)
        out.append(line(s, e))
    return out


def question(s: loop.State) -> str:
    """What the person is being asked, with the exact action."""
    w = s.wait
    if w["kind"] == "step_limit":
        return f"All {s.step} steps are used up. Allow {s.setting('step_limit.continue_adds')} more?"
    # Show every character of the inputs, escaped, so nothing in them can hide or pose as something else.
    inputs = json.dumps(w["inputs"], indent=2, ensure_ascii=True)
    about = f"{w['action']} {w['tool']}\n{inputs}\nWhy you are asked: {w['reason']}"
    return about + ("\nDid it happen?" if w["kind"] == "unknown_result" else "\nAllow it?")
