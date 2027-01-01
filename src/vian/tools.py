"""Tools: what they say about themselves, where they come from, and how a call is made."""
import asyncio
import base64
import binascii
import difflib
import fnmatch
import hashlib
import io
import json
import os
import queue
import re
import shutil
import signal
import stat
import subprocess
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from .settings import SettingsError, seconds
from .store import digest

FIELDS = {"only_reads": bool, "can_undo": bool, "approval": str, "lookup": str, "lookup_with": str,
          "id_input": str, "ignores_repeat_id": bool, "can_repeat": bool, "time_limit": str}


class NotSent(Exception):
    """The call certainly never reached the tool."""


class NoAnswer(Exception):
    """The call may or may not have worked."""


@dataclass
class Tool:
    name: str
    description: str
    schema: dict
    call: Callable = field(repr=False, compare=False, default=None)   # (inputs, seconds) -> (ok, text), (ok, text, pictures) or (ok, text, pictures, cost)
    only_reads: bool = False
    can_undo: bool = False
    approval: str = ""                 # "" means: reads are allowed, changes ask
    lookup: str = "none"               # none, partial, complete
    lookup_with: str = ""
    id_input: str = ""
    ignores_repeat_id: bool = False
    time_limit: str = "5m"
    always: str = ""                   # what "always allow" covers, in words. "" means it isn't offered
    always_exact: bool = False         # it covers only the very same inputs, not everything of this kind
    can_repeat: bool = False           # asking again can give a new answer, so the same call isn't treated as going in circles
    most_cost: int = 0                 # the most one call can cost, in millionths of a dollar. Set aside before it starts
    preview: Callable = field(repr=False, compare=False, default=None)   # inputs -> (what would change, a fingerprint of what is there now)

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

    def always_key(self, inputs_digest: str) -> str:
        return f"{self.name}:{inputs_digest}" if self.always_exact else self.always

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
                "version": self.version(), **({"can_repeat": True} if self.can_repeat else {})}

    def version(self) -> str:
        facts = asdict(self)
        for name in ("call", "preview"):
            facts.pop(name)
        for name in ("always", "always_exact", "can_repeat", "most_cost"):   # left out when unused, so that older runs still recognise their tools
            facts[name] or facts.pop(name)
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


def spelled(text: str) -> str:
    """Characters that can't be seen, written out, so nothing can hide in what a person approves."""
    return "".join(c if c.isprintable() or c in "\n\t" else f"\\u{ord(c):04x}" if ord(c) < 0x10000 else f"\\U{ord(c):08x}" for c in text)


SKIPPED_FOLDERS = {"node_modules", "__pycache__", "venv", "site-packages"}
MOST_MATCHES = 200
MOST_BYTES = 5_000_000   # bigger files aren't searched
DIFF_LINES = 4000        # comparing more than this takes too long


