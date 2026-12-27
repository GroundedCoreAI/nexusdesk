from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class WikiSettingsInput(Input):
    generation: int = Field(ge=0)
    enabled: bool
    auto_update: bool = False


class Citation(Input):
    document_id: UUID
    published_version: int = Field(gt=0, le=2147483647)
    chunk_id: UUID


class PageInput(Input):
    generation: int = Field(gt=0)
    expected_version: int = Field(ge=0, le=2147483647)
    title: str = Field(min_length=1, max_length=180)
    body: str = Field(min_length=1, max_length=100000)
    valid_until: date | None = None
    sources: list[Citation] = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def distinct(self) -> "PageInput":
        if len({s.chunk_id for s in self.sources}) != len(self.sources):
            raise ValueError("duplicate_wiki_source")
        return self


class PublishInput(Input):
    generation: int = Field(gt=0)
    expected_version: int = Field(gt=0, le=2147483647)


class BuildInput(Input):
    mode: Literal["full", "incremental"] = "incremental"
    generation: int = Field(gt=0)


class WikiQuery(Input):
    query: str = Field(min_length=1, max_length=500)


class ReviewInput(PublishInput):
    action: Literal["return", "withdraw"]
    reason: str = Field(min_length=1, max_length=1000)
