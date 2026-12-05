"""Read-only bus health report, modelled on the operator's live monitor (described, not copied).

It lists every request and response, correlates them by in_reply_to, and reports what needs a person:
overdue requests, expired unanswered requests, misnamed or unparseable files, orphan responses,
more than one response per request, and responses from someone other than the addressee.
It never moves, edits or deletes a file; `transport.snapshot()` before and after proves that.
It also never answers anything: observing a file is not processing it.
"""
import json
from datetime import timedelta

from . import clock as clk
from . import envelope

INBOXES = ("inbox/alpha", "inbox/bravo", "inbox/charlie", "inbox/delta")


def health(transport, clock, reminders_sent=None) -> dict:
    now = clock.now()
    reminders_sent = reminders_sent or {}
    requests, exceptions = {}, []
    for folder in INBOXES:
        for name in transport.list(folder):
            try:
                v = envelope.check_request(transport, folder, name, now)
            except Exception as e:   # a file the checks cannot handle is reported, never fatal
                exceptions.append({"folder": folder, "file": name, "reason": "CHECK_ERROR", "error": type(e).__name__})
                continue
            if v.kind in ("VALID", "EXPIRED"):
                requests[v.message_id] = {"folder": folder, "file": name, "msg": v.message, "expired": v.kind == "EXPIRED"}
            else:
                exceptions.append({"folder": folder, "file": name, "reason": v.kind, "message_id": v.message_id})
    by_request, orphans, responses = {}, [], 0
    for name in transport.list("responses"):
        try:
            v = envelope.check_response(transport, name)
        except Exception as e:
            exceptions.append({"folder": "responses", "file": name, "reason": "CHECK_ERROR", "error": type(e).__name__})
            continue
        if not v.ok:
            exceptions.append({"folder": "responses", "file": name, "reason": f"RESPONSE_{v.kind}"})
            continue
        responses += 1
        r = v.message
        req = requests.get(r["in_reply_to"])
        if req is None:
            orphans.append({"file": name, "in_reply_to": r["in_reply_to"]})
            continue
        by_request.setdefault(r["in_reply_to"], []).append(r)
    overdue, expired_unanswered, multi, unverified, thread_mismatch = [], [], [], [], []
    for mid, req in sorted(requests.items()):
        got = by_request.get(mid, [])
        if len(got) > 1:
            multi.append({"message_id": mid, "responses": len(got)})
        for r in got:
            if r["responder"] != req["msg"]["recipient"]:
                unverified.append({"message_id": mid, "responder": r["responder"], "addressee": req["msg"]["recipient"]})
            if r["thread_id"] != req["msg"]["thread_id"]:
                thread_mismatch.append({"message_id": mid})
        if not got:
            age_h = (now - clk.parse(req["msg"]["created_at"])) / timedelta(hours=1)
            if req["expired"]:
                expired_unanswered.append({"message_id": mid, "recipient": req["msg"]["recipient"]})
            elif age_h >= 4:
                n = reminders_sent.get(mid, 0) + 1
                overdue.append({"message_id": mid, "recipient": req["msg"]["recipient"], "age_h": round(age_h, 1),
                                "band": "24h" if age_h >= 24 else "4h", "suggested_action_id": f"MB-RMD-{mid}-{n}"})
    return {"schema": "bus_health 1.0 (reference)", "generated_at": clk.fmt(now),
            "counts": {"requests": len(requests), "responses": responses, "exceptions": len(exceptions),
                       "overdue_4h": sum(1 for o in overdue if o["band"] == "4h"), "overdue_24h": sum(1 for o in overdue if o["band"] == "24h"),
                       "expired_unanswered": len(expired_unanswered), "orphan_responses": len(orphans), "multi_response": len(multi),
                       "unverified_responder": len(unverified), "thread_mismatch": len(thread_mismatch)},
            "overdue": overdue, "expired_unanswered": expired_unanswered, "exceptions": exceptions, "orphan_responses": orphans,
            "multi_response": multi, "unverified_responder": unverified, "thread_mismatch": thread_mismatch,
            "notes": ["read-only: originals are never moved or deleted", "observing a file is not processing it",
                      "suggested_action_id is a proposal for a person or an agent session, not an automatic resend"]}


def correlate(transport, message_id: str, responder: str = None):
    """Requester-side lookup of the response to my message. Pass `responder` (the addressee) to ignore
    answers from anyone else; without it the first valid response by file-name order is returned."""
    for name in transport.list("responses"):
        v = envelope.check_response(transport, name)
        if v.ok and v.message["in_reply_to"] == message_id and (responder is None or v.message["responder"] == responder):
            return v.message
    return None


def dump(report) -> str:
    return json.dumps(report, indent=1, sort_keys=True)
