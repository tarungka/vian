"""Commands for people. They never write to the journal. They leave messages in the inbox."""
import argparse
import json
import os
import select
import shlex
import shutil
import subprocess
import sys
import termios
import time
from pathlib import Path

import apsw

from . import loop, paths, settings, show
from .pretend import Payments
from .runtime import Runtime, ledger, user
from .settings import SettingsError
from .store import LostClaim, StoreError
from .worker import asking_subagent
from .tools import NotSent

DEMOS = {
    "refund": "A pretend AI refunds an order. You approve the refund.",
    "crash": "vian is killed right after the money leaves. It must not pay twice.",
    "blind": "Same crash, but the service can't be asked. vian asks you instead of guessing.",
    "circles": "The AI asks for the same thing again and again.",
    "steps": "The AI never finishes. At 5 steps, you choose.",
    "mixed": "Two reads side by side, then a change, then a read.",
}


def command(text: str) -> str:
    """A command to copy. It names the data folder when that isn't the usual one."""
    where = os.environ.get("VIAN_HOME")
    return (f"VIAN_HOME={shlex.quote(where)} " if where else "") + f"uv run vian {text}"


def fail(text) -> int:
    print(f"vian: {text}", file=sys.stderr)
    return 1


def find(store, wanted: str) -> str:
    runs = [r["run_id"] for r in store.runs() if not r["parent_run"] or r["run_id"] == wanted]
    if wanted == "last" and runs:
        return runs[-1]
    hits = [r for r in runs if r == wanted] or [r for r in runs if wanted in r]
    if len(hits) != 1:
        raise SettingsError(f"no run matches {wanted}" if not hits else f"{wanted} fits several runs: {', '.join(hits)}")
    return hits[0]


def answer(store, s: loop.State, what: str, note: str = "", always: bool = False) -> None:
    store.send(s.run_id, "answer", user(), {"wait": s.wait["ref"], "for": s.wait.get("digest"), "answer": what, "note": note,
                                            **({"always": True} if always else {})})


def asker(store):
    """Ask in this terminal, while still noticing answers given from another one."""
    asked = set()

    def ask(s):
        if s.wait["kind"] == "reply":
            return chat(s)
        choices = ("done", "not_done") if s.wait["kind"] == "unknown_result" else ("approved", "rejected")
        if s.wait["ref"] not in asked:
            asked.add(s.wait["ref"])
            termios.tcflush(sys.stdin, termios.TCIFLUSH)   # keys typed before the question don't answer it
            more = s.wait.get("always")
            print(f"\n{show.question(s)} [y/n{f', or a to always allow {more} in this run' if more else ''}] ", end="", flush=True)
        if not select.select([sys.stdin], [], [], 1)[0]:
            return
        line = sys.stdin.readline()
        if not line:   # the input was closed, so nobody can answer here
            raise KeyboardInterrupt
        reply = line.strip().lower()
        if reply in ("y", "yes"):
            answer(store, s, choices[0])
        elif reply in ("n", "no"):
            answer(store, s, choices[1])
        elif reply in ("a", "always") and s.wait.get("always"):
            answer(store, s, choices[0], always=True)
        else:
            print("Please type y or n: ", end="", flush=True)

    def chat(s):
        if s.wait["ref"] not in asked:
            asked.add(s.wait["ref"])
            termios.tcflush(sys.stdin, termios.TCIFLUSH)
            print(f"\n{show.question(s)}\n\n(reply, or /end to finish)\n> ", end="", flush=True)
        if not select.select([sys.stdin], [], [], 1)[0]:
            return
        line = sys.stdin.readline()
        if not line:
            raise KeyboardInterrupt
        if line.strip() == "/end":
            answer(store, s, "closed")
        elif line.strip():
            store.send(s.run_id, "message", user(), {"text": line.strip()})
        else:
            print("> ", end="", flush=True)
    return ask


def drive(rt: Runtime, worker) -> int:
    run_id = worker.run_id
    if rt.receipts.unexplained(rt.store):
        print("Warning: the receipts list actions this database has never heard of. It may be an old copy.\n"
              "         vian will ask before repeating any of them.", file=sys.stderr)
    try:
        s = worker.work(asker(rt.store) if sys.stdin.isatty() else None)
    except KeyboardInterrupt:
        print(f"\nStopped. Nothing is lost. Carry on with: {command('resume ' + run_id)}")
        return 130
    except (LostClaim, StoreError, apsw.Error, OSError) as e:
        return fail(f"stopped safely: {e}\nCarry on with: {command('resume ' + run_id)}")
    if s is None:
        return fail(f"another vian is working on {run_id}")
    s = s if s.wait or s.ended else asking_subagent(rt.store, run_id) or s
    if not s.wait and not s.ended:
        return fail(f"stopped early. Carry on with: {command('resume ' + run_id)}")
    if s.wait and s.wait["kind"] == "reply":
        print(f"\n{show.question(s)}\n\nReply with: {command('say ' + run_id)} \"...\"   (or close)\nThen: {command('resume ' + run_id)}")
        return 0
    if s.wait:
        choices = {"approval": f"approve {run_id}   (or reject)", "step_limit": f"continue {run_id}   (or reject)",
                   "unknown_result": f"settle {run_id} done   (or not-done)"}[s.wait["kind"]]
        print(f"\n{show.question(s)}\n\nAnswer with: {command(choices)}"
              f"\nThen: {command('resume ' + run_id)}")
        return 2
    if s.ended["result"]:
        print(f"\n{show.clean(s.ended['result'])}")
    return 0 if s.ended["outcome"] == "finished" else 3


