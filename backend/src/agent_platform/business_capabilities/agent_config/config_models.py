"""Config models shared by the agent API, the publishing chain and the seeds.

These are the value objects, separated from ``AgentService`` so a caller that
only needs to parse or validate a config does not import the persistence layer.
``service`` re-exports every name here, so existing imports keep working.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from agent_platform.core_platform.agent_execution.contracts.config import (
    CapabilityName,
    CodexConfig,
    EngineIdentity,
    ExecutionConfig,
    ReactConfig,
    normalize_execution_config,
)

from .classification import INDUSTRIES, TAGS

# Engines whose configuration surface binds a platform model profile through the
# Gateway catalog. A CLI engine owns its provider and model inside its own config
# (09 stage-A design §3), and ``AgentConfig.normalize_execution`` already
# normalizes the legacy model aliases to ``None`` for it, so requiring a profile
# here would make every CLI-engine Agent unpublishable (P7 defect D-1). The set
# is explicit rather than "anything that is not react": a new engine has to opt
# out of the platform catalog deliberately.
MODEL_PROFILE_ENGINES: frozenset[str] = frozenset({"react"})


class SkillRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    version: int = Field(ge=1, le=2147483647)


class AgentConfig(BaseModel):
    resource_mode: Literal["manual", "global"] = "manual"
    skill_refs: list[SkillRef] = Field(default_factory=list, max_length=10)

    @field_validator("skill_refs")
    @classmethod
    def unique_skills(cls, refs: list[SkillRef]) -> list[SkillRef]:
        if len({ref.id for ref in refs}) != len(refs):
            raise ValueError("duplicate_skill")
        return refs

    model_config = ConfigDict(extra="forbid")
    system_prompt: str = Field(min_length=1, max_length=16000)
    tool_names: list[str] = Field(default_factory=list, max_length=30)
    knowledge_base_ids: list[UUID] = Field(default_factory=list, max_length=30)
    knowledge_strategies: dict[UUID, Literal["rag", "wiki", "hybrid", "wiki_fallback"]] = Field(
        default_factory=dict, max_length=30
    )
    max_model_rounds: int = Field(default=6, ge=1, le=30)
    model_profile_id: UUID | None = None
    model_profile_version: int | None = Field(default=None, ge=1)
    engine: EngineIdentity = Field(
        default_factory=lambda: EngineIdentity(
            engine_id="react", protocol_id="native", adapter_version="v1"
        )
    )
    react: ReactConfig | None = None
    codex: CodexConfig | None = None
    disabled_capabilities: tuple[CapabilityName, ...] = Field(default=(), max_length=11)
    reply_language: Literal["auto", "zh-CN", "zh-TW", "en", "hi"] = "auto"
    # Agent-level switch for the rolling conversation summary. Flows through the
    # existing draft/publish/snapshot chain, so no table change is needed.
    summary_enabled: bool = True
    # Agent-level read/write switches for customer memory (Phase 2, FR-6).
    # memory_enabled gates prompt injection; memory_write gates extraction.
    memory_enabled: bool = True
    memory_write: bool = True
    # Phase 5 (C-1): ``memory_enabled`` is upgraded to the customer-memory
    # master switch, and the fields below complete the config surface. The
    # three legacy keys above keep their names so existing snapshots stay
    # parseable under ``extra="forbid"``; every new key has a default that is
    # bit-compatible with the Phase 1-4 behaviour (AC-9).
    memory_read_enabled: bool = True
    # One of the three writable/injectable types; ``flag`` intentionally is
    # never offered (it is a platform-governed marker, C-5).
    memory_types: list[Literal["profile", "preference", "event"]] = [
        "profile",
        "preference",
        "event",
    ]
    memory_search_enabled: bool = True
    memory_write_mode: Literal["auto", "review"] = "auto"
    # ``None`` follows the platform setting. Only the lower bound is rejected:
    # a value above the platform ceiling is accepted and truncated to the
    # ceiling at runtime by ``resolve_memory_config`` (agent can only tighten,
    # C-3), matching the AC-7 "save with a warning, take effect truncated"
    # contract.
    memory_inject_max_items: int | None = Field(default=None, ge=1)
    memory_search_limit: int | None = Field(default=None, ge=1)
    memory_blacklist_auto_handoff: bool = False

    @model_validator(mode="before")
    @classmethod
    def normalize_execution(cls, value: object) -> object:
        if not isinstance(value, Mapping):
            return value
        execution_fields = {
            "engine",
            "react",
            "codex",
            "disabled_capabilities",
            "model_profile_id",
            "model_profile_version",
            "max_model_rounds",
        }
        execution = normalize_execution_config(
            {key: item for key, item in value.items() if key in execution_fields}
        )
        normalized = dict(value)
        normalized.update(
            engine=execution.engine,
            react=execution.react,
            codex=execution.codex,
            disabled_capabilities=execution.disabled_capabilities,
        )
        if execution.react is not None:
            normalized.update(
                model_profile_id=execution.react.model_profile_id,
                model_profile_version=execution.react.model_profile_version,
                max_model_rounds=execution.react.max_model_rounds,
            )
        else:
            normalized.update(model_profile_id=None, model_profile_version=None)
        return normalized

    def execution_config(self) -> ExecutionConfig:
        return normalize_execution_config(
            {
                "engine": self.engine,
                "react": self.react,
                "codex": self.codex,
                "disabled_capabilities": self.disabled_capabilities,
            }
        )

    @field_validator("memory_types")
    @classmethod
    def memory_types_nonempty(cls, value):
        if not value:
            raise ValueError("memory_types must contain at least one type")
        return value

    @model_validator(mode="after")
    def model_binding(self):
        if not self.knowledge_strategies.keys() <= set(self.knowledge_base_ids):
            raise ValueError("unbound_knowledge_strategy")
        if (self.model_profile_id is None) != (self.model_profile_version is None):
            raise ValueError("model_profile_id and model_profile_version must be set together")
        return self


class AgentDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)
    config: AgentConfig
    industry: str = Field(default="", max_length=64)
    tags: list[Literal["consulting", "after_sales", "operations", "knowledge"]] = Field(
        default_factory=list, max_length=4
    )
    is_example: bool = False

    @field_validator("industry", mode="before")
    @classmethod
    def industry_code(cls, value):
        return INDUSTRIES.get(value, value) if isinstance(value, str) else value

    @field_validator("tags", mode="before")
    @classmethod
    def tag_codes(cls, value):
        return (
            [TAGS.get(tag, tag) if isinstance(tag, str) else tag for tag in value]
            if isinstance(value, list)
            else value
        )


class AgentProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    employee_no: str | None = Field(default=None, min_length=1, max_length=64)
    job_title: str | None = Field(default=None, max_length=128)
    job_description: str | None = Field(default=None, max_length=4000)
    department_namespace: str | None = Field(default=None, min_length=1, max_length=128)
    department_id: UUID | None = None
    owner_id: UUID | None = None
    work_scope: str | None = Field(default=None, max_length=4000)
    work_status: Literal["working", "idle", "error"] | None = None


class AgentProfileSuggest(BaseModel):
    """The one-line brief the create wizard hands to the model."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # 设计图里 AI 生成是「一句自然语言 → 整套员工信息」，与早期「名称+描述 → 行为指令」
    # 的方向相反：操作者往往只有模糊意图，让他先起名再让 AI 补全反而是额外负担。
    brief: str = Field(min_length=1, max_length=200)


def canonical_config_diff(
    published: Mapping[str, object],
    draft: Mapping[str, object],
) -> list[dict[str, object]]:
    """Compare normalized semantic views without persisting default completion."""

    published_view = AgentConfig.model_validate(published).model_dump(mode="json")
    draft_view = AgentConfig.model_validate(draft).model_dump(mode="json")
    return [
        {"field": key, "published": published_view.get(key), "draft": draft_view.get(key)}
        for key in sorted(set(published_view) | set(draft_view))
        if published_view.get(key) != draft_view.get(key)
    ]


__all__ = [
    "MODEL_PROFILE_ENGINES",
    "AgentConfig",
    "AgentDraft",
    "AgentProfilePatch",
    "AgentProfileSuggest",
    "canonical_config_diff",
]
