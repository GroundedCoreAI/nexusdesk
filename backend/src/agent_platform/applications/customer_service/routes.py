from fastapi import APIRouter, Request
from pydantic import BaseModel

from agent_platform import __version__
from agent_platform.applications.customer_service.catalog import MODULES
from agent_platform.core_platform.platform_services.i18n import request_locale

from .translations import messages

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    version: str


class ModuleResponse(BaseModel):
    id: str
    name: str
    description: str
    status: str


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(status="ok", version=__version__)


@router.get("/modules", response_model=list[ModuleResponse], tags=["system"])
def list_modules(request: Request) -> list[ModuleResponse]:
    locale = request_locale(request)
    return [
        ModuleResponse(
            id=module["id"],
            status=module["status"],
            name=messages.localize(module["name"], locale),
            description=messages.localize(module["description"], locale),
        )
        for module in MODULES
    ]


@router.get("/deployment", tags=["system"])
def deployment(request: Request):
    return {"quickstart": request.app.state.settings.quickstart_mode}