def options(args) -> dict:
    out = {"limits.steps": args.steps, "limits.money_usd": args.money, "limits.time": args.time}
    for pair in args.set or []:
        name, eq, value = pair.partition("=")
        if not eq:
            raise SettingsError(f"--set needs name=value, not {pair!r}")
        out[name.strip()] = value.strip()
    return {k: v for k, v in out.items() if v is not None}


def runtime(args=None, opts=None) -> Runtime:
    return Runtime(Path(args.folder) if args and getattr(args, "folder", None) else None, opts,
                   lambda s, e: print(show.line(e, s.started.get("subagent_of", {}).get("action", "")), flush=True), lambda t: print(f"      … {t}", flush=True))


def cmd_run(args) -> int:
    rt = runtime(args, options(args))
    try:
        here = not args.nobody and (sys.stdin.isatty() or args.person)
        worker = rt.start(args.task, args.model, person=here, chat=sys.stdin.isatty() and here if args.chat is None else args.chat)
        print(f"Run {worker.run_id}\n{show.timeline(rt.store.entries(worker.run_id))[0]}")
        return drive(rt, worker)
    finally:
        rt.close()


def cmd_resume(args) -> int:
    rt = runtime()
    try:
        run_id = find(rt.store, args.run)
        if loop.fold(rt.store.entries(run_id)).ended:
            return fail(f"{run_id} has already ended")
        return drive(rt, rt.resume(run_id))
    finally:
        rt.close()


def cmd_runs(args) -> int:
    rt = runtime()
    for r in rt.store.runs():
        state = r["reason"] and f"{r['outcome']}: {r['reason']}".replace("_", " ") or ("waiting for you" if r["status"] == "paused" else "not finished")
        if r["parent_run"]:
            state = f"  subagent {r['parent_action']}, {state}"
        print(f"{r['run_id']}  {state:<32} {show.money(r['spent']):>9}  {show.short(r['title'], 60)}")
    return 0


def cmd_show(args) -> int:
    rt = runtime()
    run_id = find(rt.store, args.run)
    entries = rt.store.entries(run_id)
    if args.json:
        for e in entries:
            print(json.dumps(e))
        return 0
    print("\n".join(show.timeline(entries)))
    s = loop.fold(entries)
    s = s if s.wait or s.ended else asking_subagent(rt.store, run_id) or s
    if s.wait:
        print(f"\n{show.question(s)}")
    elif s.ended and s.ended["result"]:
        print("\n" + show.clean(s.ended["result"]))
    return 0


def cmd_answer(args) -> int:
    rt = runtime()
    run_id = find(rt.store, args.run)
    s = loop.fold(rt.store.entries(run_id), run_id)
    s = s if s.wait or s.ended else asking_subagent(rt.store, run_id) or s
    what = {"approve": "approved", "reject": "rejected", "continue": "approved", "close": "closed"}.get(args.command) or args.happened.replace("-", "_")
    fits = {"approve": "approval", "reject": "approval", "continue": "step_limit", "close": "reply", "settle": "unknown_result"}[args.command]
    if not s.wait or (s.wait["kind"] != fits and not (args.command == "reject" and s.wait["kind"] == "step_limit")):
        return fail(f"{run_id} is not waiting for that")
    always = getattr(args, "always", False)
    if always and not s.wait.get("always"):
        return fail(f"{s.wait['tool']} can't be allowed for good. Approve it without --always")
    answer(rt.store, s, what, args.note or "", always)
    print(f"Saved for {s.wait['ref']}. If vian isn't already working on this run: {command('resume ' + run_id)}")
    return 0


def cmd_say(args) -> int:
    rt = runtime()
    run_id = find(rt.store, args.run)
    if loop.fold(rt.store.entries(run_id)).ended:
        return fail(f"{run_id} has already ended")
    rt.store.send(run_id, "cancel" if args.command == "cancel" else "message", user(), {"text": getattr(args, "text", "")})
    print(f"Saved. If vian isn't already working on this run: {command('resume ' + run_id)}")
    return 0


def cmd_delete(args) -> int:
    rt = runtime()
    run_id = find(rt.store, args.run)
    rt.delete(run_id)
    print(f"Deleted {run_id}. Its receipts stay.")
    return 0


