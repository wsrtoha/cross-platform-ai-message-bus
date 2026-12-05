# Live monitor and reference monitor

The live monitor is a self-hosted n8n workflow; its sanitized export is published in repository 01 (governed-ai-automation-platform, `workflows/monitoring-recovery/`). This page compares what it does with what the reference here does. The live column comes from the workflow definition, not from execution logs.

| Aspect | Live monitor (n8n) | Reference (`busref/`) |
|---|---|---|
| What it reads | File metadata only (names, ids, times); contents never downloaded | File names and contents |
| Schedule | Scan every 15 minutes; health report hourly in daytime and on manual runs | On demand (`monitor.health`) |
| Scan scope | Whole folders every run, paginated | Whole local folders |
| Ledger | PostgreSQL, first sighting only, insert-if-absent on a key per request id, per exception file and per response file | Agents: SQLite per agent with claims and outcomes. Monitor: stateless recomputation |
| Validation | File-name pattern, recipient vs folder, quarantine, legacy pattern | Size, parse, authority fields, schema, file name vs content, route, time |
| Expiry | Not checked; fixed overdue bands (4 h, 24 h) | `expires_at` enforced; overdue and expired-unanswered reported separately |
| Same message id reused with different content | Second file silently ignored (key collision) | CONFLICT, reported as an exception (Demo B-3) |
| Renames, moves, deletions after first sighting | Not reflected | Recomputed on every report |
| Responses | Grouped by in_reply_to; multi-response flagged | Same, plus responder must equal the addressee (Demo A-5) |
| Actions | None: never moves, answers, resends or notifies. Archive step is dry-run; notification step disabled pending its test | None |
| Retired agents | Hard-coded exclusion | Not modelled |

**What the comparison shows.** The live design is deliberately cheap and safe: metadata only, read-only, idempotent. Its blind spots (no body or expiry checks, first-sighting ledger, silent id reuse) are the reason the reference moves validation into each agent's read path and gives each agent its own ledger. These are design proposals tested here, not changes made to the live system.
