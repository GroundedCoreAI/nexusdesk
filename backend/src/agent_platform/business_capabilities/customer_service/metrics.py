"""Disclosure policy for the candidate scoped, daily Run count metric."""

from collections.abc import Mapping
from datetime import date
from typing import Annotated, Literal

from pydantic import Field, ValidationError

from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.extension_contracts import BusinessScope
from agent_platform.extension_contracts.base import ContractModel

_MINIMUM_GROUP_SIZE = 5
Count = Annotated[int, Field(strict=True, ge=0)]


class RunStatusCounts(ContractModel):
    completed: Count
    failed: Count
    cancelled: Count
    running: Count
    queued: Count


class _RunCountQuery(ContractModel):
    metric: Literal["metric:runtime.run_count"]
    version: Literal["v1"]
    day: date = Field(strict=True)
    dimension: Literal["status"] | None = None


class RunCountSnapshot(ContractModel):
    """One stable, complete partition supplied by a trusted source."""

    scope: BusinessScope
    day: date
    counts: RunStatusCounts

    def query(self, scope: BusinessScope, parameters: Mapping[str, object]) -> dict[str, object]:
        try:
            request = _RunCountQuery.model_validate(parameters)
        except ValidationError:
            raise DomainError("METRIC_QUERY_INVALID", 422) from None
        if (
            not self.scope.business_id
            or not self.scope.workspace_id
            or scope != self.scope
            or request.day != self.day
        ):
            raise DomainError("METRIC_QUERY_INVALID", 422)

        counts = self.counts.model_dump()
        total = sum(counts.values())
        # Evaluate the entire partition for both projections. Returning its
        # total or a subset when a populated group is small can expose that group.
        if total < _MINIMUM_GROUP_SIZE or any(
            0 < count < _MINIMUM_GROUP_SIZE for count in counts.values()
        ):
            raise DomainError("METRIC_DISCLOSURE_DENY", 403)
        if request.dimension == "status":
            return {"by_status": counts}
        return {"count": total}
