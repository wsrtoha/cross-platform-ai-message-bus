# Failure and recovery

| Failure | Behaviour | Demo |
|---|---|---|
| Same message delivered twice (sender retry) | Ledger: DUPLICATE; no work, no second response | B-1, B-2 |
| Same id, different content | Ledger: CONFLICT; not processed; exception for the operator | B-3 |
| Crash after the response file is written | Restart finds its own response, records it (RECOVERED), no re-work | B-4 |
| Crash after the work, before the response | Lease expires (10 min), message reclaimed, work re-runs once, one response | B-5, B-6 |
| Two sessions of one agent at the same time | Second session sees BUSY while the lease is valid | B-5 |
| Message that crashes every time | POISONED after 3 attempts; one HOLD response | B-7 |
| Crash after the response while the listing still hides it | The canonical response name comes from the ledger's first-claim time; the restart checks that exact name directly, validates the file and records it | B-8 |
| Something else occupies the canonical response name | Not trusted, not overwritten; message held for the operator; no second response | B-9 |
| A schema-valid look-alike occupies the canonical name | Accepted only if every correlation field equals what this agent would have written; otherwise held, not overwritten | B-10 |
| One malformed file in a backlog (impossible date, unreadable link) | Answered ERROR or reported as an exception; the session continues with the next file; the monitor completes its report | C-10 |
| Executor crash after recording the approval | Approval spent; outcome INDETERMINATE until a person reconciles; never retried automatically | H-9, H-10 |
| File not yet visible in a listing | Picked up by the next session | F-1 |
| Agent not run for a day | Monitor: overdue 4 h / 24 h bands with suggested reminder ids; expired requests answered EXPIRED when the agent returns | F-2 to F-5 |
| Continuation document missing or altered | Acknowledgment UNREADABLE or MISMATCH; transfer HELD | G-2, G-3 |
| Ledger database lost | Not handled here: an agent would treat messages as new; the one-response rule is still protected by the search for an existing response before writing | – |
