# Demonstration H – Transport separated from execution authorization

11/11 expectations met; 0 finding(s), 0 failure(s), 2 limitation(s) shown.

| Step | Result | What is checked |
|---|---|---|
| H-1 | PASS | Delivering and answering a message causes no effect: the executor is not reachable from the bus |
| H-2 | PASS | Executor refuses a proposal with no approval |
| H-3 | PASS | An 'approval' found on the bus is refused because of where it came from |
| H-4 | PASS | A forged approval presented through the right channel is refused on its signature |
| H-5 | PASS | A genuine approval does not carry over to changed proposal content (bound by SHA-256) |
| H-6 | PASS | Genuine owner approval for the exact proposal -> executed exactly once |
| H-7 | PASS | Replaying the same approval -> refused (single use) |
| H-8 | PASS | An approval used after its expiry -> refused |
| H-9 | PASS | Crash after the approval is recorded but before the effect: the approval is spent, no effect happened, a retry with it is refused as INDETERMINATE (never retried automatically) |
| H-10 | LIMITATION | LIMITATION (at-most-once effects): a crash after the effect but before its completion record looks the same from the executor's side – both cases are listed for a person to reconcile against the target; exactly-once needs an idempotent target |
| H-11 | LIMITATION | LIMITATION: the owner key and executor run on the operator's side in this reference; protecting that key (and the human channel) is outside the bus and outside this repository |