def _diff(before: str, after: str, first: int = 1) -> str:
    """The lines taken out and put in. `first` is the line number the two texts start at."""
    if "\r\n" in before and "\r\n" in after:
        before, after = before.replace("\r\n", "\n"), after.replace("\r\n", "\n")
    out = []
    for text in difflib.unified_diff(*([x for x in re.split(r"(?<=\n)", t) if x] for t in (before, after)), n=3):
        if not out and text.startswith(("---", "+++")):
            continue
        if m := re.match(r"@@ -(\d+)", text):
            out.append(f"@@ line {max(1, int(m[1])) + first - 1} @@")
            continue
        out.append(spelled(text.rstrip("\n")) + ("" if text.endswith("\n") else "\n\\ no line break at the end"))
    return "\n".join(out)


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

    def read_file(self, path: str, first: int = 1, last: int | None = None) -> str:
        lines = self._load(self._path(path)).split("\n")
        if lines[-1] == "":
            lines.pop()
        if not lines:
            return "(empty)"
        if first > len(lines):
            raise ValueError(f"{path} has only {len(lines)} lines")
        last = min(last or len(lines), len(lines))
        if last < first:
            raise ValueError("last must not be before first")
        text = "\n".join(f"{n}\t{line.rstrip(chr(13))}" for n, line in enumerate(lines[first - 1:last], first))
        return text + ("" if last - first + 1 == len(lines) else f"\n[Lines {first} to {last} of {len(lines)}]")

    def _load(self, path: Path) -> str:
        return path.read_bytes().decode()   # not read_text, which would quietly change Windows line endings

    def _save(self, target: Path, text: str) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        # Write a copy and swap it in, so a crash never leaves half a file.
        copy = target.with_name(f".{target.name}.vian-{os.getpid()}-{threading.get_ident()}")
        try:
            with open(copy, "w", newline="") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            if target.exists():
                shutil.copymode(target, copy)   # a script stays a script
            os.replace(copy, target)
        finally:
            copy.unlink(missing_ok=True)

    def write_file(self, path: str, text: str) -> str:
        self._save(self._path(path), text)
        return f"Wrote {len(text)} characters to {path}"

    def _edited(self, path: str, old: str, new: str) -> tuple[Path, str, str, int, int]:
        """The file, its text before and after, where the change starts and how much it replaces. Refuses anything unclear."""
        target = self._path(path)
        before = self._load(target)
        if "\r\n" in before:
            old, new = (re.sub(r"(?<!\r)\n", "\r\n", x) for x in (old, new))
        if not old:
            raise ValueError("old is empty. To create or replace a whole file, use write_file")
        if old == new:
            raise ValueError("old and new are the same")
        at = before.find(old)
        if at < 0:
            raise ValueError(f"the old text is not in {path}. Read the file again and copy it exactly, without the line numbers")
        if before.find(old, at + 1) >= 0:
            raise ValueError(f"the old text is in {path} more than once. Include more of the lines around it")
        return target, before, before[:at] + new + before[at + len(old):], at, len(old)

    def edit_file(self, path: str, old: str, new: str) -> str:
        target, before, after, at, _ = self._edited(path, old, new)
        self._save(target, after)
        return f"Changed {path} at line {before.count(chr(10), 0, at) + 1}"

    def preview_edit(self, inputs: dict) -> tuple[str, str]:
        _, before, after, at, old_size = self._edited(**inputs)
        # Only the lines around the change, so a huge file is quick too.
        start = before.rfind("\n", 0, at) + 1
        for _ in range(3):
            start = before.rfind("\n", 0, max(0, start - 1)) + 1
        end = at + old_size
        for _ in range(4):
            end = before.find("\n", end) + 1 or len(before)
        cut = len(before) - end
        text = _diff(before[start:end], after[start:len(after) - cut], before.count("\n", 0, start) + 1)
        return text, _mark(before)

    def preview_write(self, inputs: dict) -> tuple[str | None, str]:
        target, after = self._path(inputs["path"]), inputs["text"]
        try:
            before = self._load(target) if target.exists() else None
        except UnicodeDecodeError:
            return None, hashlib.sha256(target.read_bytes()).hexdigest()
        if (before or "").count("\n") + after.count("\n") > DIFF_LINES:
            return None, _mark(before)
        if before is None:
            return "(a new file)\n" + _diff("", after), ""
        return _diff(before, after) or "(no change)", _mark(before)

    def search_files(self, limit: float, name: str = "", text: str = "", folder: str = ".") -> str:
        if not name and not text:
            raise ValueError("give a name, a text or both")
        top, stop_at = self._path(folder), time.monotonic() + limit * 0.8
        if not top.is_dir():
            raise ValueError(f"{folder} is not a folder")
        any_case = text == text.lower()
        found, note = [], ""
        for here, folders, files in os.walk(top):
            folders[:] = sorted(f for f in folders if not f.startswith(".") and f not in SKIPPED_FOLDERS)
            for file in sorted(files):
                if time.monotonic() > stop_at:
                    note = "[Stopped, because it took too long. Search a smaller folder]"
                    break
                path = Path(here, file)
                shown = str(path.relative_to(self.root))
                if file.startswith(".") or name and not fnmatch.fnmatch(shown if "/" in name else file, name):
                    continue
                if not text:
                    found.append(shown)
                else:
                    found += [f"{shown}:{n}: {line.strip()[:200]}" for n, line in self._lines(path)
                              if text in (line.lower() if any_case else line)]
                if len(found) > MOST_MATCHES:
                    found, note = found[:MOST_MATCHES], f"[Stopped at {MOST_MATCHES} matches. Search for something more exact]"
                    break
            if note:
                break
        return "\n".join([*found, note] if note else found) or "(nothing found)"

    def _lines(self, path: Path):
        try:
            real = self._path(str(path))
            facts = real.stat()
            if not stat.S_ISREG(facts.st_mode) or facts.st_size > MOST_BYTES:
                return
            raw = real.read_bytes()
        except (OSError, ValueError):   # gone, private, or a link that leads outside
            return
        if b"\0" not in raw[:8192]:
            yield from enumerate(raw.decode(errors="replace").split("\n"), 1)

    def view_image(self, inputs: dict, _seconds) -> tuple:
        try:
            path = self._path(inputs["path"])
            if path.stat().st_size > PICTURE_FILE or not path.is_file():
                raise ValueError(f"it isn't a file, or is bigger than {PICTURE_FILE // 1_000_000} MB")
            found, words = picture(path.read_bytes())
        except (OSError, ValueError) as e:
            return False, str(e)
        return True, f"{inputs['path']}, {words}", [found]

    def tools(self) -> list[Tool]:
        def schema(required, **props):
            return {"type": "object", "properties": {k: {"type": "string", "description": v} if isinstance(v, str) else v for k, v in props.items()},
                    "required": required, "additionalProperties": False}

        def line(about):
            return {"type": "integer", "minimum": 1, "description": about}

        def search(inputs, limit):
            try:
                return True, self.search_files(limit, **inputs)
            except (OSError, ValueError) as e:
                return False, str(e)
        return [
            Tool("list_files", "List the files in a folder of the working folder.",
                 schema([], folder="Folder, relative to the working folder. Leave out for the top."),
                 self._safe(self.list_files), only_reads=True, time_limit="30s"),
            Tool("read_file", "Read a text file from the working folder, or some of its lines. Each line starts with its number and a tab, "
                 "which are not part of the file. For a long file, read only the lines you need.",
                 schema(["path"], path="Relative path", first=line("First line to read"), last=line("Last line to read")),
                 self._safe(self.read_file), only_reads=True, time_limit="30s"),
            Tool("search_files", "Find files in the working folder by name, by the text inside them, or both. Text is matched exactly as "
                 "written, not as a pattern, and capitals only matter if you use any. Hidden, binary and very large files and folders "
                 f"such as node_modules are left out. Stops at {MOST_MATCHES} matches.",
                 schema([], name="File name such as *.py, or a path such as src/*.py", text="Text to find in a line",
                        folder="Folder to search. Leave out for all of it."), search, only_reads=True, time_limit="30s"),
            Tool("view_image", "Look at a picture in the working folder, such as a screenshot or a photo.",
                 schema(["path"], path="Relative path"), self.view_image, only_reads=True, time_limit="30s"),
            Tool("edit_file", "Change one place in a text file in the working folder. Read the file first.",
                 schema(["path", "old", "new"], path="Relative path",
                        old="The text to replace, exactly as it is in the file, without line numbers. It must be there exactly once.",
                        new="The text to put in its place"),
                 self._safe(self.edit_file), time_limit="30s", always="file changes", preview=lambda i: self.preview_edit(i)),
            Tool("write_file", "Create or replace a text file in the working folder. To change part of a file, use edit_file.",
                 schema(["path", "text"], path="Relative path", text="The whole new content"),
                 self._safe(self.write_file), ignores_repeat_id=True, time_limit="30s",   # the same text twice is one write
                 always="file changes", preview=lambda i: self.preview_write(i)),
        ]


