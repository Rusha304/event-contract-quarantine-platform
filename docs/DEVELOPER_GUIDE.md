# Developer Guide

## Local Development

```bash
make setup
make infra-up
make db-migrate
make init-aws-local
make seed
```

Run app processes in separate terminals:
- `make backend-dev`
- `make frontend-dev`

## Add New Validation Rules

Prefer expressing rules in JSON Schema first. Extend the error mapping layer only when you need clearer or more operator-friendly messages.

## Add New Report Types

Update `backend/event_guardian/reports/generator.py` and reuse the shared writers for JSON, Markdown, and HTML output.

## Add New UI Pages

1. add a page in `frontend/src/pages/`
2. wire it into `frontend/src/App.tsx`
3. add navigation in `frontend/src/components/AppShell.tsx`
4. consume backend APIs instead of duplicating business logic in the UI

## Add New Sample Data

Keep committed examples under:
- `examples/contracts/`
- `examples/events/`
- `examples/producers/`
- `examples/consumers/`
- `examples/scenarios/`
- `examples/reports/`

## Test Workflow

```bash
make test
make frontend-test
make test-all
make smoke-test
```
