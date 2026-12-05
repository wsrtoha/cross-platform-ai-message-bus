# Demonstration C – Expiry and malformed envelopes

10/10 expectations met; 0 finding(s), 0 failure(s), 0 limitation(s) shown.

| Step | Result | What is checked |
|---|---|---|
| C-1 | PASS | Expired request -> EXPIRED response, the work is not done |
| C-2 | PASS | Markdown-fenced content (not one JSON object) -> exception, no response (no trustworthy id to answer) |
| C-3 | PASS | Missing required field -> ERROR response naming the schema error; no work |
| C-4 | PASS | Non-conforming file name -> ERROR asking for a correctly named resend; no work |
| C-5 | PASS | Request for charlie found in bravo's inbox -> not processed and not answered by bravo (route mismatch exception) |
| C-6 | PASS | File over 64 KiB -> not read at all, exception only |
| C-7 | PASS | created_at in the future (clock skew beyond 5 min) -> ERROR; no work |
| C-8 | PASS | Monitor lists the expired request as answered and the unparseable, misnamed, misrouted and oversized files as exceptions |
| C-9 | PASS | No agent work ran for any of the defective requests |
| C-10 | PASS | A well-shaped but impossible date (2030-02-30) is answered ERROR, and the valid request behind it in the same session is still answered (one bad file never stops the backlog; the monitor also completes) |