def cmd_settings(args) -> int:
    s, rules = settings.load(), settings.spec()
    for name, rule in rules.items():
        value = s.values.get(name, "(you must set this)")
        later = "  [not used yet]" if rule.get("later") else ""
        print(f"{name:<31} {json.dumps(value) if name in s.values else value:<20} {s.source.get(name, ''):<14} {rule['help']}{later}")
    print(f"\nYour file: {paths.user_config()}")
    return 0


def cmd_ui(args) -> int:
    from . import ui
    return ui.serve(args.port, not args.no_open)


def cmd_demo(args) -> int:
    if not args.name:
        print("Pretend AI, pretend money. Try: uv run vian demo crash\n")
        for name, about in DEMOS.items():
            print(f"  {name:<9} {about}")
        return 0
    home = paths.home() / "demo"
    shutil.rmtree(home, ignore_errors=True)   # only ever holds demo data
    env = {**os.environ, "VIAN_HOME": str(home)}
    script = {"crash": "allowed", "steps": "busy"}.get(args.name, args.name)
    run = [sys.executable, "-m", "vian.cli", "run", "Refund order 52, the mug arrived broken", "--model", f"pretend:{script}",
           "--money", "1", "--time", "10m", "--person", "--no-chat"] + (["--steps", "5"] if args.name == "steps" else [])
    print(f"{DEMOS[args.name]}\n")
    try:
        if args.name in ("crash", "blind"):
            subprocess.run(run, env={**env, "VIAN_CRASH": "after_act"})
            print("\n>>> vian was just killed. The money has left, but vian never got to write that down.")
            print(f">>> Refunds the payment service has seen: {len(Payments(home / ledger().name).sent())}")
            print(">>> Starting a new vian. All it has is the journal.\n")
            time.sleep(1)
            subprocess.run([sys.executable, "-m", "vian.cli", "resume", "last"], env=env)
        else:
            subprocess.run(run, env=env)
    except KeyboardInterrupt:
        pass
    print(f"\nRefunds the payment service has seen: {len(Payments(home / ledger().name).sent())}")
    os.environ["VIAN_HOME"] = str(home)
    print(f"Look closer: {command('show last')}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="vian", description="A crash-safe agent loop. Start with: vian demo")
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, about, work, *names):
        c = sub.add_parser(name, help=about)
        c.set_defaults(work=work)
        for n in names:
            c.add_argument(n)
        return c
    c = add("run", "start a run", cmd_run, "task")
    c.add_argument("--model", action="append", help="an AI, or rules:FILE. Repeat it to add fallbacks")
    c.add_argument("--steps"), c.add_argument("--money", help="most dollars to spend"), c.add_argument("--time", help="such as 10m")
    c.add_argument("--set", action="append", metavar="NAME=VALUE", help="change any setting for this run")
    c.add_argument("--folder", help="the working folder (default: here)")
    c.add_argument("--nobody", action="store_true", help="nobody is there to answer the step-limit question")
    c.add_argument("--chat", action=argparse.BooleanOptionalAction, help="keep the run open for replies (default: when you are at a terminal)")
    c.add_argument("--person", action="store_true", help=argparse.SUPPRESS)
    add("resume", "carry on with a run after a stop, a crash or an answer", cmd_resume, "run")
    add("runs", "list all runs", cmd_runs)
    add("show", "show what happened in a run", cmd_show, "run").add_argument("--json", action="store_true", help="every entry in full")
    for name, about in (("approve", "allow the waiting action"), ("reject", "refuse it"), ("continue", "allow more steps"),
                        ("close", "end a chat")):
        c = add(name, about, cmd_answer, "run")
        c.add_argument("--note")
        if name == "approve":
            c.add_argument("--always", action="store_true", help="also allow all file changes, or this exact command, for the rest of the run")
    c = add("settle", "say whether an uncertain action happened", cmd_answer, "run")
    c.add_argument("happened", choices=("done", "not-done"))
    c.add_argument("--note")
    add("say", "send a message to a run", cmd_say, "run", "text")
    add("cancel", "stop a run safely", cmd_say, "run")
    add("delete", "delete a finished run", cmd_delete, "run")
    add("settings", "show every setting and where it came from", cmd_settings)
    add("demo", "try it with a pretend AI and pretend money", cmd_demo).add_argument("name", nargs="?", choices=DEMOS)
    c = add("ui", "watch and test runs in your browser", cmd_ui)
    c.add_argument("--port", type=int, default=8420)
    c.add_argument("--no-open", action="store_true", help="only print the address")
    args = p.parse_args(argv)
    sys.stdout.reconfigure(line_buffering=True)
    try:
        return args.work(args)
    except (SettingsError, StoreError, NotSent) as e:
        return fail(e)
    except apsw.Error as e:
        return fail(f"the database could not be used: {e}")
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0


if __name__ == "__main__":
    sys.exit(main())
