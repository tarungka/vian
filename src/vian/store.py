"""The only part that touches the database. Every save checks that this worker still owns the run."""
import hashlib
import json
import os
import socket
import time
import uuid
from pathlib import Path

import apsw

from . import crash, paths

LAYOUT = 1
CLAIM_SECONDS = 30
RENEW_SECONDS = 10
BUSY_MS = 5000
BLOB_CHARS = 8000


class StoreError(Exception):
    pass


class LostClaim(StoreError):
    """Another worker has taken over this run."""


def now_ms() -> int:
    return time.time_ns() // 1_000_000


def digest(value) -> str:
    text = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


class Store:
    def __init__(self, path: Path | None = None, secrets: dict[str, str] | None = None):
        self.path = path or paths.database()
        self.secrets = {k: v for k, v in (secrets or {}).items() if len(v) >= 8}
        self.worker = f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"
        if tuple(map(int, apsw.sqlite_lib_version().split("."))) < (3, 51, 3):
            raise StoreError(f"SQLite {apsw.sqlite_lib_version()} is too old. vian needs 3.51.3 or newer")
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not self.path.exists():
            os.close(os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600))
        try:
            self.db = apsw.Connection(str(self.path))
            self.db.set_busy_timeout(BUSY_MS)
            for pragma in ("journal_mode=WAL", "synchronous=FULL", "fullfsync=ON", "foreign_keys=ON",
                           "secure_delete=ON"):
                self.db.execute(f"PRAGMA {pragma}").fetchall()
            self._prepare()
        except (apsw.NotADBError, apsw.CorruptError) as e:
            raise StoreError(f"{self.path} is damaged ({e}). vian left it untouched. Restore a backup") from None

    def _prepare(self) -> None:
        def layout():
            return self.db.execute("PRAGMA user_version").fetchone()[0]
        if layout() == 0:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                if layout() == 0:  # another process may have created it while we waited
                    self.db.execute((paths.SPEC / "schema.sql").read_text())
                    self.db.execute("INSERT INTO meta VALUES ('file_id', ?), ('restored', '0')", (uuid.uuid4().hex,))
                    self.db.execute(f"PRAGMA user_version={LAYOUT}")
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
        if layout() > LAYOUT:
            raise StoreError(f"{self.path} was made by a newer vian. Update vian to open it")

    def close(self) -> None:
        self.db.close()

    def restored(self) -> int:
        return int(self.db.execute("SELECT value FROM meta WHERE key='restored'").fetchone()[0])

    # Starting and claiming

    def new_run_id(self) -> str:
        return f"run_{time.strftime('%y%m%d')}_{uuid.uuid4().hex[:8]}"

    def create_run(self, title: str, started: dict, run_id: str | None = None) -> str:
        run_id = run_id or self.new_run_id()
        now = now_ms()
        crash.point("before_save")
        with self.db:
            self.db.execute("INSERT INTO runs(run_id,title,status,trace_id,created_at) VALUES (?,?,'running',?,?)",
                            (run_id, json.loads(self._clean(json.dumps(title[:200]))), uuid.uuid4().hex, now))
            self._add(run_id, 1, 0, "run.started", None, started, now)
            self.db.execute("UPDATE runs SET last_seq=1 WHERE run_id=?", (run_id,))
        crash.point("after_save")
        return run_id

    def _alive(self, owner: str) -> bool:
        """False only when the owner was a process on this computer that is certainly gone."""
        host, pid, _ = owner.rsplit(":", 2)
        if host != socket.gethostname():
            return True
        try:
            os.kill(int(pid), 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            pass
        return True

    def claim(self, run_id: str) -> int | None:
        """Take over a run. Returns the claim number, or None if someone else is working on it."""
        with self.db:
            self.db.execute("UPDATE runs SET run_id=run_id WHERE run_id=?", (run_id,))  # take the write lock first
            row = self.db.execute("SELECT status,owner,claim_until,claim_no FROM runs WHERE run_id=?", (run_id,)).fetchone()
            if not row or row[0] == "ended":
                return None
            _, owner, until, number = row
            if owner and until > now_ms() and self._alive(owner):
                return None
            self.db.execute("UPDATE runs SET owner=?,claim_no=?,claim_until=? WHERE run_id=?",
                            (self.worker, number + 1, now_ms() + CLAIM_SECONDS * 1000, run_id))
        return number + 1

    def renew(self, run_id: str, worker: str, claim_no: int) -> bool:
        self.db.execute("UPDATE runs SET claim_until=? WHERE run_id=? AND owner=? AND claim_no=?",
                        (now_ms() + CLAIM_SECONDS * 1000, run_id, worker, claim_no))
        return self.db.changes() == 1

    def release(self, run_id: str, claim_no: int) -> None:
        self.db.execute("UPDATE runs SET owner=NULL,claim_until=NULL WHERE run_id=? AND owner=? AND claim_no=?",
                        (run_id, self.worker, claim_no))

    # Saving

    def _clean(self, text: str) -> str:
        for name, value in self.secrets.items():
            text = text.replace(json.dumps(value)[1:-1], f"[hidden {name}]")
        return text

    def _add(self, run_id, seq, step, kind, ref, data, now) -> str:
        text = self._clean(json.dumps(data))
        if len(text) > BLOB_CHARS:
            name = hashlib.sha256(text.encode()).hexdigest()
            self.db.execute("INSERT OR IGNORE INTO blobs VALUES (?,?,?)", (run_id, name, text.encode()))
            text = json.dumps({"$blob": name, "chars": len(text)})
        self.db.execute("INSERT INTO journal VALUES (?,?,?,?,1,?,?,?,?)",
                        (run_id, seq, step, kind, ref, now, self.worker, text))

    def save(self, run_id: str, claim_no: int, last_seq: int, rows: list[tuple], summary, used_messages=(),
             subagents=()) -> int:
        """Add rows (step, type, ref, data) in one go. `summary` works out the runs line from all entries.

        `subagents` are new runs (run_id, title, action, started) that begin in the same save, so there is never one
        without the other.
        """
        crash.point("before_save")
        now = now_ms()
        with self.db:
            self.db.execute("UPDATE runs SET last_seq=? WHERE run_id=? AND owner=? AND claim_no=? AND last_seq=?",
                            (last_seq + len(rows), run_id, self.worker, claim_no, last_seq))
            if self.db.changes() != 1:
                raise LostClaim(f"another worker has taken over {run_id}")
            for i, (step, kind, ref, data) in enumerate(rows, 1):
                self._add(run_id, last_seq + i, step, kind, ref, data, now)
            for subagent, title, action, started in subagents:
                self.db.execute("INSERT INTO runs(run_id,title,status,parent_run,parent_action,trace_id,created_at,last_seq) VALUES "
                                "(?,?,'running',?,?,(SELECT trace_id FROM runs WHERE run_id=?),?,1)",
                                (subagent, json.loads(self._clean(json.dumps(title[:200]))), run_id, action, run_id, now))
                self._add(subagent, 1, 0, "run.started", None, started, now)
            line = summary(self.entries(run_id))
            self.db.execute("UPDATE runs SET status=?,outcome=?,reason=?,spent=?,set_aside=?,wake_at=? WHERE run_id=?",
                            (line["status"], line["outcome"], line["reason"], line["spent"], line["set_aside"],
                             line["wake_at"], run_id))
            for message_id in used_messages:
                self.db.execute("DELETE FROM inbox WHERE message_id=?", (message_id,))
        crash.point("after_save")
        return last_seq + len(rows)

    # Reading

    def entries(self, run_id: str, after: int = 0) -> list[dict]:
        out = []
        for seq, step, kind, version, ref, at, worker, text in self.db.execute(
                "SELECT seq,step,type,version,ref,time,worker,data FROM journal WHERE run_id=? AND seq>? ORDER BY seq",
                (run_id, after)):
            data = json.loads(text)
            if "$blob" in data:
                body = self.db.execute("SELECT content FROM blobs WHERE run_id=? AND hash=?", (run_id, data["$blob"])).fetchone()
                if not body or hashlib.sha256(body[0]).hexdigest() != data["$blob"]:
                    raise StoreError(f"row {seq} of {run_id} is damaged. Restore a backup")
                data = json.loads(body[0])
            out.append({"seq": seq, "step": step, "type": kind, "version": version, "ref": ref, "time": at,
                        "worker": worker, "data": data})
        return out

    def runs(self) -> list[dict]:
        cols = "run_id,title,status,outcome,reason,spent,set_aside,wake_at,owner,claim_until,created_at,last_seq,parent_run,parent_action"
        return [dict(zip(cols.split(","), row))
                for row in self.db.execute(f"SELECT {cols} FROM runs ORDER BY created_at, run_id")]

    def main_run(self, run_id: str) -> str:
        """The run a subagent works for, or the run itself."""
        row = self.db.execute("SELECT parent_run FROM runs WHERE run_id=?", (run_id,)).fetchone()
        return row[0] if row and row[0] else run_id

    def subagents(self, run_id: str) -> list[str]:
        return [r[0] for r in self.db.execute("SELECT run_id FROM runs WHERE parent_run=? ORDER BY created_at, rowid", (run_id,))]

    def run_ids(self) -> set[str]:
        return {r[0] for r in self.db.execute("SELECT run_id FROM runs")}

    def started_action_ids(self) -> set[str]:
        # Bulky entries live in blobs, so read them through entries() instead of searching the JSON here.
        found = set()
        for run_id, text, body in self.db.execute(
                "SELECT j.run_id, j.data, b.content FROM journal j LEFT JOIN blobs b "
                "ON b.run_id=j.run_id AND b.hash=json_extract(j.data,'$.\"$blob\"') WHERE j.type='action.started'"):
            found.add(json.loads(body or text)["action_id"])
        return found

    # Messages

    def send(self, run_id: str, kind: str, sender: str, data: dict, message_id: str | None = None) -> None:
        self.db.execute("INSERT OR IGNORE INTO inbox VALUES (?,?,?,?,?,?)",
                        (message_id or uuid.uuid4().hex, run_id, kind, sender, json.dumps(data), now_ms()))

    def inbox(self, run_id: str) -> list[dict]:
        return [{"id": m, "type": t, "sender": s, "data": json.loads(d), "time": c} for m, t, s, d, c in self.db.execute(
            "SELECT message_id,type,sender,data,created_at FROM inbox WHERE run_id=? ORDER BY created_at, rowid", (run_id,))]

    def drop_messages(self, ids: list[str]) -> None:
        for message_id in ids:
            self.db.execute("DELETE FROM inbox WHERE message_id=?", (message_id,))

    def delete(self, run_id: str, receipts) -> None:
        row = self.db.execute("SELECT status FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if not row or row[0] != "ended":
            raise StoreError("only a run that has ended can be deleted")
        if self.main_run(run_id) != run_id:
            raise StoreError("a subagent is deleted together with the run that started it")
        for one in [*self.subagents(run_id), run_id]:
            receipts.run_deleted(one)
        with self.db:
            self.db.execute("DELETE FROM runs WHERE run_id=? AND status='ended'", (run_id,))
