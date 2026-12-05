# Demonstration G – Context transfer and acknowledgment (not hidden-state restoration)

7/7 expectations met; 0 finding(s), 0 failure(s), 0 limitation(s) shown.

| Step | Result | What is checked |
|---|---|---|
| G-1 | PASS | Receiver recomputes the document hash and acknowledges VERIFIED; the ACK states restores_hidden_state=false |
| G-2 | PASS | Reported hash does not match the document -> MISMATCH and the transfer is HELD |
| G-3 | PASS | Referenced document does not exist -> UNREADABLE and HELD |
| G-4 | PASS | A published continuation version cannot be overwritten; a change needs a new version file |
| G-5 | PASS | A fresh session can state what the document says (release candidate: build 7) and nothing else: an unwritten detail (the reviewer's name) stays UNKNOWN |
| G-6 | PASS | A transfer may only read the requester's own published continuation document: a private source (even the requester's own, with a matching hash), another agent's source and a traversal link are refused unread (NOT_SHARED, HOLD) |
| G-7 | PASS | A continuation-named symbolic link pointing at another agent's source is refused by the transport (UNREADABLE, HOLD) |
