"""Where vian keeps its files. VIAN_HOME moves all of them, which the tests use."""
import os
import sys
from pathlib import Path

# ponytail: read from the checkout, since the proof of concept always runs from one
SPEC = Path(__file__).resolve().parents[2] / "spec"


def home() -> Path:
    return Path(os.environ.get("VIAN_HOME") or Path.home() / ".vian")


def database() -> Path:
    return home() / "vian.db"


def user_config() -> Path:
    return home() / "config.toml"


def receipts() -> Path:
    if os.environ.get("VIAN_HOME"):
        return home() / "receipts" / "receipts.jsonl"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/vian/receipts.jsonl"
    state = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state"
    return Path(state) / "vian/receipts.jsonl"
