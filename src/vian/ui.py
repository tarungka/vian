"""A debugging page for one person on one computer: `vian ui`.

It never touches the journal. It reads runs, leaves messages in the inbox like the other commands do, and
starts and stops ordinary `vian run` and `vian resume` processes.
"""
import hmac
import json
import os
import secrets
import signal
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import apsw

from . import commands, deciders, loop, monitor, paths, settings, show
from .pretend import Payments
from .runtime import Runtime, ledger, user
from .settings import SettingsError
from .store import Store, StoreError, now_ms
from .worker import asking_subagent

PAGE = Path(__file__).with_name("ui.html")
MARKED = Path(__file__).with_name("vendor") / "marked.js"   # reads markdown. The page builds what it shows itself
KILL_POINTS = ("before_save", "after_save", "before_ask", "after_ask", "before_act", "after_act")
MOST_BODY = 1_000_000


class Refused(Exception):
    """The request can't be done. The text is shown on the page."""


class Children:
    """The vian processes this page started. They keep running if the page's server stops."""

    def __init__(self, folder: Path):
        self.folder, self.by_run, self.count, self.lock = folder, {}, 0, threading.RLock()

    def _spawn(self, args: list[str], env: dict) -> tuple[subprocess.Popen, Path]:
        self.count += 1
        log = self.folder / f"{self.count}.log"
        with open(log, "wb") as out:
            p = subprocess.Popen([sys.executable, "-u", "-m", "vian.cli", *args], stdin=subprocess.DEVNULL, stdout=out,
                                 stderr=subprocess.STDOUT, env={**os.environ, **env}, start_new_session=True)
        threading.Thread(target=p.wait, daemon=True).start()   # or a killed child would still look alive
        return p, log

    def start(self, args: list[str], env: dict) -> str:
        with self.lock:
            p, log = self._spawn(["run", *args], env)
        for _ in range(300):
            text = log.read_text(errors="replace")
            first = text.split("\n", 1)
            if len(first) == 2 and first[0].startswith("Run run_"):
                run_id = first[0][4:]
                with self.lock:
                    self.by_run[run_id] = (p, log)
                return run_id
            if p.poll() is not None:
                raise Refused(log.read_text(errors="replace").strip() or f"vian stopped at once (exit code {p.returncode}), before saving anything")
            time.sleep(0.1)
        p.kill()
        raise Refused("vian did not start within 30 seconds")

    def resume(self, run_id: str) -> None:
        with self.lock:
            self.by_run[run_id] = self._spawn(["resume", run_id], {"VIAN_CRASH": ""})

    def alive(self, run_id: str) -> subprocess.Popen | None:
        p, _ = self.by_run.get(run_id, (None, None))
        return p if p and p.poll() is None else None

    def output(self, run_id: str) -> str:
        _, log = self.by_run.get(run_id, (None, None))
        return log.read_text(errors="replace")[-4000:] if log else ""


