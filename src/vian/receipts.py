"""A list of actions kept away from the database, so an old backup can't make vian repeat one."""
import json
import os
from pathlib import Path


class Receipts:
    def __init__(self, path: Path):
        self.path = path

    def _add(self, line: dict) -> None:
        new = not self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(self.path, os.O_RDWR | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            # A blank line is harmless, and it keeps a half-written last line from spoiling this one.
            data = ("\n" + json.dumps(line) + "\n").encode()
            if os.write(fd, data) != len(data):
                raise OSError("the receipt was only partly written")
            os.fsync(fd)
        finally:
            os.close(fd)
        if new:
            folder = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(folder)
            finally:
                os.close(folder)

    def before(self, action_id: str, run_id: str, tool: str, digest: str, now: int) -> None:
        self._add({"action": action_id, "run": run_id, "tool": tool, "inputs": digest, "time": now})

    def after(self, action_id: str, effect: str) -> None:
        self._add({"action": action_id, "effect": effect})

    def run_deleted(self, run_id: str) -> None:
        self._add({"deleted_run": run_id})

    def read(self) -> tuple[list[dict], set[str]]:
        """All 'about to act' lines, and the runs that were deleted on purpose."""
        sent, deleted = [], set()
        try:
            lines = self.path.read_text(errors="replace").splitlines()
        except FileNotFoundError:
            return sent, deleted
        for text in lines:
            try:
                line = json.loads(text)
            except ValueError:
                continue
            if isinstance(line, dict) and "tool" in line and "action" in line:
                sent.append(line)
            elif isinstance(line, dict) and "deleted_run" in line:
                deleted.add(line["deleted_run"])
        return sent, deleted

    def unexplained(self, store) -> list[dict]:
        """Actions that were sent but that this database has never heard of."""
        sent, deleted = self.read()
        if not sent:
            return []
        known, runs = store.started_action_ids(), store.run_ids()
        return [r for r in sent if r["action"] not in known
                and not (r["run"] in deleted and r["run"] not in runs)]