PICTURE_SIDE = 2000             # the longest side sent to an AI. Claude and OpenAI both allow more
PICTURE_PIXELS = 100_000_000    # a small file can unpack to an enormous picture
PICTURE_FILE = 50_000_000


def picture(raw: bytes) -> tuple[dict, str]:
    """A picture every AI service accepts, and its size in words.

    It is always decoded and saved again. A damaged one would be refused by the AI service, and since the journal never
    changes, it would be refused again in every later turn. This also leaves out hidden facts such as where a photo was taken.
    """
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(raw), formats=("PNG", "JPEG", "GIF", "WEBP", "BMP", "TIFF")) as im:
            size = im.size
            if size[0] * size[1] > PICTURE_PIXELS:
                raise ValueError(f"the picture is too big, {size[0]} x {size[1]}")
            photo = im.format == "JPEG"
            im = ImageOps.exif_transpose(im)
            im = im.convert("RGBA" if im.has_transparency_data else "RGB")
            im.thumbnail((PICTURE_SIDE, PICTURE_SIDE))
            out = io.BytesIO()
            im.convert("RGB").save(out, "JPEG", quality=88) if photo else im.save(out, "PNG")
            if out.tell() > 3_000_000:
                photo, out = True, io.BytesIO()
                im.convert("RGB").save(out, "JPEG", quality=85)
    except (OSError, SyntaxError, Image.DecompressionBombError) as e:
        raise ValueError("that is not a picture vian can read. It reads PNG, JPEG, GIF, WebP, BMP and TIFF" if isinstance(e, Image.UnidentifiedImageError)
                         else f"the picture is damaged: {e}") from None
    words = f"{size[0]} x {size[1]}" + ("" if im.size == size or im.size == size[::-1] else f", shown at {im.size[0]} x {im.size[1]}")
    return {"type": "image/jpeg" if photo else "image/png", "data": base64.b64encode(out.getvalue()).decode()}, words


