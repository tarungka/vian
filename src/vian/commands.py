"""Commands that keep running, such as a development server.

vian's own process exits while it waits for a person, so each command gets a keeper: a small process of its own that
runs the command, keeps the end of its output and writes down how it ended. The keeper holds a lock on its file for as
long as it lives, so any later vian can tell for certain whether the command is still going.

Files: <vian home>/commands/<run>/<id>/ holds command, lock, state.json and output.log
"""
import fcntl
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import paths
from .tools import SECRET_NAMES, NotSent, Tool

KEPT = 1_000_000      # bytes of output kept, the newest ones
SHOWN = 6000          # characters of output shown to the AI at once
GRACE = 3             # seconds a command gets to stop by itself
MOST_RUNNING = 10     # per run


def folder(run_id: str) -> Path:
    return paths.home() / "commands" / run_id


def split(action_id: str) -> tuple[str, str]:
    """The action ID is <run>.<rest>. The rest names the command, so the same action can never start it twice."""
    run_id, _, name = action_id.partition(".")
    return run_id, name


# The keeper

def _write(here: Path, state: dict) -> None:
    copy = here / "state.new"
    copy.write_text(json.dumps(state))
    os.replace(copy, here / "state.json")


def keep(here: Path, cwd: str) -> None:
    """The keeper's whole life: python -m vian.commands <folder> <cwd>"""
    lock = open(here / "lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    os.set_inheritable(lock.fileno(), False)   # the command must not hold the lock
    stopping = threading.Event()

    def stop(*_):
        stopping.set()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    command = (here / "command").read_text()
    state = {"command": command, "pid": os.getpid(), "started": time.time(), "status": "running", "code": None, "ended": None}
    log = open(here / "output.log", "ab", buffering=0)
    try:
        p = subprocess.Popen(["/bin/sh", "-c", command], cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             preexec_fn=lambda: [signal.signal(s, signal.SIG_DFL) for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)])
    except OSError as e:
        log.write(f"it could not start: {e}\n".encode())
        return _write(here, state | {"status": "ended", "code": 127, "ended": time.time()})
    _write(here, state)   # only now does vian say that it started

    def copy_output():
        size = 0
        while part := p.stdout.read1(65536):
            log.write(part)
            size += len(part)
            if size > 2 * KEPT:   # keep the newest part, so a chatty server can't fill the disk
                with open(here / "output.log", "rb") as f:
                    f.seek(-KEPT, os.SEEK_END)
                    tail = f.read()
                log.truncate(0)
                log.write(b"[older output was dropped]\n" + tail)
                size = len(tail)
    reader = threading.Thread(target=copy_output, daemon=True)
    reader.start()
    while p.poll() is None or reader.is_alive():   # something it left in the background may still be writing
        if stopping.wait(0.1):
            break
    if stopping.is_set():
        os.killpg(0, signal.SIGTERM)   # everyone in this group. This process only notes it
        until = time.monotonic() + GRACE
        while (p.poll() is None or reader.is_alive()) and time.monotonic() < until:
            time.sleep(0.05)
    _write(here, state | {"status": "stopped" if stopping.is_set() else "ended", "code": p.poll(), "ended": time.time()})
    os.killpg(0, signal.SIGKILL)   # nothing it started is left behind, and neither is this keeper


# What vian does with them

def _running(here: Path) -> bool:
    try:
        with open(here / "lock") as f:
            fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    except FileNotFoundError:
        pass
    return False


def look(here: Path) -> dict | None:
    """One command as it is now, or None if it never started."""
    running = _running(here)   # first, since it may end in between
    try:
        state = json.loads((here / "state.json").read_text())
    except (OSError, ValueError):
        return None
    if state["status"] == "running" and not running:
        state["status"] = "lost"   # the computer stopped, or someone killed the keeper
    return {"id": here.name, **state}


def every(run_id: str) -> list[dict]:
    here = folder(run_id)
    found = [look(f) for f in here.iterdir()] if here.is_dir() else []
    return sorted((c for c in found if c), key=lambda c: c["started"])


def start(run_id: str, name: str, cwd: Path, command: str, limit: float) -> dict:
    here = folder(run_id) / name
    here.mkdir(parents=True, exist_ok=True, mode=0o700)
    if state := look(here):   # this very action already started it
        return state
    (here / "command").write_text(command)   # in full before the keeper starts, so a crash can't leave it half a command
    with open(here / "keeper.log", "wb") as out:   # -P: a file in the working folder can't pose as part of Python
        p = subprocess.Popen([sys.executable, "-P", "-m", "vian.commands", str(here), str(cwd)], stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                             start_new_session=True, env={k: v for k, v in os.environ.items() if not SECRET_NAMES.search(k)})
    threading.Thread(target=p.wait, daemon=True).start()
    until = time.monotonic() + limit
    while time.monotonic() < until:
        if state := look(here):
            return state
        if p.poll() is not None:
            raise NotSent(f"it could not start: {(here / 'keeper.log').read_text(errors='replace')[-500:]}")
        time.sleep(0.02)
    raise TimeoutError("it did not start in time")


