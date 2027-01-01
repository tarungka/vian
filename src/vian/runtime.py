"""Puts the parts together: starts a new run, or picks up an old one."""
import getpass
import os
from pathlib import Path

from . import commands, deciders, loop, paths, settings
from .pretend import Payments
from .receipts import Receipts
from .settings import SettingsError, micros, seconds
from .store import Store
from .tools import install
from .worker import SUBAGENT, Worker, subagent_tool, open_result_tool

KEYS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY")


def user() -> str:
    return getpass.getuser()


def ledger() -> Path:
    return paths.home() / "pretend-payments.jsonl"


class Runtime:
    def __init__(self, folder: Path | None = None, options: dict | None = None, on_entry=None, on_note=None):
        self.folder = (folder or Path.cwd()).resolve()
        self.settings = settings.load(self.folder, options)
        self.secrets = {k: os.environ[k] for k in KEYS if os.environ.get(k)}
        self.store = Store(secrets=self.secrets)
        self.receipts = Receipts(Path(self.settings["storage.receipts_file"]).expanduser()
                                 if self.settings["storage.receipts_file"] else paths.receipts())
        self.on_entry, self.on_note = on_entry or (lambda s, e: None), on_note or (lambda text: None)
        self.servers = []

    def _tools(self, folder: Path, pretend: bool, run_id: str, limit: str) -> dict:
        if pretend:
            return Payments(ledger()).tools(os.environ.get("VIAN_PRETEND_LIMIT", "3s"))
        found, self.servers, secrets = install(self.settings.extra["tools"], folder, limit)
        self.store.secrets |= {k: v for k, v in secrets.items() if len(v) >= 8}
        return found | {t.name: t for t in commands.tools(run_id, folder)}

    def start(self, task: str, models: list[str] | None = None, person: bool = True, chat: bool = False) -> Worker:
        missing = self.settings.missing()
        if missing:
            raise SettingsError(f"set a limit first: {' and '.join(missing)}. Use --money 1 --time 10m, "
                                f"or put them in {paths.user_config()}")
        config = self.settings.extra["models"]
        names = models or [config["default"], *config.get("fallback", [])] if models or "default" in config else []
        if not names:
            raise SettingsError(f'choose an AI: use --model claude-opus-5-5, or put [models] default = "..." in {paths.user_config()}')
        names = [f"{kind}:{Path(rest).expanduser().resolve()}" if (kind := n.partition(":")[0]) in ("rules", "script") and (rest := n.partition(":")[2])
                 else n for n in names]
        makers = self._deciders(names)
        pretend = any(n.startswith("pretend:") for n in names)
        run_id = self.store.new_run_id()
        tools = self._tools(self.folder, pretend, run_id, self.settings["actions.time_limit"])
        shown = {**tools, "open_result": open_result_tool(lambda: None)}
        if self.settings["subagents.enabled"] and not pretend:
            shown[SUBAGENT] = subagent_tool()
        self.store.create_run(task, {
            "task": task, "asked_by": user(), "person": person, "chat": chat, "folder": str(self.folder), "pretend": pretend, "deciders": names,
            "tools": {n: t.describe() for n, t in shown.items() if n[0] != "_"}, "settings": self.settings.values,
            "money": micros(self.settings["limits.money_usd"]), "time_ms": int(seconds(self.settings["limits.time"]) * 1000),
            "ask_after_idle_ms": int(seconds(self.settings["approvals.ask_after_idle"]) * 1000)}, run_id)
        return Worker(self.store, self.receipts, run_id, tools, makers, self.on_entry, self.on_note)

    def resume(self, run_id: str) -> Worker:
        run_id = self.store.main_run(run_id)   # a subagent is always worked on by the run that started it
        first = loop.fold(self.store.entries(run_id)[:1]).started
        # The limit the run began with, as for its other settings
        limit = first["settings"].get("actions.time_limit", self.settings["actions.time_limit"])
        tools = self._tools(Path(first["folder"]), first["pretend"], run_id, limit)
        return Worker(self.store, self.receipts, run_id, tools, self._deciders(first["deciders"]), self.on_entry, self.on_note)

    def _deciders(self, names):
        prices = settings.prices(self.settings)
        for p in prices.values():   # a model may name its own key. Keep that out of the journal too
            if len(os.environ.get(p.get("key", ""), "")) >= 8:
                self.store.secrets[p["key"]] = os.environ[p["key"]]
        return [deciders.make(n, prices) for n in names]

    def delete(self, run_id: str) -> None:
        family = [*self.store.subagents(run_id), run_id]
        self.store.delete(run_id, self.receipts)
        for one in family:
            commands.forget(one)

    def close(self):
        for server in self.servers:
            server.close()
        self.store.close()
