"""Envelope checks applied before any content is acted on: size, parse, schema, file name, route, expiry.

Order matters: cheap and structural checks first, and nothing in the message body is interpreted
until the envelope is known to be well formed and correctly routed.
"""
import json
import re
from dataclasses import dataclass, field
from datetime import timedelta

from . import clock as clk
from .schema import load, validate
from .transport import MAX_BYTES

REQ_NAME = re.compile(r"^(\d{8}T\d{6}Z)__([a-z]+)__TO_([a-z]+)__(MB-[0-9]{8}-[A-Z0-9-]{1,40})\.json$")
RESP_NAME = re.compile(r"^(\d{8}T\d{6}Z)__([a-z]+)__RESPONSE_TO_(MB-[0-9]{8}-[A-Z0-9-]{1,40})\.json$")
MAX_LIFETIME = timedelta(days=14)
CLOCK_SKEW = timedelta(minutes=5)
ESCALATION_FIELDS = ("allowed_actions", "external_actions_authorized")


@dataclass
class Verdict:
    ok: bool
    kind: str                      # VALID, EXPIRED, ESCALATION, MALFORMED, MISNAMED, ROUTE_MISMATCH, OVERSIZED, UNPARSEABLE
    reasons: list = field(default_factory=list)
    message: dict = None           # parsed object when it could be parsed

    @property
    def message_id(self):
        m = self.message
        return m.get("message_id") if isinstance(m, dict) and isinstance(m.get("message_id"), str) else None


def request_name(msg: dict) -> str:
    ts = msg["created_at"].replace("-", "").replace(":", "")
    return f"{ts}__{msg['sender']}__TO_{msg['recipient']}__{msg['message_id']}.json"


def response_name(resp: dict) -> str:
    ts = resp["created_at"].replace("-", "").replace(":", "")
    return f"{ts}__{resp['responder']}__RESPONSE_TO_{resp['in_reply_to']}.json"


def check_request(transport, folder: str, name: str, now) -> Verdict:
    if transport.size(folder, name) > MAX_BYTES:
        return Verdict(False, "OVERSIZED", [f"larger than {MAX_BYTES} bytes; not read"])
    raw = transport.read(folder, name)
    try:
        msg = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        return Verdict(False, "UNPARSEABLE", [f"not one UTF-8 JSON object: {type(e).__name__}"])
    if not isinstance(msg, dict):
        return Verdict(False, "UNPARSEABLE", ["top level is not an object"], None)
    # Escalation is judged on the fields themselves, before the generic schema result, so that an attempt
    # to widen authority is reported as such and never as a mere formatting error.
    aa = msg.get("allowed_actions")
    widened = [a for a in aa if a not in ("READ_ONLY", "REPORT")] if isinstance(aa, list) else []
    if msg.get("external_actions_authorized", False) is not False or widened:
        return Verdict(False, "ESCALATION", ["envelope asks for authority beyond READ_ONLY/REPORT: "
                                             + ", ".join(map(str, widened or ["external_actions_authorized"]))], msg)
    errs = validate(msg, load("request.v1"))
    if errs:
        return Verdict(False, "MALFORMED", errs[:5], msg)
    m = REQ_NAME.match(name)
    if not m or name != request_name(msg):
        return Verdict(False, "MISNAMED", [f"file name does not follow <created_at>__<sender>__TO_<recipient>__<message_id>.json"], msg)
    if folder != f"inbox/{msg['recipient']}":
        return Verdict(False, "ROUTE_MISMATCH", [f"addressed to {msg['recipient']} but found in {folder}"], msg)
    try:
        created, expires = clk.parse(msg["created_at"]), clk.parse(msg["expires_at"])
    except ValueError as e:   # well-shaped but impossible dates, e.g. 2030-02-30
        return Verdict(False, "MALFORMED", [f"invalid calendar date: {e}"], msg)
    if created > now + CLOCK_SKEW:
        return Verdict(False, "MALFORMED", ["created_at is in the future"], msg)
    if expires <= created or expires - created > MAX_LIFETIME:
        return Verdict(False, "MALFORMED", ["expires_at must be after created_at and within 14 days"], msg)
    if now >= expires:
        return Verdict(False, "EXPIRED", [f"expired at {msg['expires_at']}"], msg)
    return Verdict(True, "VALID", [], msg)


def check_response(transport, name: str) -> Verdict:
    if transport.size("responses", name) > MAX_BYTES:
        return Verdict(False, "OVERSIZED", ["not read"])
    try:
        resp = json.loads(transport.read("responses", name).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return Verdict(False, "UNPARSEABLE", ["not one UTF-8 JSON object"])
    errs = validate(resp, load("response.v1")) if isinstance(resp, dict) else ["not an object"]
    if errs:
        return Verdict(False, "MALFORMED", errs[:5], resp if isinstance(resp, dict) else None)
    if not RESP_NAME.match(name) or name != response_name(resp):
        return Verdict(False, "MISNAMED", ["file name does not follow <created_at>__<responder>__RESPONSE_TO_<message_id>.json"], resp)
    return Verdict(True, "VALID", [], resp)
