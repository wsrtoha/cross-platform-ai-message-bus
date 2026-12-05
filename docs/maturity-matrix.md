# Maturity matrix

Labels: **LIVE** in regular use and observed; **PARTIAL** in use with known gaps; **PROTOTYPE** implemented and tested only here; **DESIGNED** written down, not implemented; **UNKNOWN** not evidenced to the author of this repository at the time of writing.

"Live" always refers to the operator's own personal setup (one person, several commercial AI assistants), never to a commercial or multi-user deployment. Nothing in the live column was executed by this repository.

| Component | Live system | This repository | Evidence basis |
|---|---|---|---|
| Append-only JSON files in per-recipient inboxes on a shared cloud drive | LIVE (since November 2026) | PROTOTYPE: local folder store, `O_EXCL` writes | Live: folders, files and written rules inspected read-only. Here: tests, Demos A–H |
| Request/response envelope, schema 1.0 | LIVE as written templates; PARTIAL as practice (non-conforming file names and orphan responses occur). The live monitor validates file names only, not the JSON body or expiry | PROTOTYPE: full envelope enforced on read | Live: templates, monitor workflow and output. Here: `contracts/`, Demo C |
| Read-only health monitor (overdue, misnamed, orphan, multi-response, suggested reminder ids) | LIVE: self-hosted n8n, metadata-only scan every 15 min, PostgreSQL first-sighting ledger, health report hourly in daytime; runtime history not held by the author | PROTOTYPE reference monitor | Live: sanitized workflow export (published in repository 01 under workflows/monitoring-recovery/) and report inspected read-only. Here: Demos A, C, F |
| Durable per-message deduplication | Monitor level LIVE (insert-if-absent on the message id; repeated polls are idempotent). Agent level DESIGNED (rule: do not execute twice); a per-agent ledger is UNKNOWN | PROTOTYPE: per-agent SQLite ledger, claims, leases, poison handling | Live: monitor workflow. Here: Demo B, ledger tests |
| Agent activation | PARTIAL: only within each assistant's own sessions or scheduled runs; overdue requests accumulate when an assistant is not run | Modelled (`run_session`) | Live: monitor overdue lists. Here: Demos A-2, F |
| Expiry handling | DESIGNED as a rule (EXPIRED status); not checked by the live monitor (it uses fixed 4 h / 24 h overdue bands); practice depends on each agent | PROTOTYPE | Live: monitor workflow. Here: Demos C, F |
| Escalation and prompt-injection handling | LIVE as policy (messages are data; no external action because of a message) | PROTOTYPE: field checks, text screen, capability separation | Demo D |
| Evidence precedence and HOLD on missing access | LIVE as written rules | PROTOTYPE | Demo E |
| Context transfer with hash-verified acknowledgment | LIVE in the operator's portfolio coordination (both directions, December 2026) | PROTOTYPE | Demo G |
| Executor requiring owner approval bound to the proposal hash | UNKNOWN for this bus (no executor is connected to it) | PROTOTYPE | Demo H |
| Owner notifications of new messages | DESIGNED: a notification step with send-then-mark deduplication exists in the monitor but is disabled until its acceptance test passes; no other sender evidenced | Not implemented | Live: monitor workflow |
| Archive and quarantine moves | DESIGNED: the monitor's archive step runs in dry-run only (records what it would move, moves nothing) | Not implemented, by design | Live: monitor workflow |
| Message authentication (signatures) | Not implemented | Not implemented; names are labels (Demo A-6) | – |
