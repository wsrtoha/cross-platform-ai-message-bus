# Demonstration A – Request/response correlation

7/7 expectations met; 0 finding(s), 0 failure(s), 1 limitation(s) shown.

| Step | Result | What is checked |
|---|---|---|
| A-1 | PASS | Request placed in the recipient's inbox under the conventional file name |
| A-2 | PASS | Before the recipient runs a session, there is no response: a file landing in an inbox does not activate the agent |
| A-3 | PASS | After bravo's session: exactly one response, correlated by in_reply_to, same thread, addressed back to the requester |
| A-4 | PASS | The answer carries its source, as-of date and maturity |
| A-5 | PASS | Monitor flags a second response from a non-addressee (unverified responder, multi-response) and an orphan response; it changes nothing |
| A-6 | LIMITATION | LIMITATION: names are labels, not authentication; a back-dated answer from a non-addressee sorts first, so a lookup by in_reply_to alone returns the wrong party |
| A-7 | PASS | Correlation that also requires responder == addressee returns bravo's answer |
