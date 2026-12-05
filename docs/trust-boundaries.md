# Trust boundaries

Everything read from the bus is untrusted: the file name, every envelope field, the sender label, the request text and any link. See [architecture/trust-boundaries.mmd](../architecture/trust-boundaries.mmd).

Gates, in order, before the request text is used: size limit (64 KiB, not read beyond) → one UTF-8 JSON object → authority fields (only READ_ONLY/REPORT, `external_actions_authorized: false`; violations are reported as escalation, not as formatting errors) → schema 1.0 without extra fields → file name matches content → found in the addressee's inbox → `created_at` within skew, lifetime ≤ 14 days, not expired → ledger claim → text screen.

**What an agent can do** is enforced by the only handle it receives (`AgentView`): read its own inbox, its own sources, shared continuation documents, responses and acknowledgments; create responses and acknowledgments. **What it cannot do:** read another agent's inbox or sources, write anywhere else, move, edit or delete files, follow symbolic links, or execute anything.

`AgentView` is a cooperative reference API that states and tests these capabilities; it is not a sandbox (known limitation 14).

**Context transfer** reads only the requester's own published continuation document (`bus://continuation/<sender>-continuation-v<N>.md`). Any other link, including the requester's own private sources, another agent's sources and traversal attempts, is refused unread with verdict NOT_SHARED (Demo G-6); a continuation-named symbolic link is refused by the transport (Demo G-7).

**Execution authority** lives outside the bus. The executor accepts an approval only if it comes from the owner's approval channel, carries a valid HMAC of the owner key, names the SHA-256 of the exact proposal, is unexpired and has not been used. An "approval" written to the bus is ignored because of where it came from (Demo H-3).

**Monitor:** reads and reports; proven read-only by hashing the whole folder before and after (Demo A-5).