def _mark(text: str | None) -> str:
    return "" if text is None else hashlib.sha256(text.encode()).hexdigest()


def update_todo() -> Tool:
    """A list for long jobs. It lives in the journal, as the inputs of the latest call, so nothing else has to be saved."""
    def call(inputs, _limit):
        done = sum(i["state"] == "done" for i in inputs["items"])
        return True, f"Saved. {done} of {len(inputs['items'])} done."
    item = {"type": "object", "properties": {"text": {"type": "string"}, "state": {"enum": ["todo", "doing", "done"]}},
            "required": ["text", "state"], "additionalProperties": False}
    return Tool("update_todo", "Keep a short to-do list for a job with several steps. The person sees it. Send the whole list each time, "
                "and update it as you go. Skip it for small jobs.",
                {"type": "object", "properties": {"items": {"type": "array", "maxItems": 50, "items": item}}, "required": ["items"],
                 "additionalProperties": False}, call, only_reads=True, time_limit="30s")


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
                 "required": ["command"], "additionalProperties": False}, call, approval="ask",
                always="this exact command", always_exact=True)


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
            parts, pictures = [], []
            for c in r.content:
                try:
                    if c.type == "image":
                        found, words = picture(base64.b64decode(c.data))
                        pictures.append(found)
                        parts.append(f"[picture, {words}]")
                        continue
                except (ValueError, binascii.Error):
                    pass
                parts.append(c.text if c.type == "text" else f"[{c.type} left out]")
            text = "\n".join(parts) or (json.dumps(r.structured_content) if r.structured_content else "(no output)")
            return not r.is_error, text, pictures
        return call


def look_up(tool: Tool, all_tools: dict[str, Tool], action_id: str) -> bool | None:
    """True: it happened. False: it certainly did not. None: can't tell.

    The lookup tool must answer with JSON holding "found": true or false. Anything else counts as "can't tell".
    """
    subagent = all_tools.get(tool.lookup_with)
    if tool.lookup == "none" or subagent is None or not subagent.only_reads:
        return None
    try:
        ok, text, *_ = timed(lambda: subagent.call({tool.id_input: action_id}, 30), 31)
        found = json.loads(text)["found"] if ok else None
    except Exception:
        return None
    if found is True:
        return True
    return False if found is False and tool.lookup == "complete" else None


def install(config: dict, folder: Path, default_limit: str) -> tuple[dict[str, Tool], list[McpServer], dict[str, str]]:
    """All tools for a run: the built-in ones plus those from [tools] in your config file."""
    command = run_command(folder)
    command.time_limit = default_limit
    from . import web
    key = os.environ.get(web.SEARCH_KEY)
    # A Brave key was put there on purpose, so it comes first. With neither key there is no search tool.
    search = [web.search_web(key)] if key else [web.search_with_openai()] if os.environ.get("OPENAI_API_KEY") else []
    found = [*Files(folder).tools(), command, update_todo(), web.open_web_page(), *search]
    tools = {t.name: t for t in found}
    servers, secrets = [], {web.SEARCH_KEY: key} if key else {}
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
