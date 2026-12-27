"""HTTP surface for the configured synthetic Run-count Metric."""

from datetime import date
from typing import Any

from fastapi import APIRouter, Request

from agent_platform.business_capabilities.customer_service.governed_metrics import GovernedRunCount
from agent_platform.business_capabilities.customer_service.metrics import RunStatusCounts
from agent_platform.core_platform.platform_services.identity.guards import MetricRead, MetricSeal
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.extension_contracts import BusinessScope

router = APIRouter(prefix="/metrics/run-count", tags=["metrics"])


def _context(request: Request) -> tuple[GovernedRunCount, BusinessScope]:
    scope = request.state.business_scope
    if scope is None:
        raise DomainError("METRIC_QUERY_INVALID", 422)
    return GovernedRunCount(
        request.app.state.runtime.repository.engine, request.app.state.settings
    ), scope


@router.post("/snapshot", status_code=201)
async def seal_run_count(
    request: Request, user: MetricSeal, counts: RunStatusCounts
) -> dict[str, date]:
    service, scope = _context(request)
    return {"day": await service.seal(user, scope, counts)}


@router.post("/query")
async def query_run_count(
    request: Request, user: MetricRead, parameters: dict[str, Any]
) -> dict[str, object]:
    service, scope = _context(request)
    return await service.query(user, scope, parameters)
