# Producer Quality

## Goal

Producer quality scoring helps platform teams see which services emit stable event payloads and which ones create downstream data risk.

## Inputs To The Score

The score starts at 100 and is adjusted based on:
- invalid event rate
- severity of failures
- repeated identical failures
- unknown contract or version usage
- recovery through sustained valid events

## Reported Metrics

Per producer, the platform tracks:
- total events
- valid events
- invalid events
- validation success rate
- invalid event rate
- top error types
- top failing fields
- most recent failure
- quality score

## Deterministic Analytics

The analytics layer also performs:
- recurring error grouping
- invalid-rate spike detection
- unknown-version spike detection
- repeated field failure detection

## Interpreting The Output

- high scores usually indicate stable contract usage
- falling scores usually indicate rollouts or payload regressions
- repeated field failures usually indicate code or serializer bugs
- unknown version spikes usually indicate rollout coordination problems
