# Review history

## v0.1.x → v0.2.0: independent review by a second AI provider

Version 0.1.0 passed its own 26 unit tests and 55 demonstration expectations. The reviewer reran those, then added adversarial cases of its own. Two of them were defects:

| # | Defect (reproduced on v0.1.2) | Cause | Fix in v0.2.0 | Evidence |
|---|---|---|---|---|
| 1 | A request with `expires_at: 2030-02-30T08:00:00Z` raised `ValueError: day is out of range for month` and aborted the agent's whole session; the rest of the backlog was not processed | The schema pattern accepts any digits; the date parser rejects impossible dates, and nothing caught it | Impossible dates are a MALFORMED verdict (ERROR response); every file is processed in isolation, so one failure becomes an exception record and the session continues; the monitor does the same per file | Unit tests `test_invalid_calendar_dates_*`, `test_monitor_survives_*`; Demo C-10 |
| 2 | A CONTEXT_TRANSFER whose link pointed at `bus://sources/alpha/private.md`, with a matching hash, made the receiver read that file and acknowledge it VERIFIED | Agents held the raw store; any `bus://` link was readable | Agents get only `AgentView`, a route-scoped handle; transfers read only the requester's own `continuation` documents (NOT_SHARED otherwise); the transport refuses symbolic links and traversal | Unit tests `test_context_transfer_*`, `test_agent_view_scopes`; Demos G-6, G-7 |

Other review points addressed in the same version:

- **Recovery identity.** A restarted session used to look for its earlier response by listing the folder and trusting a file-name suffix. Listings can lag, and a suffix proves nothing about content. Now the response name is canonical (first-claim time from the ledger), checked by exact name, and validated before it is trusted; an invalid file at that name holds the message instead of producing a second response (Demos B-8, B-9).
- **Executor crash window.** Stated as at-most-once with an INDETERMINATE state for crashes between recording an approval and recording completion; tested at both crash points (Demos H-9, H-10).
- **CI supply chain.** Actions pinned to full commit SHAs (verified against the release tags).
- **Privacy list.** The hashed personal-term list was removed from the public package; it runs privately.
- **Duplicate policy.** Kept as one canonical response plus a ledger event; documented as a deviation of this reference from the live protocol, which is unchanged.

## v0.2.0 → v0.2.1: second review round

The reviewer accepted the v0.2.0 fixes and reproduced one new defect in crash recovery: a schema-valid file at the canonical response name with the right request id and responder, but a wrong response id, thread, recipient and an impossible date (`2030-02-30`), was accepted as RECOVERED. Reproduced on v0.2.0; fixed in v0.2.1: the agent recognises a pre-existing response only if it is exactly what it would have written to that request (response id, thread, request id, first-claim time, responder, recipient, file name), within the size limit, with a real calendar date. Ten regression tests cover the positive case, the reviewer's scenario and each mismatch on its own; Demo B-10 shows it. The same round asked to state two limits plainly: `AgentView` is a cooperative reference API, not a sandbox, and one canonical response is not guaranteed delivery (known limitations 14 and 15).

The reviews were second-provider reviews, not independent human audits.
