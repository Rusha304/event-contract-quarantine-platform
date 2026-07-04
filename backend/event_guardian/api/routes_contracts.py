from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from jsonschema import SchemaError
from sqlalchemy.ext.asyncio import AsyncSession

from event_guardian.api.schemas import (
    CompatibilityCheckPayload,
    ContractCreatePayload,
    ContractVersionPayload,
    ValidateExamplePayload,
)
from event_guardian.contracts.registry import ContractRegistryService
from event_guardian.storage.database import get_session
from event_guardian.storage.repository import Repository

router = APIRouter(prefix="/api/contracts", tags=["contracts"])


@router.get("")
async def list_contracts(session: AsyncSession = Depends(get_session)):
    service = ContractRegistryService(Repository(session))
    contracts = await service.list_contracts()
    return [
        {
            "event_type": contract.event_type,
            "owner_team": contract.owner_team,
            "description": contract.description,
            "compatibility_mode": contract.compatibility_mode,
            "last_updated": contract.updated_at.isoformat(),
            "active_version": next((version.version for version in sorted(contract.versions, key=lambda item: item.created_at, reverse=True) if version.status == "active"), None),
            "versions": [
                {
                    "id": version.id,
                    "version": version.version,
                    "status": version.status,
                    "created_at": version.created_at.isoformat(),
                }
                for version in sorted(contract.versions, key=lambda item: item.created_at, reverse=True)
            ],
        }
        for contract in contracts
    ]


@router.post("")
async def create_contract(payload: ContractCreatePayload, session: AsyncSession = Depends(get_session)):
    service = ContractRegistryService(Repository(session))
    try:
        created = await service.create_contract(payload.model_dump(by_alias=True))
    except SchemaError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"event_type": created.event_type, "id": created.id}


@router.get("/{event_type}")
async def get_contract(event_type: str, session: AsyncSession = Depends(get_session)):
    service = ContractRegistryService(Repository(session))
    contract = await service.get_contract(event_type)
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    return {
        "event_type": contract.event_type,
        "owner_team": contract.owner_team,
        "description": contract.description,
        "compatibility_mode": contract.compatibility_mode,
        "created_at": contract.created_at.isoformat(),
        "updated_at": contract.updated_at.isoformat(),
        "versions": [
            {
                "id": version.id,
                "version": version.version,
                "status": version.status,
                "schema_json": version.schema_json,
                "example_valid_payload_json": version.example_valid_payload_json,
                "example_invalid_payload_json": version.example_invalid_payload_json,
                "documentation": version.documentation,
                "created_at": version.created_at.isoformat(),
                "deprecated_at": version.deprecated_at.isoformat() if version.deprecated_at else None,
            }
            for version in sorted(contract.versions, key=lambda item: item.created_at, reverse=True)
        ],
    }


@router.get("/{event_type}/versions/{version}")
async def get_contract_version(event_type: str, version: str, session: AsyncSession = Depends(get_session)):
    service = ContractRegistryService(Repository(session))
    item = await service.get_contract_version(event_type, version)
    if not item:
        raise HTTPException(status_code=404, detail="Contract version not found")
    return {
        "id": item.id,
        "version": item.version,
        "status": item.status,
        "schema_json": item.schema_json,
        "example_valid_payload_json": item.example_valid_payload_json,
        "example_invalid_payload_json": item.example_invalid_payload_json,
        "documentation": item.documentation,
        "created_at": item.created_at.isoformat(),
        "deprecated_at": item.deprecated_at.isoformat() if item.deprecated_at else None,
    }


@router.post("/{event_type}/versions")
async def create_contract_version(event_type: str, payload: ContractVersionPayload, session: AsyncSession = Depends(get_session)):
    service = ContractRegistryService(Repository(session))
    try:
        created = await service.create_contract_version(
            event_type, payload.model_dump(by_alias=True)
        )
    except (SchemaError, ValueError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"id": created.id, "version": created.version}


@router.post("/{event_type}/compatibility-check")
async def compatibility_check(event_type: str, payload: CompatibilityCheckPayload, session: AsyncSession = Depends(get_session)):
    service = ContractRegistryService(Repository(session))
    try:
        result = await service.compatibility_check(event_type, payload.old_version, payload.new_schema, set(payload.known_consumer_fields))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return result.__dict__


@router.post("/{event_type}/versions/{version}/validate-example")
async def validate_example(event_type: str, version: str, payload: ValidateExamplePayload, session: AsyncSession = Depends(get_session)):
    service = ContractRegistryService(Repository(session))
    result = await service.validate_example(event_type, version, payload.payload)
    return result.model_dump()
