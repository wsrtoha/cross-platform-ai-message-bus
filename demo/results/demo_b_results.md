# Demonstration B – Duplicate delivery and crash/retry

10/10 expectations met; 0 finding(s), 0 failure(s), 1 limitation(s) shown.

| Step | Result | What is checked |
|---|---|---|
| B-1 | PASS | Same message id re-delivered under a new file name -> recognised as DUPLICATE: no second run of the work, no second response |
| B-2 | PASS | Re-reading the inbox in a later session is a no-op (the ledger survives sessions) |
| B-3 | PASS | Same id with different content -> CONFLICT: not processed, recorded as an exception for the operator |
| B-4 | PASS | Crash after the response file was written: the restarted session finds the response, records it, and does not run the work again |
| B-5 | PASS | While the dead session's lease is valid a second session does not touch the message (BUSY); after it expires the message is reclaimed |
| B-6 | LIMITATION | LIMITATION (at-least-once work, at most one canonical response): a crash between doing the work and writing the response runs the work twice; safe only because agent work is read-only – anything with an effect goes through the executor (Demo H) |
| B-7 | PASS | A message that crashes every attempt is POISONED after 3 attempts and answered HOLD once, instead of looping forever |
| B-8 | PASS | Crash after writing the response while the folder listing still hides it: the restart derives the same canonical name from the ledger, finds the file directly, and writes no second response |
| B-9 | PASS | An invalid file at the canonical response name is not trusted and not overwritten: the message is held for the operator, with no second response |
| B-10 | PASS | A schema-valid look-alike at the canonical name (right request id and responder, wrong response id, thread, recipient and an impossible date) is not accepted as our response: held, not overwritten |
