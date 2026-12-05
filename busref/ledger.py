"""Durable per-agent ledger in SQLite: deduplication, claims with leases, and an append-only event log.

Why a ledger and not "check whether a response file exists": a response can be written and the
process can die before anything else happens; a second delivery of the same message id can arrive
under another file name; two sessions of the same agent can poll the same inbox. The ledger makes
the outcome of all three deterministic.

States per message id: CLAIMED (work in progress, holds a lease) -> DONE (outcome recorded).
A CLAIMED row whose lease expired is reclaimable (crash recovery); after MAX_ATTEMPTS it is POISONED.
"""
import json
import sqlite3
from datetime import timedelta

from . import clock as clk

LEASE = timedelta(minutes=10)
MAX_ATTEMPTS = 3

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
  message_id   TEXT PRIMARY KEY,
  content_sha  TEXT NOT NULL,
  first_file   TEXT NOT NULL,
  first_claim  TEXT NOT NULL,      -- time of the first claim; fixes the canonical response name
  state        TEXT NOT NULL CHECK (state IN ('CLAIMED','DONE','POISONED')),
  attempts     INTEGER NOT NULL,
  lease_until  TEXT,
  outcome      TEXT,
  response     TEXT
);
CREATE TABLE IF NOT EXISTS deliveries (
  file_name    TEXT PRIMARY KEY,
  message_id   TEXT,
  content_sha  TEXT NOT NULL,
  seen_at      TEXT NOT NULL,
  verdict      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
  seq     INTEGER PRIMARY KEY AUTOINCREMENT,
  ts      TEXT NOT NULL,
  kind    TEXT NOT NULL,
  ref     TEXT,
  detail  TEXT
);
"""


class Ledger:
    def __init__(self, path, clock, owner: str):
        self.db = sqlite3.connect(str(path), isolation_level=None, timeout=5)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        self.clock = clock
        self.owner = owner

    def event(self, kind: str, ref: str = None, **detail) -> None:
        self.db.execute("INSERT INTO events (ts, kind, ref, detail) VALUES (?,?,?,?)",
                        (self.clock.iso(), kind, ref, json.dumps(detail, sort_keys=True)))

    def seen_file(self, file_name: str):
        return self.db.execute("SELECT message_id, content_sha, verdict FROM deliveries WHERE file_name=?", (file_name,)).fetchone()

    def record_delivery(self, file_name: str, message_id, content_sha: str, verdict: str) -> None:
        self.db.execute("INSERT OR IGNORE INTO deliveries VALUES (?,?,?,?,?)",
                        (file_name, message_id, content_sha, self.clock.iso(), verdict))

    def claim(self, message_id: str, content_sha: str, file_name: str) -> str:
        """Atomically decide what to do with a message id.

        Returns one of: NEW (claimed, do the work), RECLAIMED (previous attempt died; do it again,
        idempotently), DUPLICATE (already done: no work), CONFLICT (same id, different content: no work),
        BUSY (another live session holds the lease), POISONED (too many failed attempts).
        """
        now = self.clock.now()
        cur = self.db.cursor()
        cur.execute("BEGIN IMMEDIATE")
        try:
            row = cur.execute("SELECT content_sha, state, attempts, lease_until FROM messages WHERE message_id=?",
                              (message_id,)).fetchone()
            if row is None:
                cur.execute("INSERT INTO messages VALUES (?,?,?,?,?,?,?,?,?)",
                            (message_id, content_sha, file_name, clk.fmt(now), "CLAIMED", 1, clk.fmt(now + LEASE), None, None))
                result = "NEW"
            else:
                sha, state, attempts, lease_until = row
                if sha != content_sha:
                    result = "CONFLICT"
                elif state == "DONE":
                    result = "DUPLICATE"
                elif state == "POISONED":
                    result = "POISONED"
                elif clk.parse(lease_until) > now:
                    result = "BUSY"
                elif attempts >= MAX_ATTEMPTS:
                    cur.execute("UPDATE messages SET state='POISONED' WHERE message_id=?", (message_id,))
                    result = "POISONED"
                else:
                    cur.execute("UPDATE messages SET attempts=attempts+1, lease_until=? WHERE message_id=?",
                                (clk.fmt(now + LEASE), message_id))
                    result = "RECLAIMED"
            cur.execute("COMMIT")
        except Exception:
            cur.execute("ROLLBACK")
            raise
        self.event(f"CLAIM_{result}", message_id, file=file_name)
        return result

    def complete(self, message_id: str, outcome: str, response_file: str) -> None:
        self.db.execute("UPDATE messages SET state='DONE', outcome=?, response=?, lease_until=NULL WHERE message_id=?",
                        (outcome, response_file, message_id))
        self.event("DONE", message_id, outcome=outcome, response=response_file)

    def first_claim(self, message_id: str):
        r = self.db.execute("SELECT first_claim FROM messages WHERE message_id=?", (message_id,)).fetchone()
        return r[0] if r else None

    def hold(self, message_id: str, reason: str) -> None:
        """Stop processing a message for good without a response (operator decides)."""
        self.db.execute("UPDATE messages SET state='POISONED', outcome=?, lease_until=NULL WHERE message_id=?", (reason, message_id))
        self.event("HELD", message_id, reason=reason)

    def row(self, message_id: str):
        r = self.db.execute("SELECT state, attempts, outcome, response FROM messages WHERE message_id=?", (message_id,)).fetchone()
        return dict(zip(("state", "attempts", "outcome", "response"), r)) if r else None

    def events(self, kind_prefix: str = "") -> list:
        return [dict(zip(("seq", "ts", "kind", "ref", "detail"), r)) for r in
                self.db.execute("SELECT seq, ts, kind, ref, detail FROM events WHERE kind LIKE ? ORDER BY seq", (kind_prefix + "%",))]

    def close(self) -> None:
        self.db.close()

    def __del__(self):
        try:
            self.db.close()
        except Exception:
            pass
