# Contracts (schema 1.0)

| Contract | File | Notes |
|---|---|---|
| Request | [contracts/request.v1.schema.json](../contracts/request.v1.schema.json) | Field set mirrors the live request template. `allowed_actions` ⊆ {READ_ONLY, REPORT}; `external_actions_authorized` must be `false`; `source_links` must be `bus://` links. |
| Response | [contracts/response.v1.schema.json](../contracts/response.v1.schema.json) | Field set mirrors the live response template; each finding carries `source`, `as_of`, `maturity` and optional `conflict_with`. |
| Context acknowledgment | [contracts/context_ack.v1.schema.json](../contracts/context_ack.v1.schema.json) | Added for this reference: reported and recomputed SHA-256, verdict (VERIFIED, MISMATCH, UNREADABLE, NOT_SHARED), and `restores_hidden_state: false` as a constant. One canonical acknowledgment file per request: `<responder>__ACK_<message_id>.json`. |

**File names.** Request: `<created_at>__<sender>__TO_<recipient>__<message_id>.json`. Response: `<created_at>__<responder>__RESPONSE_TO_<message_id>.json`, where the response's `created_at` is the first-claim time recorded in the responder's ledger, so the name is canonical and computable after a restart. The name must match the content; a mismatch is MISNAMED.

**Statuses.** COMPLETED, HOLD (cannot answer from authorized sources; names the blocker), BLOCKED (asks for authority beyond READ_ONLY/REPORT), ERROR (malformed or misnamed; resend), DUPLICATE (reserved: a repeated delivery is recorded in the ledger and not answered again; see limitation 4), EXPIRED.

**Versioning.** A breaking change gets a new `schema_version` and new schema files (`*.v2.schema.json`); readers reject versions they do not know. The validator (`busref/schema.py`) implements only the keywords these contracts use and raises on anything else, so a schema change cannot silently weaken validation.
