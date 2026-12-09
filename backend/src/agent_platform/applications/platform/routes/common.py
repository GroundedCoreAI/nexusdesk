import logging

from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger(__name__)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class NameInput(Input):
    name: str = Field(min_length=1, max_length=100)


class RevisionInput(Input):
    revision: int = Field(ge=1)


class EnabledInput(Input):
    enabled: bool


def groups(request):
    return request.app.state.runtime.groups


def runtime(request):
    return groups(request).runtime


def business(request):
    return groups(request).business


def application(request):
    return groups(request).application
