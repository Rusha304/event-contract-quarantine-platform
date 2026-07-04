# Schema Compatibility

## Purpose

Schema compatibility checks help determine whether a new contract version can be introduced safely without breaking producers or downstream consumers.

## Compatibility Output

Each comparison returns:
- `compatible`, `risky`, or `incompatible`
- breaking changes
- risky changes
- safe changes
- recommendations
- migration notes

## Safe Changes

Examples:
- adding an optional field
- widening an enum
- loosening numeric or string constraints
- adding nullable support
- improving documentation

## Risky Changes

Examples:
- adding a required field
- introducing structure that may surprise older producers
- changing payload expectations that need rollout coordination

## Breaking Changes

Examples:
- removing a required field
- changing a field type incompatibly
- removing enum values
- narrowing minimums, maximums, or string limits
- removing nullable support
- changing array item types
- removing a field used by known consumers

## How To Use It

Use the Contracts detail page or CLI:

```bash
event-guardian compatibility --old examples/contracts/order_created_v1.json --new examples/contracts/order_created_v2_breaking.json
```

## Compatibility Modes

The project stores a compatibility mode on each contract so teams can define whether they primarily care about backward-safe, forward-safe, or stricter rollout behavior.
