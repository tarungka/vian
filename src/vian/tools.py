"""Tools: what they say about themselves, where they come from, and how a call is made."""
import asyncio
import json
import os
import queue
import re
import signal
import subprocess
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from .settings import SettingsError, seconds
from .store import digest

FIELDS = {"only_reads": bool, "can_undo": bool, "approval": str, "lookup": str, "lookup_with": str,
          "id_input": str, "ignores_repeat_id": bool, "time_limit": str}


class NotSent(Exception):
    """The call certainly never reached the tool."""


class NoAnswer(Exception):
    """The call may or may not have worked."""


@dataclass
class Tool:
    name: str
    description: str
    schema: dict
    call: Callable = field(repr=False, compare=False, default=None)   # (inputs, seconds) -> (ok, text)
    only_reads: bool = False
    can_undo: bool = False
    approval: str = ""                 # "" means: reads are allowed, changes ask
    lookup: str = "none"               # none, partial, complete
    lookup_with: str = ""
    id_input: str = ""
    ignores_repeat_id: bool = False
    time_limit: str = "5m"

    def __post_init__(self):
        if self.approval not in ("", "ask", "allow"):
            raise SettingsError(f'{self.name}: approval must be "ask" or "allow"')
        if self.lookup not in ("none", "partial", "complete"):
            raise SettingsError(f'{self.name}: lookup must be "none", "partial" or "complete"')
        seconds(self.time_limit)
        if self.lookup != "none" and not self.id_input:
            raise SettingsError(f"{self.name}: set id_input, so vian can pass its action ID")
        if self.lookup != "none" and not self.lookup_with:
            raise SettingsError(f"{self.name}: set lookup_with, the tool that looks an action up")
        if self.id_input and self.id_input not in self.schema.get("properties", {}):
            raise SettingsError(f"{self.name}: it has no input called {self.id_input}")

    def needs_approval(self) -> bool:
        return self.approval == "ask" or (self.approval == "" and not self.only_reads)

    def limit_ms(self) -> int:
        return int(seconds(self.time_limit) * 1000)

    def shown_schema(self) -> dict:
        """The inputs the AI may fill in. The action ID is vian's to set, so it is hidden."""
        shown = json.loads(json.dumps(self.schema))
        shown.setdefault("type", "object")
        shown.setdefault("properties", {}).pop(self.id_input, None)
        if "required" in shown:
            shown["required"] = [r for r in shown["required"] if r != self.id_input]
        return shown

    def describe(self) -> dict:
        return {"description": self.description, "schema": self.shown_schema(), "only_reads": self.only_reads,
                "version": self.version()}

    def version(self) -> str:
        facts = asdict(self)
        facts.pop("call")
        return digest(facts)[:16]


def timed(work: Callable, limit: float):
    """Run work in a thread that can't keep the process alive. Raises NoAnswer when time runs out."""
    box: queue.Queue = queue.Queue()

    def run():
        try:
            box.put((True, work()))
        except BaseException as e:
            box.put((False, e))
    threading.Thread(target=run, daemon=True).start()
    try:
        ok, value = box.get(timeout=max(limit, 0.001))
    except queue.Empty:
        raise NoAnswer(f"no answer within {limit:g} seconds") from None
    if ok:
        return value
    raise value


