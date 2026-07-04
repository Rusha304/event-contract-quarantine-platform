# CLI Guide

## Core Commands

```bash
event-guardian serve
event-guardian seed
event-guardian init-aws-local
event-guardian demo
```

## Validation And Compatibility

```bash
event-guardian validate --contract examples/contracts/order_created_v1.json --event examples/events/invalid/order_created_amount_string.json
event-guardian compatibility --old examples/contracts/order_created_v1.json --new examples/contracts/order_created_v2_breaking.json
```

## Event Traffic

```bash
event-guardian send-event --file examples/events/valid/order_created_valid.json --producer order-service
event-guardian send-batch --scenario examples/scenarios/bad_order_deployment.yaml
```

## Quarantine

```bash
event-guardian quarantine list
event-guardian quarantine replay --id <quarantine_id> --payload fixed_event.json
```

## Reports

```bash
event-guardian report generate --type quarantine-summary
event-guardian report upload-s3 --file reports/generated/quarantine-summary.html
```

## AWS Inspection

```bash
event-guardian aws inspect-health
event-guardian aws inspect-sqs
```
