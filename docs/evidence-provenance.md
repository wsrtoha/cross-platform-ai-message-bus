# Evidence and provenance

**What was inspected (read-only) to write the live column of the maturity matrix:** the operator's written bus rules, activation schedule, knowledge-exchange rules and source registry; the request and response templates; folder structure; and one health report from the live monitor. Identifiers, folder links, message content, counts and file names from those sources are **not** included here. A private manifest, kept outside this repository, maps each live-column statement to its source document, date and access method.

**What was executed:** only this repository's code, locally, with deterministic clocks and the network disabled (every demonstration records socket attempts; the count is 0).

**Provenance inside the protocol:** every response finding carries `source`, `as_of` and `maturity`; conflicting sources are kept with `conflict_with` (Demo E). Agent replies are secondary evidence; the original source wins.

**Live monitor internals** were confirmed from the sanitized workflow export of the monitor (the same workflow is published in repository 01, governed-ai-automation-platform, under workflows/monitoring-recovery/) and the production evidence owner's description, as of 2026-12-04. **Gaps:** execution history and live counts are not held by the author and are not claimed; agent-side deduplication in the live system is UNKNOWN.
