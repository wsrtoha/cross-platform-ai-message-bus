"""Requester side: build and place a request, publish a continuation document."""
import hashlib
import json
from datetime import timedelta

from . import clock as clk
from .envelope import request_name


def make_request(clock, sender, recipient, seq, request, subject=None, thread=None, ttl_hours=24, type_="RESEARCH_REQUEST", links=None):
    day = clock.iso()[:10].replace("-", "")
    mid = f"MB-{day}-{sender.upper()}-{seq:04d}"
    return {"schema_version": "1.0", "message_id": mid, "thread_id": thread or f"THREAD-{sender.upper()}-{seq:04d}", "in_reply_to": None,
            "created_at": clock.iso(), "expires_at": clk.fmt(clock.now() + timedelta(hours=ttl_hours)), "sender": sender, "recipient": recipient,
            "type": type_, "priority": "NORMAL", "subject": subject or f"KNOWLEDGE REQUEST: {request[:60]}", "request": request,
            "job_context": None, "source_links": links or [], "allowed_actions": ["READ_ONLY", "REPORT"], "external_actions_authorized": False}


def send(transport, msg, delay_minutes=0, name=None) -> str:
    data = json.dumps(msg, indent=1).encode("utf-8")
    fname = name or request_name(msg)
    transport.put(f"inbox/{msg['recipient']}", fname, data, delay_minutes=delay_minutes)
    return fname


def publish_continuation(transport, agent, version, text) -> tuple:
    name = f"{agent}-continuation-v{version}.md"
    data = text.encode("utf-8")
    transport.put("continuation", name, data)
    return f"bus://continuation/{name}", hashlib.sha256(data).hexdigest()
