"""The rules every action must pass. An AI never approves its own work."""
import jsonschema

from . import loop
from .tools import Tool


def check(s: loop.State, a: loop.Action, tool: Tool | None, now: int, unexplained: list[dict], twin: str = "") -> dict:
    """Returns a verdict (allowed, blocked, ask or stop), the rule that decided it, and why.

    `twin` is another subagent that already made this exact change, if there is one.
    """
    def say(verdict, rule, reason):
        return {"verdict": verdict, "rule": rule, "reason": reason}

    known = s.started["tools"].get(a.tool)
    if not known:
        return say("blocked", "tool", f"there is no tool called {a.tool}")
    if tool is None:
        return say("blocked", "tool", f"{a.tool} is no longer installed")
    errors = sorted(jsonschema.Draft202012Validator(tool.shown_schema()).iter_errors(a.inputs), key=str)
    if errors:
        return say("blocked", "inputs", f"the inputs are not valid: {errors[0].message[:300]}")

    count = loop.repeats(s, a)
    if count >= s.setting("repeats.stop_at"):
        return say("stop", "repeats", f"the same action was asked for {count} times")
    if count >= s.setting("repeats.block_at"):
        return say("blocked", "repeats", f"this exact action was already asked for {count - 1} times. Try something else")

    if a.reads != tool.only_reads:
        return say("blocked", "tool changed", f"{a.tool} was changed between only reading and making changes")

    now_there = None
    if tool.preview:   # don't ask a person about a change that can't work
        try:
            now_there = tool.preview(a.inputs)[1]
        except (OSError, ValueError) as e:
            return say("blocked", "can't work", str(e))

    # An approval covers one exact action on one exact version of the tool.
    if a.approved and a.approved["digest"] == a.digest and a.approved["tool_version"] == tool.version():
        if a.approved.get("saw", now_there) != now_there:
            return say("blocked", "file changed", "the file changed after this was approved. Read it again")
        return say("allowed", "approved", f"approved in {a.approved['ref']}")
    if tool.version() != known["version"]:
        return say("ask", "tool changed", f"the settings of {a.tool} changed after this run started")
    if not tool.only_reads:
        for r in unexplained:
            if r["action"] == a.id or (r["tool"] == a.tool and r["inputs"] == a.digest):
                return say("ask", "receipt", "a receipt says this was already done, but the journal has no record of it. "
                                             "The database may come from an old backup")
        if twin:
            return say("ask", "same change", f"another subagent, {twin}, already did exactly this")
        if s.stale or now - s.last_time > s.started["ask_after_idle_ms"]:
            return say("ask", "idle", "this run sat still for a long time")
    if tool.needs_approval():
        given = tool.always and s.always.get(tool.always_key(a.digest))
        if given:
            return say("allowed", "always allowed", f"{tool.always} always allowed since {given}")
        return say("ask", "approval", "this tool asks first")
    return say("allowed", "only reads" if tool.only_reads else "allowed ahead of time", "")
