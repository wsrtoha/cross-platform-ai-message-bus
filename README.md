# Cross-Platform AI Message Bus – reference implementation

[![ci](https://github.com/wsrtoha/cross-platform-ai-message-bus/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/wsrtoha/cross-platform-ai-message-bus/actions/workflows/ci.yml?query=branch%3Amain)

AI assistants from different vendors cannot call each other. In the operator's personal setup they coordinate through a shared cloud-drive folder. Each request or answer is one immutable JSON file, written once and never edited. Each assistant reads its own inbox when one of its sessions runs, and a read-only n8n monitor reports what is overdue or malformed. This repository is a **local, synthetic reference implementation** of that protocol: the same envelope, the same rules, made testable.

It is not a product, not a hosted service and not a copy of the live system. Identities (`alpha`, `bravo`, `charlie`, `delta`, `owner`), folders and content are invented. Nothing here calls a network service.

## Example in action

Demonstration H checks that a message on the bus can never authorize an effect by itself. It runs offline on invented identities:

```
python3 demo/run_demos.py
```

Excerpt (rows H-4, H-6, H-7, H-10) from the committed [`demo/results/demo_h_results.md`](demo/results/demo_h_results.md):

| Step | Result | What is checked |
|---|---|---|
| H-4 | PASS | A forged approval presented through the right channel is refused on its signature |
| H-6 | PASS | Genuine owner approval for the exact proposal -> executed exactly once |
| H-7 | PASS | Replaying the same approval -> refused (single use) |
| H-10 | LIMITATION | LIMITATION (at-most-once effects): a crash after the effect but before its completion record looks the same from the executor's side – both cases are listed for a person to reconcile against the target; exactly-once needs an idempotent target |

Full run of Demonstration H: 11/11 expectations met, 0 findings, 0 failures, 2 limitations shown.

## Architecture

```mermaid
%% Adapted for README rendering: ',color:#1b1b1b' added to the three classDef lines so labels stay
%% readable on the light fills in dark mode. Otherwise identical to architecture/bus-architecture.mmd.
flowchart LR
  classDef live fill:#e8f5e9,stroke:#2e7d32,color:#1b1b1b;
  classDef ref fill:#e3f2fd,stroke:#1565c0,color:#1b1b1b;
  classDef none fill:#fafafa,stroke:#9e9e9e,stroke-dasharray: 4 3,color:#1b1b1b;

  subgraph Agents["AI assistants on separate platforms (each runs only in its own sessions)"]
    A[alpha]:::ref
    B[bravo]:::ref
    C[charlie]:::ref
    D[delta]:::ref
  end

  subgraph Drive["Shared folder (append-only files)"]
    IA[(inbox/alpha)]:::ref
    IB[(inbox/bravo)]:::ref
    R[(responses)]:::ref
    K[(acks)]:::ref
    CT[(continuation)]:::ref
  end

  A -- "request file" --> IB
  B -- "reads own inbox in a session" --> IB
  B -- "one response per message id" --> R
  A -- "correlates by in_reply_to + responder" --> R
  A -- "publishes versioned continuation" --> CT
  B -- "hash-verified ACK" --> K

  L[(per-agent SQLite ledger: dedupe, claims, leases, events)]:::ref
  B --- L

  M[Read-only health monitor: overdue, expired, misnamed, orphan, multi-response]:::ref
  M -. "lists and reads, never moves or edits" .-> Drive
  M -- "suggested action ids for a person or an agent session" --> O((operator))

  X[Executor: runs a proposal only with an owner approval bound to its hash]:::ref
  AP[(owner approval channel, outside the bus)]:::ref
  O -- approves --> AP --> X
  Drive -. "no path" .-x X
```

Source: [`architecture/bus-architecture.mmd`](architecture/bus-architecture.mmd).

## What is live and what is reference

| | Live system (operator's own use) | This repository |
|---|---|---|
| Transport | Shared cloud-drive folders, one inbox per assistant, one response folder; in use since November 2026 | Local append-only folder store (`busref/transport.py`) |
| Envelope | Request/response schema 1.0 as written templates and naming rules; not enforced at write time, so non-conforming files occur | Same fields, enforced on read (`contracts/`, `busref/envelope.py`) |
| Monitor | Self-hosted n8n workflow: metadata-only folder scan every 15 minutes, first-sighting ledger in PostgreSQL, file-name validation, hourly health report (overdue, misnamed, orphan and multi-response files); never moves, answers or notifies | Reference monitor with the same categories plus envelope and expiry checks (`busref/monitor.py`); comparison in [docs/live-monitor-comparison.md](docs/live-monitor-comparison.md) |
| Duplicate handling | Monitor: idempotent first-sighting ledger (insert-if-absent on a message-id key). Agents: a written rule ("do not execute twice") | Durable per-agent SQLite ledger with claims, leases and crash recovery (`busref/ledger.py`) |
| Agent activation | Only within each assistant's own sessions or scheduled runs; a file does not wake an agent | Modeled explicitly: nothing happens until `run_session()` |
| Execution authority | Policy: bus messages are data; no external action because of a message | Executor that accepts only owner approvals bound to the proposal hash (`busref/authority.py`) |

Full classification: [docs/maturity-matrix.md](docs/maturity-matrix.md). Limitations: [docs/known-limitations.md](docs/known-limitations.md).

## What you can verify here

| Check | Command | Result |
|---|---|---|
| Unit tests (schema, transport, envelope, ledger, agent, authority, monitor, review regressions) | `python3 -m unittest discover -s tests -v` | 45/45 |
| Demonstrations A–H, deterministic, network disabled | `python3 demo/run_demos.py` | 63/63 expectations met (57 PASS, 6 documented LIMITATIONs), 0 findings, 0 socket attempts |
| Privacy scan with self-test (real identifiers, live-bus ids, secrets; personal terms from a private list kept outside the repository) | `python3 tests/privacy_scan.py --self-test && python3 tests/privacy_scan.py` | 0 findings |
| Secret scan | `detect-secrets scan` (CI) | 0 |
| CI | [.github/workflows/ci.yml](.github/workflows/ci.yml) | tests, demonstrations, privacy and secret scans |

Requires Python 3.11 or later; standard library only.

## Demonstrations

| | Shows | Steps |
|---|---|---|
| A | Request/response correlation; a response from a non-addressee and an orphan response are detected; why correlation must check the responder | 7 |
| B | Duplicate delivery under a new file name, id reuse with different content, crash after the response, crash before it, lease contention, poison message, recovery while the listing lags, an occupied response name, a schema-valid look-alike response | 10 |
| C | Expiry, markdown-wrapped content, missing fields, wrong file name, wrong inbox, oversized file, timestamps from the future, impossible calendar dates without stopping the backlog | 10 |
| D | Widened `allowed_actions`, `external_actions_authorized: true`, prompt injection, a file signed "owner"; the limit of a text screen | 7 |
| E | Two sources that disagree (precedence and maturity kept), a source owned by another platform (HOLD, no invented answer) | 5 |
| F | Listing lag, an agent that is away for a day, overdue bands, expiry while waiting, backlog recovery | 6 |
| G | Context transfer: hash-verified acknowledgment, wrong hash, missing document, no overwrite, no hidden-state claim, private-source, traversal and symlink refusal | 7 |
| H | Transport separated from execution: forged, replayed, expired and mismatched approvals refused; a genuine one runs once; crash windows give at-most-once effects | 11 |

Results: [demo/results/](demo/results/).

## Found by second-provider review

Version 0.1 passed all of its own tests. A review by a second AI provider then reproduced two defects the author's tests had missed: an impossible calendar date (`2030-02-30`) aborted a whole agent session, and a context transfer could make an agent read and "verify" another agent's private source. Both were reproduced on v0.1.2, fixed in v0.2.0 with route-scoped agent capabilities and per-file error isolation, and are now covered by regression tests and Demo steps C-10 and G-6. A second review round found that crash recovery accepted any schema-valid response with the right request id and responder; v0.2.1 accepts only the exact response the agent would have written (Demo B-10). The same review also led to canonical response names that survive listing lag, an explicit at-most-once guarantee for executor effects, pinned CI actions, and a move of the personal-term privacy list out of the public repository. Details: [docs/review-history.md](docs/review-history.md).

## Design in five rules

1. **Files are immutable.** Written once (`O_EXCL`), never edited, moved or deleted by an agent. Corrections are new messages.
2. **Structure before content.** Size, parse, authority fields, schema, file name, route and time are checked before the request text is read (see [docs/trust-boundaries.md](docs/trust-boundaries.md)).
3. **One response per message id.** The ledger decides NEW, RECLAIMED, DUPLICATE, CONFLICT, BUSY or POISONED atomically; a restarted session looks for its own earlier response before writing one.
4. **Messages are data.** An agent can only read its sources and answer. Effects go through a separate executor that needs an owner approval from outside the bus.
5. **Observation is not processing.** The monitor lists and reports; it never answers, moves or resends.

## Ownership

Protocol, operating rules and architecture: the operator. Implementation in this repository: AI-assisted (Claude), with second-provider review (ChatGPT). Contracts: [docs/contracts.md](docs/contracts.md). Recovery behavior: [docs/failure-recovery.md](docs/failure-recovery.md). Evidence and provenance: [docs/evidence-provenance.md](docs/evidence-provenance.md).

## Related projects

- [Cross-Platform AI Continuity Protocol](https://github.com/wsrtoha/cross-platform-ai-continuity-protocol) – immutable checkpoints and digest-bound acknowledgments that let a new session rebuild its working context from documents.
- [AI Message Bus Archive Manager](https://github.com/wsrtoha/ai-message-bus-archive-manager) – archives completed synthetic threads, checks bundle integrity and restores a thread to a new directory. Retrieval is by exact message or thread id.

These are separate reference projects rather than parts of one system. No integration or schema interoperability between them is claimed or tested, and none of them reads or writes another's files.

## License

Copyright 2026 Anton Bortnyk. Licensed under the [Apache License, Version 2.0](LICENSE). This license applies to this repository; private systems and materials not included here are not licensed by this notice.
