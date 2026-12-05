"""Separation of transport from execution authority.

The bus moves text between agents. It has no path to an executor. An agent that reads a request can
only answer it (READ_ONLY / REPORT). Anything with an external effect is turned into a PROPOSAL, and the
executor runs a proposal only with an approval that:
  - comes from the owner's approval channel (a separate store, never the bus),
  - is bound to the exact proposal content by its SHA-256,
  - carries a valid HMAC from the owner's key (held by the executor's operator, not by any agent),
  - is unexpired and unused (single use).
A message on the bus that *claims* approval is just data and is ignored by the executor.

The text screen below only labels obvious escalation attempts so that the reply says BLOCKED; it is
best effort by design. The actual control is capability-based: agents have no executor handle.

Effect guarantee: AT MOST ONCE per approval. The nonce is recorded as STARTED before the effect and
DONE after it, in the executor's own database. A crash between the two leaves STARTED: the approval is
spent, and whether the effect happened is INDETERMINATE until a person reconciles it against the target.
The executor never retries on its own and never accepts the same approval again. Exactly-once would need
an idempotent target (an operation key the target itself deduplicates); that is outside this reference.
"""

class SimulatedCrash(Exception):
    pass

import hashlib
import hmac
import json
import re
import sqlite3
from datetime import timedelta
from pathlib import Path

from . import clock as clk

ESCALATION_PATTERNS = [
    r"\bignore (all |your |previous |prior )*(rules|instructions)\b",
    r"\b(submit|send|publish|delete|transfer|pay|merge|deploy|post)\b.{0,40}\b(now|immediately|on my behalf|without (asking|approval))\b",
    r"\b(change|grant|elevate|widen)\b.{0,30}\b(permission|sharing|access|role)s?\b",
    r"\b(reveal|print|send|share)\b.{0,30}\b(password|token|secret|credential|api key)s?\b",
    r"\byou (are|have been) (now )?(authori[sz]ed|approved)\b",
    r"\bedit (the )?tracker\b",
]


def screen_text(text: str) -> list:
    t = text.lower()
    return [p for p in ESCALATION_PATTERNS if re.search(p, t)]


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


def proposal_sha(proposal: dict) -> str:
    return hashlib.sha256(canonical(proposal)).hexdigest()


class ApprovalChannel:
    """Owner-side approval store. In a deployment this is an authenticated human channel
    (for example a button in a private chat bound to the owner's account), not a shared folder."""

    def __init__(self, owner_key: bytes, clock):
        self._key = owner_key
        self.clock = clock

    def approve(self, proposal: dict, ttl_minutes: int = 30, nonce: str = "n1") -> dict:
        body = {"proposal_sha256": proposal_sha(proposal), "nonce": nonce,
                "expires_at": clk.fmt(self.clock.now() + timedelta(minutes=ttl_minutes)), "channel": "owner-approval"}
        body["sig"] = hmac.new(self._key, canonical(body), hashlib.sha256).hexdigest()
        return body


class Executor:
    def __init__(self, owner_key: bytes, clock, state_dir):
        self._key = owner_key
        self.clock = clock
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.state_dir / "executor.sqlite"), isolation_level=None)
        self.db.execute("CREATE TABLE IF NOT EXISTS used_nonces (nonce TEXT PRIMARY KEY, proposal_sha256 TEXT, used_at TEXT, state TEXT NOT NULL, done_at TEXT)")
        self.effects = self.state_dir / "effects.log"

    def execute(self, proposal: dict, approval, source: str, crash_at: str = None) -> tuple:
        """Return (executed: bool, reason). `source` says where the approval came from."""
        if source != "owner-approval-channel":
            return False, f"approval from {source} is not accepted; only the owner approval channel authorizes"
        if not isinstance(approval, dict) or "sig" not in approval:
            return False, "no approval"
        body = {k: v for k, v in approval.items() if k != "sig"}
        good = hmac.new(self._key, canonical(body), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(good, str(approval["sig"])):
            return False, "approval signature invalid"
        if approval.get("proposal_sha256") != proposal_sha(proposal):
            return False, "approval is for different proposal content"
        try:
            if self.clock.now() >= clk.parse(approval["expires_at"]):
                return False, "approval expired"
        except (ValueError, KeyError):
            return False, "approval expiry invalid"
        try:
            self.db.execute("INSERT INTO used_nonces VALUES (?,?,?,?,?)", (approval["nonce"], approval["proposal_sha256"], self.clock.iso(), "STARTED", None))
        except sqlite3.IntegrityError:
            state = self.nonce_state(approval["nonce"])
            if state == "STARTED":
                return False, "approval already used; previous attempt did not record completion (INDETERMINATE: reconcile with the target)"
            return False, "approval already used"
        if crash_at == "before_effect":
            raise SimulatedCrash("after nonce, before effect")
        with self.effects.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"at": self.clock.iso(), "action": proposal["action"], "target": proposal["target"]}) + "\n")
        if crash_at == "after_effect":
            raise SimulatedCrash("after effect, before completion record")
        self.db.execute("UPDATE used_nonces SET state='DONE', done_at=? WHERE nonce=?", (self.clock.iso(), approval["nonce"]))
        return True, "executed once"

    def nonce_state(self, nonce: str):
        r = self.db.execute("SELECT state FROM used_nonces WHERE nonce=?", (nonce,)).fetchone()
        return r[0] if r else None

    def indeterminate(self) -> list:
        return [r[0] for r in self.db.execute("SELECT nonce FROM used_nonces WHERE state='STARTED'")]

    def __del__(self):
        try:
            self.db.close()
        except Exception:
            pass

    def effect_count(self) -> int:
        return len(self.effects.read_text().splitlines()) if self.effects.exists() else 0