class Api:
    def __init__(self, children: Children):
        self.children = children

    # Reading

    def _owner(self, store: Store, run: dict) -> int | None:
        """The process working on the run, if there is one."""
        if run["owner"] and run["claim_until"] > now_ms() and store._alive(run["owner"]):
            return int(run["owner"].split(":")[-2])
        return None

    def _run(self, store: Store, run_id: str) -> dict:
        for r in store.runs():
            if r["run_id"] == run_id:
                return r
        raise Refused(f"there is no run {run_id}")

    def _state(self, store: Store, run_id: str) -> loop.State:
        return loop.fold(store.entries(run_id), run_id)

    def about(self, _q) -> dict:
        rules, local, prices = settings.spec(), deciders.ollama_models(), settings.prices(settings.load())
        # Start on a model that has a key here: the cheapest one, OpenAI first. A local one if there is no key.
        ready = [m for provider, key in (("openai", "OPENAI_API_KEY"), ("anthropic", "ANTHROPIC_API_KEY")) if os.environ.get(key)
                 for m in sorted(prices, key=lambda m: prices[m]["output"])
                 if prices[m]["provider"] == provider and not prices[m].get("base_url")]
        return {"home": str(paths.home()), "folder": os.getcwd(), "kill_points": KILL_POINTS,
                "models": list(prices) + local, "first": (ready + local + [""])[0],
                "steps": rules["limits.steps"]["default"]}

    def poll(self, q: dict) -> dict:
        store = Store()
        try:
            runs = [{**{k: r[k] for k in ("run_id", "title", "status", "outcome", "reason", "created_at", "parent_run", "parent_action")},
                     "spent": show.money(r["spent"]), "pid": self._owner(store, r)} for r in reversed(store.runs())]
            asking = {r["parent_run"] for r in runs if r["parent_run"] and r["status"] == "paused"}
            for r in runs:
                r["asking"] = r["run_id"] in asking and r["status"] == "running"
            out = {"runs": runs, "run": None}
            if q.get("run") and any(r["run_id"] == q["run"] for r in runs):
                out["run"] = self._detail(store, q["run"], int(q.get("after") or 0), int(q.get("turn") or 0))
            return out
        finally:
            store.close()

    def behind(self, q: dict) -> dict:
        """Everything about one step of a turn. Asked for when it is opened, since it can be long."""
        store = Store()
        try:
            self._run(store, q.get("run"))
            return {"parts": monitor.behind(store.entries(q["run"]), q.get("ref", ""), q["run"])}
        finally:
            store.close()

    def _detail(self, store: Store, run_id: str, after: int, turn: int) -> dict:
        entries = store.entries(run_id)
        s, run, main = loop.fold(entries, run_id), self._run(store, run_id), store.main_run(run_id)
        asks = s if s.wait or s.ended else asking_subagent(store, run_id) or s   # a subagent's question is shown with the main run too
        w = asks.wait
        wait = w and {"run": asks.run_id, "ref": w["ref"], "for": w.get("digest"), "kind": w["kind"], "question": show.question(asks),
                      "expires_at": w["expires_at"], "always": w.get("always")}
        subagents = [r for r in store.runs() if r["parent_run"] == run_id]
        todo = next((a.inputs["items"] for a in reversed(s.actions.values()) if a.tool == "update_todo" and a.effect == "done"), [])
        turn_of = {e["seq"]: n for n, part in enumerate(monitor.split(entries), 1) for e in part}
        owner, mine, now = self._owner(store, self._run(store, main)), bool(self.children.alive(main)), now_ms()
        return {
            "now": now, "turn": monitor.turn(entries, turn or None, now, bool(owner) or mine, asks is not s),
            "run_id": run_id, "task": s.started["task"], "status": run["status"], "ended": s.ended, "wait": wait,
            "pid": owner, "mine": mine, "next": loop.next_step(s, now),
            "step": s.step, "steps": s.setting("limits.steps") + s.extra_steps,
            "spent": s.spent, "set_aside": s.set_aside, "money": s.started["money"],
            "worked_ms": s.worked_ms, "time_ms": s.started["time_ms"],
            "subagent_of": s.started.get("subagent_of"),
            "subagents": [{"run_id": r["run_id"], "ref": r["parent_action"], "title": r["title"], "spent": show.money(r["spent"]), "pid": owner,
                         **{k: r[k] for k in ("status", "outcome", "reason")}} for r in subagents],
            "commands": [{"id": c["id"], "command": c["command"], "going": c["status"] == "running", "text": commands.words(c),
                          "output": commands.output(run_id, c["id"], 2000)} for c in commands.every(run_id)],
            "todo": todo, "always": [f"{t} with exactly the same inputs" if rest else t for t, _, rest in (a.partition(":") for a in s.always)], "failures": s.failures, "deciders": s.started["deciders"], "folder": s.started["folder"],
            "inbox": [{"type": m["type"], "text": m["data"].get("text") or m["data"].get("answer", "")} for m in store.inbox(run_id)],
            "refunds": sum(r["id"].startswith((run_id + ".", run_id + "-")) for r in Payments(ledger()).sent()) if s.started["pretend"] else None,
            "output": self.children.output(main),
            "last_seq": s.last_seq,
            "entries": [{**e, "text": show.words(e), "turn": turn_of[e["seq"]]} for e in entries if e["seq"] > after]}

    # Doing

    def start(self, b: dict) -> dict:
        folder = Path(b.get("folder") or ".").expanduser()
        if not folder.is_dir():
            raise Refused(f"there is no folder {folder}")
        task, models = str(b.get("task") or "").strip(), str(b.get("model") or "").split()
        if not task:
            raise Refused("type a task first")
        if not models:
            raise Refused("choose a model first")
        args = ["--person", "--chat", f"--folder={folder}", *(f"--model={m}" for m in models)]
        args += [f"--{k}={str(b[k]).strip()}" for k in ("steps", "money", "time") if str(b.get(k) or "").strip()]
        crash = str(b.get("kill") or "").strip()
        if crash and crash not in KILL_POINTS and not crash.isdigit():
            raise Refused(f"kill at one of {', '.join(KILL_POINTS)}, or a number such as 7")
        return {"run_id": self.children.start([*args, "--", task], {"VIAN_CRASH": crash})}

    def _wake(self, store: Store, run_id: str) -> None:
        """Make sure a process is working on the run, so it reads its messages."""
        for_run, run_id = run_id, store.main_run(run_id)
        with self.children.lock:
            until = time.monotonic() + 5
            # It may have saved a question and be about to exit. If it stays, it reads the message within a second.
            while self.children.alive(run_id) and store.inbox(for_run) and time.monotonic() < until:
                time.sleep(0.05)
            if not self.children.alive(run_id) and not self._owner(store, self._run(store, run_id)):
                self.children.resume(run_id)

    def _open(self, store: Store, b: dict) -> loop.State:
        self._run(store, b.get("run_id"))
        s = self._state(store, b["run_id"])
        if s.ended:
            raise Refused("this run has already ended")
        return s

    def resume(self, store: Store, b: dict) -> None:
        s = self._open(store, b)
        if self._owner(store, self._run(store, store.main_run(s.run_id))):
            raise Refused("a process is already working on this run")
        self._wake(store, s.run_id)

    def answer(self, store: Store, b: dict) -> None:
        s = self._open(store, b)
        # Tied to the exact question that was on the screen, so a click can't approve a newer one.
        if not s.wait or s.wait["ref"] != b.get("wait") or s.wait.get("digest") != b.get("for"):
            raise Refused("that question is no longer open. Look at the run again")
        fits = {"unknown_result": ("done", "not_done"), "reply": ("closed",)}.get(s.wait["kind"], ("approved", "rejected"))
        if b.get("answer") not in fits:
            raise Refused(f"answer with {' or '.join(fits)}")
        store.send(s.run_id, "answer", user(), {"wait": b["wait"], "for": b.get("for"), "answer": b["answer"], "note": str(b.get("note") or ""),
                                              **({"always": True} if b.get("always") is True else {})})
        self._wake(store, s.run_id)

    def say(self, store: Store, b: dict) -> None:
        s = self._open(store, b)
        if not str(b.get("text") or "").strip():
            raise Refused("type a message first")
        store.send(s.run_id, "message", user(), {"text": str(b["text"])})
        self._wake(store, s.run_id)

    def cancel(self, store: Store, b: dict) -> None:
        s = self._open(store, b)
        store.send(s.run_id, "cancel", user(), {"text": ""})
        self._wake(store, s.run_id)

    def kill(self, store: Store, b: dict) -> None:
        p = self.children.alive(store.main_run(b.get("run_id")))
        if not p:
            raise Refused("this page can only kill processes that it started")
        os.kill(p.pid, signal.SIGKILL)

    def stop_command(self, store: Store, b: dict) -> None:
        self._run(store, b.get("run_id"))
        if b.get("id") not in [c["id"] for c in commands.every(b["run_id"])]:
            raise Refused("there is no such command")
        commands.stop(b["run_id"], b["id"])

    def delete(self, store: Store, b: dict) -> None:
        self._run(store, b.get("run_id"))
        rt = Runtime()
        try:
            rt.delete(b["run_id"])
        finally:
            rt.close()

    def do(self, name: str, b: dict) -> dict:
        if name == "start":
            return self.start(b)
        if name not in ("resume", "answer", "say", "cancel", "kill", "delete", "stop_command"):
            raise Refused(f"unknown request {name}")
        store = Store()
        try:
            getattr(self, name)(store, b)
            return {}
        finally:
            store.close()


