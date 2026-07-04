from __future__ import annotations

from pathlib import Path

import pytest
from event_guardian.contracts.registry import ContractRegistryService
from event_guardian.contracts.schema_loader import load_schema_file
from event_guardian.storage.repository import Repository
from jsonschema import SchemaError


@pytest.mark.asyncio
async def test_create_contract_and_version(session):
    service = ContractRegistryService(Repository(session))
    schema = load_schema_file(Path("examples/contracts/order_created_v1.json"))
    contract = await service.create_contract(
        {
            "event_type": "order_created",
            "owner_team": "orders",
            "description": "Order creation event",
            "compatibility_mode": "backward",
            "version": "1.0",
            "schema_json": schema,
            "status": "active",
            "example_valid_payload_json": schema["x-example-valid-payload"],
            "example_invalid_payload_json": schema["x-example-invalid-payload"],
            "documentation": schema["x-documentation"],
        }
    )
    assert contract.event_type == "order_created"

    new_schema = load_schema_file(Path("examples/contracts/order_created_v1_1.json"))
    version = await service.create_contract_version(
        "order_created",
        {
            "version": "1.1",
            "schema_json": new_schema,
            "status": "draft",
            "example_valid_payload_json": new_schema["x-example-valid-payload"],
            "example_invalid_payload_json": new_schema["x-example-invalid-payload"],
            "documentation": new_schema["x-documentation"],
        },
    )
    fetched = await service.get_contract_version("order_created", "1.1")
    assert version.id == fetched.id
    assert fetched.status == "draft"


@pytest.mark.asyncio
async def test_invalid_schema_rejected(session):
    service = ContractRegistryService(Repository(session))
    with pytest.raises(SchemaError):
        await service.create_contract(
            {
                "event_type": "broken_event",
                "owner_team": "platform",
                "description": "Broken",
                "compatibility_mode": "backward",
                "version": "1.0",
                "schema_json": {"type": 123},
                "status": "draft",
                "example_valid_payload_json": {},
                "example_invalid_payload_json": {},
                "documentation": "",
            }
        )


@pytest.mark.asyncio
async def test_deprecated_version_handled(session):
    service = ContractRegistryService(Repository(session))
    schema = load_schema_file(Path("examples/contracts/payment_completed_v1.json"))
    await service.create_contract(
        {
            "event_type": "payment_completed",
            "owner_team": "payments",
            "description": "Payment",
            "compatibility_mode": "backward",
            "version": "1.0",
            "schema_json": schema,
            "status": "deprecated",
            "example_valid_payload_json": schema["x-example-valid-payload"],
            "example_invalid_payload_json": schema["x-example-invalid-payload"],
            "documentation": schema["x-documentation"],
        }
    )
    fetched = await service.get_contract_version("payment_completed", "1.0")
    assert fetched.status == "deprecated"
