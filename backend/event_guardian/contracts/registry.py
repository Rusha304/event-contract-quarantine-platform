from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from jsonschema import Draft202012Validator

from event_guardian.contracts.compatibility import check_compatibility
from event_guardian.storage.models import ContractVersion, EventContract
from event_guardian.storage.repository import Repository
from event_guardian.validation.engine import ValidationEngine


@dataclass
class ContractLookupResult:
    contract: EventContract | None
    version: ContractVersion | None


class ContractRegistryService:
    def __init__(self, repository: Repository):
        self.repository = repository
        self.validator = ValidationEngine()

    async def list_contracts(self) -> list[EventContract]:
        return list(await self.repository.list_contracts())

    async def get_contract(self, event_type: str) -> EventContract | None:
        return await self.repository.get_contract(event_type)

    async def get_contract_version(self, event_type: str, version: str) -> ContractVersion | None:
        result = await self.repository.get_contract_version(event_type, version)
        return result[1] if result else None

    async def lookup(self, event_type: str, version: str) -> ContractLookupResult | None:
        contract = await self.repository.get_contract(event_type)
        if not contract:
            return None
        for item in contract.versions:
            if item.version == version:
                return ContractLookupResult(contract=contract, version=item)
        return ContractLookupResult(contract=contract, version=None)

    async def lookup_current_active(self, event_type: str) -> ContractLookupResult | None:
        """Return the active version for *event_type*.

        Queries the database directly so callers always see the latest active
        version even when the SQLAlchemy session has a stale relationship
        cache.  If multiple active versions exist the one created most
        recently wins.  Returns ``None`` when no contract is registered for
        *event_type*.
        """
        contract = await self.repository.get_contract(event_type)
        if not contract:
            return None
        active = await self.repository.get_active_contract_version(event_type)
        return ContractLookupResult(contract=contract, version=active)

    async def create_contract(self, payload: dict[str, Any]) -> EventContract:
        Draft202012Validator.check_schema(payload["schema_json"])
        return await self.repository.create_contract(**payload)

    async def create_contract_version(self, event_type: str, payload: dict[str, Any]) -> ContractVersion:
        contract = await self.repository.get_contract(event_type)
        if not contract:
            raise ValueError(f"Contract `{event_type}` was not found.")
        Draft202012Validator.check_schema(payload["schema_json"])
        return await self.repository.create_contract_version(contract, **payload)

    async def compatibility_check(self, event_type: str, old_version: str, new_schema: dict[str, Any], known_consumer_fields: set[str] | None = None):
        current = await self.get_contract_version(event_type, old_version)
        if current is None:
            raise ValueError(f"Version `{old_version}` for `{event_type}` was not found.")
        return check_compatibility(current.schema_json, new_schema, known_consumer_fields)

    async def validate_example(self, event_type: str, version: str, payload: dict[str, Any]):
        lookup = await self.lookup(event_type, version)
        return self.validator.validate_contract_payload(
            lookup_result=lookup,
            event_type=event_type,
            event_version=version,
            payload=payload,
        )
