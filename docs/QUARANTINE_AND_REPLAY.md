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

## Audit Trail

Replay operations create audit records describing:
- actor
- action
- resource
- before state
- after state
- timestamps