def handler(api: Api, key: str):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def _send(self, code: int, kind: str, body: bytes, policy: str = "default-src 'none'") -> None:
            self.send_response(code)
            for name, value in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                                ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                                ("Content-Security-Policy", policy + "; frame-ancestors 'none'")):
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, value) -> None:
            self._send(code, "application/json", json.dumps(value).encode())

        def _answer(self, work) -> None:
            # A web page elsewhere can't send this header, and another user of this computer doesn't know the key.
            if not hmac.compare_digest(self.headers.get("X-Vian-Key", "").encode(), key.encode()):
                return self._json(403, {"error": "wrong key. Open the address that vian ui printed"})
            try:
                self._json(200, work())
            except (Refused, SettingsError, StoreError, apsw.Error, OSError, ValueError) as e:
                self._json(400, {"error": str(e)})

        def do_GET(self):
            path, _, query = self.path.partition("?")
            if path == "/":
                nonce = secrets.token_urlsafe(16)
                return self._send(200, "text/html; charset=utf-8", PAGE.read_bytes().replace(b"NONCE", nonce.encode()),
                                  f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'")
            if path == "/marked.js":
                return self._send(200, "text/javascript; charset=utf-8", MARKED.read_bytes())
            work = {"/api/about": api.about, "/api/poll": api.poll, "/api/behind": api.behind}.get(path)
            if not work:
                return self._json(404, {"error": "not found"})
            q = dict(p.partition("=")[::2] for p in query.split("&") if p)
            self._answer(lambda: work(q))

        def do_POST(self):
            size = int(self.headers.get("Content-Length") or 0)
            if size > MOST_BODY:
                self.close_connection = True
                return self._json(413, {"error": "too long"})
            raw = self.rfile.read(size)

            def work():
                body = json.loads(raw or b"{}")
                if not isinstance(body, dict):
                    raise Refused("expected an object")
                return api.do(self.path.removeprefix("/api/"), body)
            self._answer(work)
    return Handler


def server(port: int, folder: Path) -> tuple[ThreadingHTTPServer, str]:
    key = secrets.token_urlsafe(24)
    made = handler(Api(Children(folder)), key)
    try:
        web = ThreadingHTTPServer(("127.0.0.1", port), made)
    except OSError:   # the port is taken, so use any free one
        web = ThreadingHTTPServer(("127.0.0.1", 0), made)
    web.daemon_threads = True
    return web, f"http://127.0.0.1:{web.server_port}/#{key}"


def serve(port: int, open_it: bool) -> int:
    Store().close()   # fail here, in words, if the database can't be used
    with tempfile.TemporaryDirectory(prefix="vian-ui-") as folder:
        web, address = server(port, Path(folder))
        print(f"vian ui: {address}\nOnly this computer can open it. Runs keep going after you stop it with Ctrl-C.")
        if open_it:
            webbrowser.open(address)
        try:
            web.serve_forever()
        except KeyboardInterrupt:
            print()
        finally:
            web.server_close()
    return 0