class Files:
    """Read and write text files inside one folder. Hidden files, such as .env, are off limits."""

    def __init__(self, root: Path):
        self.root = root.resolve()

    def _path(self, name: str) -> Path:
        path = (self.root / name).resolve()   # follows links, so a link can't lead outside
        if path != self.root and self.root not in path.parents:
            raise ValueError("that path is outside the working folder")
        if any(part.startswith(".") for part in path.relative_to(self.root).parts):
            raise ValueError("hidden files and folders are off limits")
        return path

    def _safe(self, work):
        def call(inputs, _seconds):
            try:
                return True, work(**inputs)
            except (OSError, ValueError) as e:
                return False, str(e)
        return call

    def list_files(self, folder: str = ".") -> str:
        names = sorted(p.name + ("/" if p.is_dir() else "") for p in self._path(folder).iterdir()
                       if not p.name.startswith("."))
        return "\n".join(names) or "(empty)"

    def read_file(self, path: str) -> str:
        return self._path(path).read_text()

    def write_file(self, path: str, text: str) -> str:
        target = self._path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Write a copy and swap it in, so a crash never leaves half a file.
        copy = target.with_name(f".{target.name}.vian-{os.getpid()}")
        with open(copy, "w") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(copy, target)
        return f"Wrote {len(text)} characters to {path}"

    def tools(self) -> list[Tool]:
        def schema(required, **props):
            return {"type": "object", "properties": {k: {"type": "string", "description": v} for k, v in props.items()},
                    "required": required, "additionalProperties": False}
        return [
            Tool("list_files", "List the files in a folder of the working folder.",
                 schema([], folder="Folder, relative to the working folder. Leave out for the top."),
                 self._safe(self.list_files), only_reads=True, time_limit="30s"),
            Tool("read_file", "Read a text file from the working folder.", schema(["path"], path="Relative path"),
                 self._safe(self.read_file), only_reads=True, time_limit="30s"),
            Tool("write_file", "Create or replace a text file in the working folder.",
                 schema(["path", "text"], path="Relative path", text="The whole new content"),
                 self._safe(self.write_file), ignores_repeat_id=True, time_limit="30s"),   # the same text twice is one write
        ]


SECRET_NAMES = re.compile(r"KEY|TOKEN|SECRET|PASSW|CREDENTIAL", re.I)
KEPT_OUTPUT = 100_000   # bytes kept from each end of a long output


def run_command(root: Path) -> Tool:
    """Any shell command. The person sees and approves each one, because a command can do anything they can."""
    def call(inputs, limit):
        env = {k: v for k, v in os.environ.items() if not SECRET_NAMES.search(k)}
        p = subprocess.Popen(["/bin/sh", "-c", inputs["command"]], cwd=root, env=env, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        late = threading.Event()

        def stop():
            late.set()
            try:
                os.killpg(p.pid, signal.SIGKILL)   # the command and everything it started
            except ProcessLookupError:
                pass
        timer = threading.Timer(limit, stop)
        timer.daemon = True
        timer.start()
        head, tail, cut = b"", b"", False
        while part := p.stdout.read1(65536):
            room = KEPT_OUTPUT - len(head)
            head, tail = head + part[:room], tail + part[room:]
            if len(tail) > KEPT_OUTPUT:
                tail, cut = tail[-KEPT_OUTPUT:], True
        code = p.wait()
        timer.cancel()
        out = head.decode(errors="replace") + ("\n[... the middle was left out ...]\n" if cut else "") + tail.decode(errors="replace")
        if late.is_set():
            return True, f"Killed after {limit:.0f} seconds. It may have done part of its work.\n{out}"
        # A command that ran has happened, whatever its exit code. The code is for the AI to read.
        return True, f"Exit code {code}\n{out}" if code or not out else out
    return Tool("run_command", "Run a shell command in the working folder and get its output. The person approves each one, so prefer the "
                "file tools for plain reading and writing. It can't answer prompts, and variables that look like secrets are removed.",
                {"type": "object", "properties": {"command": {"type": "string", "description": "Such as: grep -rn TODO src | head"}},
                 "required": ["command"], "additionalProperties": False}, call, approval="ask")


class McpServer:
    """One MCP tool server, started on demand and kept open in its own thread."""

    def __init__(self, name: str, command: list[str], env: dict[str, str]):
        self.name, self.command, self.env = name, command, env
        self.loop = asyncio.new_event_loop()
        self.client = None
        self._stop = None
        self._ready: queue.Queue = queue.Queue()
        threading.Thread(target=self._run, daemon=True).start()
        try:
            problem = self._ready.get(timeout=60)
        except queue.Empty:
            problem = "it did not start within 60 seconds"
        if problem:
            raise SettingsError(f"tool server {name}: {problem}")

    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._serve())

    async def _serve(self):
        from mcp import Client, StdioServerParameters
        try:
            # Only a few harmless variables, plus the ones named in the config file, reach the server.
            async with Client(StdioServerParameters(command=self.command[0], args=self.command[1:], env=self.env)) as client:
                self.client, self._stop = client, asyncio.Event()
                self._ready.put(None)
                await self._stop.wait()
        except BaseException as e:
            self._ready.put(str(e) or type(e).__name__)
        finally:
            self.client = None

    def close(self):
        if self._stop:
            self.loop.call_soon_threadsafe(self._stop.set)

    def _ask(self, work, limit: float):
        if self.client is None:
            raise NotSent(f"tool server {self.name} is not running")
        future = asyncio.run_coroutine_threadsafe(work(self.client), self.loop)
        try:
            return future.result(timeout=limit)
        except TimeoutError:
            future.cancel()
            raise NoAnswer(f"no answer within {limit:g} seconds") from None

    def list(self) -> list:
        async def work(client):
            found, cursor = [], None
            while True:
                page = await client.list_tools(cursor=cursor)
                found += page.tools
                cursor = page.next_cursor
                if not cursor:
                    return found
        return self._ask(work, 60)

    def caller(self, tool: str):
        def call(inputs, limit):
            try:
                r = self._ask(lambda c: c.call_tool(tool, inputs, read_timeout_seconds=limit), limit + 1)
            except (NotSent, NoAnswer):
                raise
            except Exception as e:   # the connection broke or the reply made no sense, so we can't tell
                raise NoAnswer(str(e) or type(e).__name__) from None
            parts = [c.text if c.type == "text" else f"[{c.type} left out]" for c in r.content]
            text = "\n".join(parts) or (json.dumps(r.structured_content) if r.structured_content else "(no output)")
            return not r.is_error, text
        return call


