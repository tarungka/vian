import os
import subprocess
import sys

import pytest

from vian.pretend import Payments
from vian.runtime import Runtime, ledger


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("VIAN_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("VIAN_PRETEND_LIMIT", "1s")
    monkeypatch.delenv("VIAN_CRASH", raising=False)
    for key in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "BRAVE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path / "home"


def start(script, person=False, chat=False, **opts):
    rt = Runtime(options={"limits.money_usd": 1, "limits.time": "1h", **{k.replace("__", "."): v for k, v in opts.items()}})
    return rt, rt.start("Refund order 52", [f"pretend:{script}"] if isinstance(script, str) else script, person=person, chat=chat)


def real(script, folder, **opts):
    """A run with a pretend AI and the real tools, working in `folder`."""
    import json
    folder.mkdir(exist_ok=True)
    file = folder.parent / f"{folder.name}-script.json"
    file.write_text(json.dumps(script))
    rt = Runtime(folder, {"limits.money_usd": 1, "limits.time": "1h", **{k.replace("__", "."): v for k, v in opts.items()}})
    return rt, rt.start("Do the job", [f"script:{file}"], person=False, chat=True)


def refunds():
    return Payments(ledger()).sent()


def reply(rt, s, answer, /, **changes):
    rt.store.send(s.run_id, "answer", "tester", {"wait": s.wait["ref"], "for": s.wait.get("digest"), "answer": answer, **changes})


def cli(*args, home=None, crash=None, stdin=subprocess.DEVNULL):
    env = {**os.environ, **({"VIAN_HOME": str(home)} if home else {}), **({"VIAN_CRASH": str(crash)} if crash else {})}
    return subprocess.run([sys.executable, "-m", "vian.cli", *args], env=env, capture_output=True, text=True, stdin=stdin, timeout=60)
