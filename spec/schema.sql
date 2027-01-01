-- vian database layout, version 1. Shared by every implementation.

CREATE TABLE meta (              -- file ID, layout version, times restored
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
) STRICT;

CREATE TABLE runs (              -- where each run is now
  run_id        TEXT PRIMARY KEY,
  title         TEXT NOT NULL,
  status        TEXT NOT NULL CHECK (status IN ('running','paused','ended')),
  outcome       TEXT CHECK (outcome IN ('finished','cut_short','failed','cancelled')),
  reason        TEXT,
  parent_run    TEXT REFERENCES runs(run_id) ON DELETE CASCADE,
  parent_action TEXT,
  last_seq      INTEGER NOT NULL DEFAULT 0,
  spent         INTEGER NOT NULL DEFAULT 0,   -- millionths of a dollar
  set_aside     INTEGER NOT NULL DEFAULT 0,
  wake_at       INTEGER,                      -- times are milliseconds, UTC
  trace_id      TEXT NOT NULL,
  owner         TEXT,
  claim_no      INTEGER NOT NULL DEFAULT 0,
  claim_until   INTEGER,
  created_at    INTEGER NOT NULL,
  CHECK ((status = 'ended') = (outcome IS NOT NULL)),
  UNIQUE (parent_run, parent_action)          -- never a second subagent
) STRICT;

CREATE TABLE journal (           -- what happened, only ever added to
  run_id  TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
  seq     INTEGER NOT NULL,
  step    INTEGER NOT NULL,
  type    TEXT NOT NULL,
  version INTEGER NOT NULL,
  ref     TEXT,                               -- D1, A1, W1
  time    INTEGER NOT NULL,
  worker  TEXT NOT NULL,
  data    TEXT NOT NULL CHECK (json_valid(data)),
  PRIMARY KEY (run_id, seq)
) STRICT;

CREATE TRIGGER journal_never_changes BEFORE UPDATE ON journal
BEGIN SELECT RAISE(ABORT, 'journal rows are never edited'); END;

CREATE TABLE blobs (             -- big content
  run_id  TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
  hash    TEXT NOT NULL,
  content BLOB NOT NULL,
  PRIMARY KEY (run_id, hash)
) STRICT;

CREATE TABLE inbox (             -- messages waiting for a run
  message_id TEXT PRIMARY KEY,
  run_id     TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
  type       TEXT NOT NULL,
  sender     TEXT NOT NULL,
  data       TEXT NOT NULL CHECK (json_valid(data)),
  created_at INTEGER NOT NULL
) STRICT;

CREATE INDEX runs_to_pick_up ON runs(status, claim_until);
CREATE INDEX inbox_by_run ON inbox(run_id, created_at);
