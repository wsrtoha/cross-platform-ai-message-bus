# Demonstration F – Delayed agent and recovery

6/6 expectations met; 0 finding(s), 0 failure(s), 1 limitation(s) shown.

| Step | Result | What is checked |
|---|---|---|
| F-1 | PASS | Listing lag: a file not yet visible is simply picked up by the next session (no loss, no duplicate) |
| F-2 | PASS | After 5 h with delta inactive, the monitor reports both delta requests overdue (4 h band) with a suggested reminder id; it sends nothing itself |
| F-3 | PASS | After 25 h: the 48 h request is overdue in the 24 h band; the 6 h request is now expired and unanswered |
| F-4 | PASS | delta's next session clears the backlog in order: the still-valid request is answered, the expired one gets EXPIRED without work |
| F-5 | PASS | Monitor after recovery: nothing overdue, nothing expired-unanswered |
| F-6 | LIMITATION | LIMITATION: response time is bounded by the recipient's own sessions, not by how often the monitor polls; a polling interval is not a response SLA |