def stop(run_id: str, name: str) -> dict | None:
    here = folder(run_id) / name
    state = look(here)
    if not state or state["status"] != "running":
        return state
    try:
        os.kill(state["pid"], signal.SIGTERM)   # the lock was held a moment ago, so this is still the keeper
    except ProcessLookupError:
        pass
    until = time.monotonic() + GRACE + 2
    while _running(here) and time.monotonic() < until:
        time.sleep(0.05)
    if _running(here):   # the keeper is stuck. It leads its own group, so this takes everything
        try:
            os.killpg(state["pid"], signal.SIGKILL)
        except ProcessLookupError:
            pass
        time.sleep(0.1)
    return look(here)


def stop_all(run_id: str) -> list[dict]:
    going = [c for c in every(run_id) if c["status"] == "running"]
    threads = [threading.Thread(target=stop, args=(run_id, c["id"])) for c in going]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return going


def forget(run_id: str) -> None:
    stop_all(run_id)
    shutil.rmtree(folder(run_id), ignore_errors=True)


def output(run_id: str, name: str, most: int = SHOWN) -> str:
    try:
        with open(folder(run_id) / name / "output.log", "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - most * 4))
            text = f.read().decode(errors="replace")
    except OSError:
        return ""
    return text if len(text) <= most and size <= most * 4 else "[... earlier output left out ...]\n" + text[-most:]


def words(c: dict) -> str:
    """How it is doing, in words."""
    after = f" after {c['ended'] - c['started']:.0f} seconds" if c.get("ended") else ""
    return {"running": f"running for {time.time() - c['started']:.0f} seconds", "ended": f"ended{after} with exit code {c['code']}",
            "stopped": f"stopped{after}", "lost": "no longer running. The computer or its keeper stopped"}[c["status"]]


def tools(run_id: str, cwd: Path) -> list[Tool]:
    def text(about):
        return {"type": "string", "description": about}

    def schema(required, **props):
        return {"type": "object", "properties": props, "required": required, "additionalProperties": False}

    def begin(inputs, limit):
        if sum(c["status"] == "running" for c in every(run_id)) >= MOST_RUNNING:
            return False, f"{MOST_RUNNING} commands are already running. Stop one first"
        name = split(inputs["action_id"])[1]
        state = start(run_id, name, cwd, inputs["command"], limit)
        until = time.monotonic() + 1   # a mistake in a command usually shows at once
        while state["status"] == "running" and time.monotonic() < until:
            time.sleep(0.05)
            state = look(folder(run_id) / name) or state
        return True, f"Command {name} is {words(state)}.\n{output(run_id, name)}".rstrip()

    def known(name):
        here = folder(run_id) / name
        return look(here) if re.fullmatch(r"[\w.]+", name) and ".." not in name else None

    def read(inputs, limit):
        name, until = inputs["id"], time.monotonic() + min(inputs.get("wait", 0), limit - 2)
        while (state := known(name)) and state["status"] == "running" and time.monotonic() < until:
            time.sleep(0.2)
        if not state:
            return False, f"there is no command {name}"
        return True, f"Command {name} is {words(state)}.\n{output(run_id, name) or '(no output)'}"

    def end(inputs, _limit):
        if not known(inputs["id"]):
            return False, f"there is no command {inputs['id']}"
        return True, f"Command {inputs['id']} is {words(stop(run_id, inputs['id']))}."

    def listed(_inputs, _limit):
        return True, "\n".join(f"{c['id']}: {words(c)}: {c['command']}" for c in every(run_id)) or "(none)"

    def find(inputs, _limit):
        return True, json.dumps({"found": look(folder(run_id) / split(inputs["action_id"])[1]) is not None})
    return [
        Tool("start_command", "Start a shell command that keeps running while you go on, such as a development server or a long build. "
             "The person approves each one. It is stopped when the chat ends. For anything that finishes quickly, use run_command. "
             "Don't put & at the end.",
             schema(["command", "action_id"], command=text("Such as: npm run dev"), action_id=text("Set by vian")), begin, approval="ask",
             time_limit="10s", lookup="complete", lookup_with="_find_command", id_input="action_id", always="this exact command", always_exact=True),
        Tool("read_command", "See how a started command is doing, and the end of its output.",
             schema(["id"], id=text("The id start_command gave"),
                    wait={"type": "integer", "minimum": 0, "maximum": 60, "description": "Seconds to wait for it to end first. Use this instead of asking again and again"}),
             read, only_reads=True, time_limit="70s", can_repeat=True),
        Tool("list_commands", "List the commands started in this chat.", schema([]), listed, only_reads=True, time_limit="30s", can_repeat=True),
        Tool("stop_command", "Stop a started command and everything it started.", schema(["id"], id=text("The id start_command gave")), end,
             approval="allow", time_limit="30s", ignores_repeat_id=True),   # stopping it twice is the same as once
        Tool("_find_command", "Tells vian whether a command was started.", schema(["action_id"], action_id=text("")), find, only_reads=True, time_limit="30s"),
    ]


if __name__ == "__main__":
    keep(Path(sys.argv[1]), sys.argv[2])
