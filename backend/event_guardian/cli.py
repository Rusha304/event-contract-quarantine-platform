from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import typer
import uvicorn
import yaml

from event_guardian.aws.health import aws_health_summary
from event_guardian.aws.s3_reports import S3ReportStorage
from event_guardian.aws.sqs_quarantine import SQSService
from event_guardian.config import get_settings
from event_guardian.contracts.compatibility import check_compatibility
from event_guardian.contracts.schema_loader import load_schema_file
from event_guardian.quarantine.replay import ReplayService
from event_guardian.quarantine.service import EventProcessingService
from event_guardian.reports.generator import ReportGenerator
from event_guardian.storage.database import AsyncSessionLocal, init_db
from event_guardian.storage.repository import Repository

app = typer.Typer(help="Event Contract Guardian CLI")
quarantine_app = typer.Typer(help="Quarantine workflow commands")
report_app = typer.Typer(help="Report commands")
aws_app = typer.Typer(help="AWS inspection commands")
app.add_typer(quarantine_app, name="quarantine")
app.add_typer(report_app, name="report")
app.add_typer(aws_app, name="aws")
settings = get_settings()


def read_structured_file(path: str | Path) -> Any:
    file_path = Path(path)
    text = file_path.read_text()
    if file_path.suffix in {".yaml", ".yml"}:
        return yaml.safe_load(text)
    return json.loads(text)


async def seed_data() -> None:
    await init_db()
    async with AsyncSessionLocal() as session:
        repo = Repository(session)
        from event_guardian.contracts.registry import ContractRegistryService

        service = ContractRegistryService(repo)
        contracts_dir = Path("examples/contracts")
        for path in sorted(contracts_dir.glob("*.json")):
            schema = load_schema_file(path)
            event_type = schema["x-event-type"]
            version = schema["x-version"]
            existing = await service.get_contract(event_type)
            payload = {
                "event_type": event_type,
                "owner_team": schema.get("x-owner-team", "platform"),
                "description": schema.get("description", ""),
                "compatibility_mode": schema.get("x-compatibility-mode", "backward"),
                "version": version,
                "schema_json": schema,
                "status": schema.get("x-status", "active"),
                "example_valid_payload_json": schema.get("x-example-valid-payload", {}),
                "example_invalid_payload_json": schema.get("x-example-invalid-payload", {}),
                "documentation": schema.get("x-documentation", ""),
            }
            if existing is None:
                await service.create_contract(payload)
            elif await service.get_contract_version(event_type, version) is None:
                await service.create_contract_version(event_type, {key: payload[key] for key in ["version", "schema_json", "status", "example_valid_payload_json", "example_invalid_payload_json", "documentation"]})
        for path in sorted(Path("examples/producers").glob("*.yaml")):
            producer = yaml.safe_load(path.read_text())
            await repo.upsert_producer(producer)
        for path in sorted(Path("examples/consumers").glob("*.yaml")):
            consumer = yaml.safe_load(path.read_text())
            consumer["consumed_events_json"] = consumer.pop("consumed_events")
            consumer["required_fields_json"] = consumer.pop("required_fields")
            await repo.upsert_consumer(consumer)


@app.command()
def serve(host: str = settings.backend_host, port: int = settings.backend_port) -> None:
    uvicorn.run("event_guardian.main:app", host=host, port=port, reload=False)


@app.command()
def seed() -> None:
    asyncio.run(seed_data())
    typer.echo("Seeded contracts, producers, and consumers.")


@app.command("init-aws-local")
def init_aws_local() -> None:
    bucket = S3ReportStorage().ensure_bucket()
    queues = SQSService().ensure_queues()
    typer.echo(json.dumps({"bucket": bucket, "queues": queues}, indent=2))


@app.command("send-event")
def send_event(file: str, producer: str) -> None:
    async def _run() -> None:
        payload = read_structured_file(file)
        event_type = payload.get("event_type")
        event_version = payload.get("event_version")
        async with AsyncSessionLocal() as session:
            result = await EventProcessingService(session).ingest_event({
                "producer": producer,
                "event_type": event_type,
                "event_version": event_version,
                "payload": payload,
            })
            typer.echo(json.dumps(result, indent=2))
    asyncio.run(_run())


@app.command("send-batch")
def send_batch(scenario: str) -> None:
    async def _run() -> None:
        scenario_data = read_structured_file(scenario)
        events = []
        for item in scenario_data.get("events", []):
            payload = read_structured_file(item["file"])
            events.append({
                "producer": item["producer"],
                "event_type": payload["event_type"],
                "event_version": payload["event_version"],
                "payload": payload,
            })
        async with AsyncSessionLocal() as session:
            result = await EventProcessingService(session).ingest_batch(events)
            typer.echo(json.dumps(result, indent=2))
    asyncio.run(_run())


@app.command()
def validate(contract: str, event: str, ci: bool = False) -> None:
    schema = load_schema_file(contract)
    payload = read_structured_file(event)
    from types import SimpleNamespace

    from event_guardian.validation.engine import ValidationEngine
    engine = ValidationEngine()
    lookup = SimpleNamespace(version=SimpleNamespace(id="local", schema_json=schema))
    outcome = engine.validate_contract_payload(
        lookup_result=lookup,
        event_type=schema["x-event-type"],
        event_version=schema["x-version"],
        payload=payload,
    )
    typer.echo(outcome.model_dump_json(indent=2))
    if ci and not outcome.valid:
        raise typer.Exit(code=1)


@app.command()
def compatibility(old: str, new: str, ci: bool = False) -> None:
    old_schema = load_schema_file(old)
    new_schema = load_schema_file(new)
    result = check_compatibility(old_schema, new_schema)
    typer.echo(json.dumps(result.__dict__, indent=2))
    if ci and result.compatibility_status == "incompatible":
        raise typer.Exit(code=1)


@quarantine_app.command("list")
def quarantine_list() -> None:
    async def _run() -> None:
        async with AsyncSessionLocal() as session:
            result = await EventProcessingService(session).list_quarantine()
            typer.echo(json.dumps(result, indent=2))
    asyncio.run(_run())


@quarantine_app.command("replay")
def quarantine_replay(id: str, payload: str) -> None:
    async def _run() -> None:
        corrected = read_structured_file(payload)
        async with AsyncSessionLocal() as session:
            result = await ReplayService(session).replay(id, corrected)
            typer.echo(json.dumps(result, indent=2))
    asyncio.run(_run())


@report_app.command("generate")
def report_generate(type: str, format: str = "json") -> None:
    async def _run() -> None:
        async with AsyncSessionLocal() as session:
            result = await ReportGenerator(session).generate_report(type, format)
            typer.echo(json.dumps(result, indent=2))
    asyncio.run(_run())


@report_app.command("upload-s3")
def report_upload_s3(file: str) -> None:
    path = Path(file)
    key = f"manual/{path.name}"
    typer.echo(json.dumps(S3ReportStorage().upload_report(path, key), indent=2))


@aws_app.command("inspect-sqs")
def inspect_sqs() -> None:
    typer.echo(json.dumps(SQSService().inspect_messages(), indent=2))


@aws_app.command("inspect-health")
def inspect_health() -> None:
    typer.echo(json.dumps(aws_health_summary(), indent=2))


@app.command()
def demo() -> None:
    from scripts.run_demo import main as run_demo
    run_demo()


if __name__ == "__main__":
    app()
