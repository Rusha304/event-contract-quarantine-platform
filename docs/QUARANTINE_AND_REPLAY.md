# Quarantine And Replay

## Quarantine States

- `open`
- `investigating`
- `fixed`
- `replayed`
- `ignored`

## What Causes Quarantine

Events are quarantined when deterministic validation fails, including:
- missing required fields
- wrong types
- invalid enums
- bad formats
- range violations
- unknown event versions
- nested object or array mismatches

## Replay Process

1. open the quarantined event in the UI or CLI
2. inspect plain-English failures and raw payload
3. correct the payload
4. run revalidation
5. replay only if validation succeeds
6. review audit and replay metadata

## Safety Rules

- invalid corrected payloads cannot be replayed
- the original quarantine evidence is preserved
- replay actions are logged
- replay metrics are published
- replay can optionally emit queue messages for downstream automation

## Delivery Guarantee

Events are delivered **at least once**: they are not lost, but one can arrive twice.

- A replay is marked `replayed` only after Kafka confirms the event. If Kafka is
  down, the API returns `503` and the event stays in quarantine.
- The status, replay job, and audit log are saved in one database commit.
- The Go gateway commits its Kafka offset only after the event is stored and routed.
  After a crash, Kafka delivers the unfinished events again.
- If a process dies between Kafka's confirmation and the database commit, the retry
  sends the event again. Replays carry the same `event-id` header both times, so a
  consumer can drop the repeat.

`make chaos-pod-kill` tests this by killing pods and counting every event.

## Audit Trail

Replay operations create audit records describing:
- actor
- action
- resource
- before state
- after state
- timestamps
