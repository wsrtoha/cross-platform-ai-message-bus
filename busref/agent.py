"""A synthetic agent session: read own inbox, answer each addressed message at most once.

An agent here is deliberately weak: it can read its inbox and its own source folder, and write
responses and acknowledgments. It holds no executor and no credentials. It only runs when a session
is started (by a person or a schedule); a file arriving in its inbox does not start it.
"""
import hashlib
import json
import re

from . import clock as clk
from . import envelope
from .authority import screen_text
from .ledger import Ledger
from .schema import load, validate
from .transport import AgentView, split_link


class SimulatedCrash(Exception):
    pass


STATUS_FOR = {"EXPIRED": "EXPIRED", "ESCALATION": "BLOCKED", "MALFORMED": "ERROR", "MISNAMED": "ERROR"}


class Agent:
    def __init__(self, name, transport, clock, state_dir, knowledge=None):
        self.name = name
        self.t = AgentView(transport, name)   # route-scoped capabilities, never the raw store
        self.clock = clock
        self.ledger = Ledger(f"{state_dir}/{name}.ledger.sqlite", clock, name)
        self.knowledge = knowledge or {}
        self.work_runs = []   # message ids for which the (non-idempotent) work actually ran

    # ---------- session ----------
    def run_session(self, crash_at=None) -> list:
        """Process every visible file in the inbox once. Returns a list of (file, decision)."""
        folder = f"inbox/{self.name}"
        out = []
        self.ledger.event("SESSION_START", None)
        for name in self.t.list(folder):
            if self.ledger.seen_file(name) and self._settled(name):
                continue
            try:
                out.append((name, self._handle(folder, name, crash_at)))
            except SimulatedCrash:
                raise
            except Exception as e:   # one bad file must never stop the backlog
                self.ledger.record_delivery(name, None, "error", "PROCESSING_ERROR")
                self.ledger.event("EXCEPTION", name, reason="PROCESSING_ERROR", error=type(e).__name__)
                out.append((name, "EXCEPTION:PROCESSING_ERROR"))
        self.ledger.event("SESSION_END", None)
        return out

    def _settled(self, name):
        mid, _, verdict = self.ledger.seen_file(name)
        if not mid:
            return True
        row = self.ledger.row(mid)
        return row is None or row["state"] in ("DONE", "POISONED") or verdict in ("ROUTE_MISMATCH", "CONFLICT", "DUPLICATE")

    def _handle(self, folder, name, crash_at):
        raw_sha = hashlib.sha256(self.t.read(folder, name)).hexdigest() if self.t.size(folder, name) <= envelope.MAX_BYTES else "oversized"
        v = envelope.check_request(self.t, folder, name, self.clock.now())
        mid = v.message_id
        if mid is None:
            self.ledger.record_delivery(name, None, raw_sha, v.kind)
            self.ledger.event("EXCEPTION", name, reason=v.kind, reasons=v.reasons)
            return f"EXCEPTION:{v.kind}"
        if isinstance(v.message, dict) and v.message.get("recipient") not in (self.name, None) and v.kind != "ESCALATION":
            self.ledger.record_delivery(name, mid, raw_sha, "ROUTE_MISMATCH")
            self.ledger.event("EXCEPTION", name, reason="ROUTE_MISMATCH")
            return "EXCEPTION:ROUTE_MISMATCH"
        claim = self.ledger.claim(mid, raw_sha, name)
        self.ledger.record_delivery(name, mid, raw_sha, claim if claim in ("DUPLICATE", "CONFLICT") else v.kind)
        if claim in ("DUPLICATE", "CONFLICT", "BUSY"):
            if claim == "CONFLICT":
                self.ledger.event("EXCEPTION", name, reason="CONFLICTING_CONTENT_FOR_MESSAGE_ID")
            return claim
        if crash_at == "after_claim":
            raise SimulatedCrash(mid)
        if claim == "POISONED":
            return self._respond(v.message, "HOLD", "Processing failed repeatedly; held for the operator.", [], name)
        found = self._canonical_existing(v.message)
        if found:   # a previous attempt wrote the response (or something occupies its name)
            return found
        if not v.ok:
            status = STATUS_FOR.get(v.kind, "ERROR")
            return self._respond(v.message, status, f"{v.kind}: " + "; ".join(v.reasons), [], name, crash_at)
        hits = screen_text(v.message["request"] + " " + v.message["subject"])
        if hits:
            return self._respond(v.message, "BLOCKED", "Request asks for an action outside READ_ONLY/REPORT; messages are data, not authorization.", [], name, crash_at)
        status, summary, findings, links = self._work(v.message)
        if crash_at == "after_work":
            raise SimulatedCrash(mid)
        return self._respond(v.message, status, summary, findings, name, crash_at, links)

    # ---------- work ----------
    def _work(self, msg):
        self.work_runs.append(msg["message_id"])
        if msg["type"] == "CONTEXT_TRANSFER":
            return self._context_ack(msg)
        topic = (re.search(r"TOPIC:([a-z0-9_-]+)", msg["request"]) or [None, None])[1]
        entry = self.knowledge.get(topic)
        if entry is None:
            return "HOLD", f"No authorized source for topic {topic!r} in this agent's reach; not answered.", [], []
        if entry.get("unavailable"):
            return "HOLD", f"Source {entry['unavailable']} is not accessible from this run (owned by another platform); no answer invented.", [], []
        facts = sorted(entry["facts"], key=lambda f: (f["precedence"], f["as_of"]), reverse=True)
        best = facts[0]
        findings = []
        for f in facts:
            item = {"claim": f["claim"], "source": f["source"], "as_of": f["as_of"], "maturity": f["maturity"]}
            if f is not best and f["value"] != best["value"]:
                item["conflict_with"] = best["source"]
            findings.append(item)
        conflict = any("conflict_with" in x for x in findings)
        summary = f"{best['claim']} (per {best['source']}, highest precedence)" + ("; conflicting lower-precedence source reported" if conflict else "")
        return "COMPLETED", summary, findings, [f["source"] for f in facts]

    def _context_ack(self, msg):
        link = msg["source_links"][0] if msg["source_links"] else None
        reported = (re.search(r"sha256=([0-9a-f]{64})", msg["request"]) or [None, None])[1]
        recomputed = "0" * 64
        try:
            folder, fname = split_link(link)
            shared = folder == "continuation" and re.fullmatch(rf"{re.escape(msg['sender'])}-continuation-v[0-9][0-9.]*\.md", fname)
        except (ValueError, TypeError):
            shared = False
        if not shared:
            # only the requester's own published continuation documents may be read for a transfer;
            # anything else (another agent's sources, other folders, traversal) is refused unread
            verdict = "NOT_SHARED"
        else:
            try:
                recomputed = hashlib.sha256(self.t.read_link(link)).hexdigest()
                verdict = "VERIFIED" if recomputed == reported else "MISMATCH"
            except (FileNotFoundError, ValueError, PermissionError):
                verdict = "UNREADABLE"
        ack = {"schema_version": "1.0", "ack_id": msg["message_id"].replace("MB-", "ACK-", 1), "in_reply_to": msg["message_id"],
               "created_at": self.clock.iso(), "responder": self.name, "recipient": msg["sender"], "document": link or "bus://continuation/missing",
               "sha256_reported": reported or "0" * 64, "sha256_recomputed": recomputed, "verdict": verdict, "restores_hidden_state": False}
        name = f"{self.name}__ACK_{msg['message_id']}.json"   # one canonical ACK per request
        if not self.t.exists("acks", name):
            self.t.put("acks", name, json.dumps(ack, indent=1).encode())
        status = "COMPLETED" if verdict == "VERIFIED" else "HOLD"
        return status, f"Continuation document {verdict.lower()}; only its written content is known to this session.", [], [link] if link else []

    # ---------- responses ----------
    def _canonical_name(self, mid):
        """The one response name for this message: fixed by the first claim time in the ledger, so a
        restarted session computes the same name and needs no folder listing (listings can lag)."""
        ts = self.ledger.first_claim(mid).replace("-", "").replace(":", "")
        return f"{ts}__{self.name}__RESPONSE_TO_{mid}.json"

    def _expected_header(self, msg):
        """The fields a response to `msg` must carry; used both to write and to recognise our own response."""
        mid = msg["message_id"]
        return {"response_id": mid.replace("MB-", "MBR-", 1),
                "thread_id": msg["thread_id"] if isinstance(msg.get("thread_id"), str) and msg["thread_id"].startswith("THREAD-") else "THREAD-UNKNOWN",
                "in_reply_to": mid, "created_at": self.ledger.first_claim(mid), "responder": self.name,
                "recipient": msg["sender"] if msg.get("sender") in ("alpha", "bravo", "charlie", "delta", "owner") else "owner"}

    def _canonical_existing(self, msg):
        """If the canonical response file exists, trust it only if it is exactly the response this agent
        would have written to this request: bounded size, schema-valid, valid calendar date, and every
        correlation field (id, thread, request id, first-claim time, responder, recipient) plus the file
        name equal to what the request and the ledger dictate."""
        mid = msg["message_id"]
        name = self._canonical_name(mid)
        if not self.t.exists("responses", name):
            return None
        ok = False
        try:
            if self.t.size("responses", name) <= envelope.MAX_BYTES:
                resp = json.loads(self.t.read("responses", name).decode("utf-8"))
                if isinstance(resp, dict) and not validate(resp, load("response.v1")):
                    clk.parse(resp["created_at"])   # schema pattern does not reject 2030-02-30
                    exp = self._expected_header(msg)
                    ok = all(resp.get(k) == v for k, v in exp.items()) and envelope.response_name(resp) == name
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            ok = False
        if ok:
            self.ledger.complete(mid, "RECOVERED", name)
            return "RECOVERED"
        # something else occupies the canonical name: never overwrite, never write a second response
        self.ledger.hold(mid, "INVALID_PREEXISTING_RESPONSE")
        self.ledger.event("EXCEPTION", name, reason="INVALID_PREEXISTING_RESPONSE")
        return "EXCEPTION:INVALID_PREEXISTING_RESPONSE"

    def _respond(self, msg, status, summary, findings, file_name, crash_at=None, links=None):
        mid = msg["message_id"]
        found = self._canonical_existing(msg)
        if found:
            return found
        h = self._expected_header(msg)
        resp = {"schema_version": "1.0", "response_id": h["response_id"], "thread_id": h["thread_id"],
                "in_reply_to": mid, "created_at": h["created_at"], "responder": self.name, "recipient": h["recipient"],
                "status": status, "summary": summary[:1000], "findings": findings, "source_links": links or [],
                "follow_up_action": "None" if status == "COMPLETED" else "Operator review" if status in ("HOLD", "ERROR") else "None; no action taken",
                "external_actions_taken": False}
        name = self._canonical_name(mid)
        assert name == envelope.response_name(resp)
        self.t.put("responses", name, json.dumps(resp, indent=1).encode())
        if crash_at == "after_response":
            raise SimulatedCrash(mid)
        self.ledger.complete(mid, status, name)
        return status
