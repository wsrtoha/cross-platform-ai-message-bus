# Architecture

Diagrams: [bus architecture](../architecture/bus-architecture.mmd), [trust boundaries](../architecture/trust-boundaries.mmd), [message lifecycle](../architecture/message-lifecycle.mmd).

| Module | Responsibility |
|---|---|
| `busref/transport.py` | Append-only folder store: write once, list (with modelled lag), read; no move or delete API; refuses symbolic links and traversal. `AgentView`: the route-scoped handle each agent gets |
| `busref/schema.py` | Minimal JSON Schema subset validator; raises on unsupported keywords |
| `busref/envelope.py` | Ordered envelope gates and file-name conventions |
| `busref/ledger.py` | SQLite ledger per agent: deliveries, claims with leases, outcomes, event log |
| `busref/agent.py` | One agent session: gates, claim, screen, read-only work, one response or acknowledgment |
| `busref/authority.py` | Text screen; owner approval channel; executor with hash-bound, signed, single-use approvals and at-most-once effects (STARTED/DONE journal) |
| `busref/monitor.py` | Read-only health report and requester-side correlation |
| `busref/client.py` | Building and placing requests; publishing continuation documents |

**Why files and not an API:** the assistants run on different vendors' consumer products, none of which can call another. A shared folder is the one thing all of them can read and write. The cost is that delivery does not mean activation, and that sender names cannot be authenticated; both are made explicit instead of hidden.
