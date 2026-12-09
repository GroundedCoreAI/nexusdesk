from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request

from agent_platform.applications.platform.routes.common import (
    application,
)
from agent_platform.core_platform.platform_services.identity.access import (
    Reader,
)

router = APIRouter(tags=["platform"])


@router.get("/evaluation/overview")
async def evaluation_overview(
    request: Request,
    user: Reader,
    report_limit: Annotated[int, Query(ge=1, le=1000)] = 500,
):
    """Cross-agent quality board; replaces the per-agent picker that duplicated
    the agent-scoped evaluation tab."""
    return await application(request).evaluation.overview(user.tenant, report_limit)


@router.get("/evaluation/reviews")
async def evaluation_reviews(
    request: Request,
    user: Reader,
    status: Literal["needs_review", "error", "failed", "passed", "all"] = "needs_review",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await application(request).evaluation.reviews(user.tenant, status, page, page_size)


@router.get("/evaluation/regressions")
async def evaluation_regressions(
    request: Request,
    user: Reader,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return await application(request).evaluation.regressions(user.tenant, page, page_size)