def look_up(tool: Tool, all_tools: dict[str, Tool], action_id: str) -> bool | None:
    """True: it happened. False: it certainly did not. None: can't tell.

    The lookup tool must answer with JSON holding "found": true or false. Anything else counts as "can't tell".
    """
    helper = all_tools.get(tool.lookup_with)
    if tool.lookup == "none" or helper is None or not helper.only_reads:
        return None
    try:
        ok, text = timed(lambda: helper.call({tool.id_input: action_id}, 30), 31)
        found = json.loads(text)["found"] if ok else None
    except Exception:
        return None
    if found is True:
        return True
    return False if found is False and tool.lookup == "complete" else None


def install(config: dict, folder: Path, default_limit: str) -> tuple[dict[str, Tool], list[McpServer], dict[str, str]]:
    """All tools for a run: the built-in file and command tools plus those from [tools] in your config file."""
    command = run_command(folder)
    command.time_limit = default_limit
    tools = {t.name: t for t in [*Files(folder).tools(), command]}
    servers, secrets = [], {}
    try:
        for name, body in config.items():
            command = body.get("command") if isinstance(body, dict) else None
            if not isinstance(command, list) or not command or not all(isinstance(c, str) for c in command):
                raise SettingsError(f'[tools.{name}] needs command = ["program", "option"]')
            env = body.get("env", {})
            missing = [v for v in env.values() if v not in os.environ]
            if missing:
                raise SettingsError(f"[tools.{name}] needs these to be set in your shell: {', '.join(missing)}")
            env = {k: os.environ[v] for k, v in env.items()}
            secrets |= {f"{name}.{k}": v for k, v in env.items()}
            server = McpServer(name, command, env)
            servers.append(server)
            offered = {t.name: t for t in server.list()}
            described = {k: v for k, v in body.items() if k not in ("command", "env")}
            for key in described:
                if key not in offered:
                    raise SettingsError(f"[tools.{name}.{key}]: the server has no such tool. It has: {', '.join(offered)}")
            for t in offered.values():
                facts = {"time_limit": default_limit, **described.get(t.name, {})}
                for key, value in facts.items():
                    if key not in FIELDS or not isinstance(value, FIELDS[key]):
                        raise SettingsError(f"[tools.{name}.{t.name}]: {key} is unknown or has the wrong type")
                if facts.get("lookup_with"):
                    if facts["lookup_with"] not in offered:
                        raise SettingsError(f"[tools.{name}.{t.name}]: there is no lookup tool {facts['lookup_with']}")
                    facts["lookup_with"] = f"{name}__{facts['lookup_with']}"
                if facts.get("ignores_repeat_id") and not facts.get("id_input"):
                    raise SettingsError(f"[tools.{name}.{t.name}]: set id_input, so vian can pass its action ID")
                full = f"{name}__{t.name}"
                tools[full] = Tool(full, t.description or t.name, t.input_schema, server.caller(t.name), **facts)
    except BaseException:
        for server in servers:
            server.close()
        raise
    return tools, servers, secrets
