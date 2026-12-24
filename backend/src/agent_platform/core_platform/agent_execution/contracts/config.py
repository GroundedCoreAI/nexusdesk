"""Versioned engine configuration and the single legacy alias normalizer."""

import json
from collections.abc import Mapping
from enum import StrEnum
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from .base import ExecutionContractModel
from .common import AdapterVersion, EngineId, ProtocolId

CapabilityName = Literal[
    "streaming",
    "persistent_session",
    "session_resume",
    "cancellation",
    "human_approval",
    "interactive_input",
    "tool_calling",
    "file_operations",
    "terminal_execution",
    "native_events",
    "workspace_required",
]

# P5/P6: the closed set of variable NAMES the Codex lane may bind to a Broker
# secret. It is deployment-owned, never client-controlled, and contains no value.
CODEX_CREDENTIAL_ENV_KEYS: frozenset[str] = frozenset({"OPENAI_API_KEY"})

_LEGACY_REACT_FIELDS = ("model_profile_id", "model_profile_version", "max_model_rounds")
# The exact key set ``AgentConfig.normalize_execution`` consumes. It is repeated
# here (and pinned by a parity test) because the projection may not import the
# business model: a drift between the two sets would make a published agent's
# execution snapshot silently report defaults for keys the Agent config carries.
_AGENT_CONFIG_EXECUTION_FIELDS = frozenset(
    {
        "engine",
        "react",
        "codex",
        "disabled_capabilities",
        *_LEGACY_REACT_FIELDS,
    }
)
_DEFAULT_ENGINE = {
    "engine_id": "react",
    "protocol_id": "native",
    "adapter_version": "v1",
}


class EngineIdentity(ExecutionContractModel):
    """One exact engine, protocol, and adapter version; aliases are not identities."""

    engine_id: EngineId
    protocol_id: ProtocolId
    adapter_version: AdapterVersion


class ReactConfig(ExecutionContractModel):
    """React-only model selection and bounded model rounds."""

    model_profile_id: UUID | None = None
    model_profile_version: int | None = Field(default=None, ge=1)
    max_model_rounds: int = Field(default=6, ge=1, le=30)

    @model_validator(mode="after")
    def model_profile_is_paired(self) -> Self:
        if (self.model_profile_id is None) != (self.model_profile_version is None):
            raise ValueError("model_profile_id and model_profile_version must be set together")
        return self


class CodexProtocol(StrEnum):
    """Stable protocol identity; Stage B stays registered but hard-disabled."""

    CLI_EXEC = "cli_exec"
    APP_SERVER = "app_server"


def _codex_protocol(value: CodexProtocol | str) -> CodexProtocol:
    try:
        return value if isinstance(value, CodexProtocol) else CodexProtocol(value)
    except (TypeError, ValueError):
        raise ValueError("unknown Codex protocol") from None


class CodexConfig(ExecutionContractModel):
    """Publishable, typed and bounded Codex CLI options (Stage A enablement).

    The type lives in ``contracts`` (not in ``adapters``) so the publish path,
    registry and snapshots can validate the same strict model without creating a
    contracts-to-implementation dependency. Adapters import it from here. Only a
    credential *reference* is representable; no secret value, proxy setting or
    free-form environment map can enter this DTO.

    ``model_profile_id`` / ``model_profile_version`` optionally bind this Agent to
    a published ModelGateway chat profile. When the pair is present, the run-time
    resolver derives model, provider, base URL, wire protocol and credential from
    the profile's primary route instead of the deployment defaults; the CLI still
    calls the resolved upstream directly (ModelGateway has no inbound endpoint).
    When the pair is absent, the **legacy lane** stays valid and unchanged: the
    four deployment-global ``codex_*`` Settings plus ``codex.credential_ref`` and
    ``codex.path_env`` from this block are used. Both fields are additive with
    ``None`` defaults, so no already-published snapshot becomes unparseable.
    """

    protocol: CodexProtocol = CodexProtocol.CLI_EXEC
    # Persistent mode requires a conversation binding and a resume path.
    session_mode: Literal["ephemeral", "persistent"] = "ephemeral"
    version: str = Field(min_length=1, max_length=64)
    executable: str = Field(default="codex", min_length=1, max_length=256)
    # Bounded by the Run deadline ceiling; the effective timeout is the minimum
    # of this value, the Run deadline and the Host wall ceiling.
    timeout_seconds: int = Field(default=600, gt=0, le=600)
    approval_mode: Literal["never", "on-request"] = "never"
    sandbox_mode: Literal["read-only"] = "read-only"
    credential_ref: str | None = Field(default=None, min_length=1, max_length=256)
    # The one environment value this lane may contribute (08 R17): the installed
    # CLI is a ``#!/usr/bin/env node`` launcher, so an empty environment would
    # fail exec with ENOENT. A typed PATH is deliberately narrower than a free
    # map: credentials, proxies and host secrets have no field to travel in.
    path_env: str = Field(default="/usr/local/bin:/usr/bin:/bin", min_length=1, max_length=4096)
    # Optional ModelGateway binding (Q3). Both-or-neither is enforced below, mirroring
    # ``ReactConfig.model_profile_is_paired``. These are identifiers, never secrets.
    model_profile_id: UUID | None = None
    model_profile_version: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def model_profile_is_paired(self) -> Self:
        if (self.model_profile_id is None) != (self.model_profile_version is None):
            raise ValueError("model_profile_id and model_profile_version must be set together")
        return self

    @field_validator("path_env")
    @classmethod
    def path_env_must_be_absolute_dirs(cls, value: str) -> str:
        if "\x00" in value or ".." in value.split(":"):
            raise ValueError("path_env must not contain NUL or parent segments")
        if any(not entry.startswith("/") for entry in value.split(":")):
            raise ValueError("path_env entries must be absolute directories")
        return value

    @field_validator("protocol", mode="before")
    @classmethod
    def accept_protocol_value(cls, value: object) -> object:
        # ``strict=True`` is mandatory; normalize the plain string supplied by
        # persisted JSON without weakening validation of any other field.
        if isinstance(value, CodexProtocol):
            return value
        if type(value) is str:
            return _codex_protocol(value)
        return value

    @field_validator("executable")
    @classmethod
    def executable_must_be_name(cls, value: str) -> str:
        if "\x00" in value or "/" in value or "\\" in value:
            raise ValueError("executable must be a command name, not a path")
        return value

    @model_validator(mode="after")
    def restrict_approvals(self) -> Self:
        if self.protocol is CodexProtocol.CLI_EXEC and self.approval_mode != "never":
            raise ValueError("Stage A only supports approval_mode='never'")
        return self

    @field_validator("sandbox_mode", mode="before")
    @classmethod
    def stage_a_sandbox_mode_only(cls, value: object) -> object:
        if value != "read-only":
            raise ValueError("Stage A only supports sandbox_mode='read-only'")
        return value


class EmptyEngineConfig(ExecutionContractModel):
    """Safe no-configuration schema for legacy generic test adapter registrations."""


class ExecutionConfig(ExecutionContractModel):
    """Publishable execution configuration with no client-controlled policy fields."""

    engine: EngineIdentity = Field(default_factory=lambda: EngineIdentity(**_DEFAULT_ENGINE))
    react: ReactConfig | None = Field(default_factory=ReactConfig)
    codex: CodexConfig | None = None
    # ``max_length`` is enforced before the ``after`` dedup validator below, so
    # an over-bound list that still contains duplicates is rejected outright;
    # deduplication is not expected to rescue oversized input.
    disabled_capabilities: tuple[CapabilityName, ...] = Field(default=(), max_length=11)

    @field_validator("disabled_capabilities", mode="after")
    @classmethod
    def deduplicate_disabled_capabilities(
        cls, value: tuple[CapabilityName, ...]
    ) -> tuple[CapabilityName, ...]:
        return tuple(dict.fromkeys(value))

    @model_validator(mode="after")
    def engine_config_matches_engine(self) -> Self:
        """Enforce exactly one engine-specific block, when that engine has one."""
        engine_id = self.engine.engine_id
        if engine_id == "react":
            if self.react is None:
                raise ValueError("react configuration is required for the react engine")
            if self.codex is not None:
                raise ValueError("codex configuration is only valid for the codex engine")
            return self
        if engine_id == "codex":
            if self.react is not None:
                raise ValueError("react configuration is only valid for the react engine")
            # Presence is enforced by the registered Codex config schema, which
            # requires ``version``; a missing block is rejected on publish.
            return self
        if self.react is not None or self.codex is not None:
            raise ValueError("react/codex configuration is only valid for its own engine")
        return self


def _validation_error(path: tuple[str, ...], message: str) -> ValidationError:
    return ValidationError.from_exception_data(
        "ExecutionConfig",
        [
            {
                "type": "value_error",
                "loc": path,
                "input": None,
                "ctx": {"error": ValueError(message)},
            }
        ],
    )


def _json_default(value: object) -> object:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, UUID):
        return str(value)
    raise TypeError("value is not JSON-compatible")


def _json_value(value: object) -> str:
    return json.dumps(value, default=_json_default, sort_keys=True, separators=(",", ":"))


def _alias_values_conflict(legacy: object, react: object) -> bool:
    """Compare two alias values on their canonical JSON form.

    A value that cannot be JSON-canonicalised cannot be proven equal, so the
    pair fails closed as a conflict. ``json.dumps`` can raise ``TypeError`` for
    unsupported types and ``ValueError`` for circular references or oversized
    ints; both mean "cannot prove equality" here, so both fail closed. This
    keeps in-process callers (scripts, seeds, tests) inside the ValidationError
    contract instead of letting a bare serialization error escape the
    normalizer.
    """

    try:
        return _json_value(legacy) != _json_value(react)
    except (TypeError, ValueError):
        return True


def execution_config_from_agent_config(value: Mapping[str, object]) -> ExecutionConfig:
    """Project one published Agent config onto the canonical ExecutionConfig.

    ``core_platform`` may not import the business ``AgentConfig`` (architecture
    gate), yet the Phase 3 startup snapshot has to pin the very same canonical
    configuration the publish path stored. The key set below is therefore exactly
    the set ``AgentConfig.normalize_execution`` consumes - the three engine keys,
    the ``react`` block, the optional ``codex`` block, the three legacy root React
    aliases and ``disabled_capabilities`` - and nothing else is read, so agent-level
    prompt, language, memory and tool keys cannot leak into an execution snapshot.

    Parity with ``AgentConfig.execution_config()`` is pinned by a test in both
    legacy-root-alias and ``react`` shapes; that is what keeps "one normalizer
    serves execution" (T3) true after this helper exists.
    """

    projected = {key: item for key, item in value.items() if key in _AGENT_CONFIG_EXECUTION_FIELDS}
    return normalize_execution_config(projected)


def normalize_execution_config(value: ExecutionConfig | Mapping[str, object]) -> ExecutionConfig:
    """Return a new canonical execution DTO without modifying the supplied object.

    The normalizer accepts the three historical root React fields as aliases. JSON
    validation is intentional: AgentConfig is persisted as JSONB, and strict UUID
    fields must accept their JSON string representation while still rejecting Python
    coercions such as a string integer for ``max_model_rounds``.
    """

    if isinstance(value, ExecutionConfig):
        value = value.model_dump(warnings=False)
    if not isinstance(value, Mapping):
        raise _validation_error((), "Execution configuration must be an object")

    supplied_react = value.get("react", {})
    supplied_engine = value.get("engine")
    # AgentConfig passes an already-typed EngineIdentity; the legacy alias
    # normalizer below reasons about the raw engine_id in either shape.
    if isinstance(supplied_engine, BaseModel):
        supplied_engine = supplied_engine.model_dump()
    if isinstance(supplied_engine, Mapping) and set(supplied_engine) - {
        "engine_id",
        "protocol_id",
        "adapter_version",
    }:
        raise _validation_error(("engine",), "Engine configuration contains unknown fields")
    explicit_non_react = (
        isinstance(supplied_engine, Mapping) and supplied_engine.get("engine_id") != "react"
    )
    non_react_defaults_only = all(
        value.get(field, default) == default
        for field, default in (
            ("model_profile_id", None),
            ("model_profile_version", None),
            ("max_model_rounds", 6),
        )
    )
    if explicit_non_react and "react" not in value and non_react_defaults_only:
        supplied_react = None
    if supplied_react is None and explicit_non_react and not non_react_defaults_only:
        raise _validation_error(
            ("react",),
            "legacy React fields are only valid for the react engine",
        )
    legacy_only_fields: set[str] = set()
    if supplied_react is None or isinstance(supplied_react, Mapping):
        react = dict(supplied_react or {}) if supplied_react is not None else None
        for field in _LEGACY_REACT_FIELDS:
            if react is None:
                break
            legacy_present = field in value
            react_present = field in react
            if (
                legacy_present
                and react_present
                and _alias_values_conflict(value[field], react[field])
            ):
                raise _validation_error(
                    ("react", field),
                    f"react.{field} conflicts with legacy {field}",
                )
            if legacy_present and not react_present:
                react[field] = value[field]
                legacy_only_fields.add(field)
    else:
        react = supplied_react

    canonical = {key: item for key, item in value.items() if key not in _LEGACY_REACT_FIELDS}
    canonical["engine"] = value.get("engine", _DEFAULT_ENGINE)
    canonical["react"] = react
    try:
        return ExecutionConfig.model_validate_json(_json_value(canonical))
    except ValidationError as exc:
        errors = []
        for error in exc.errors():
            location = tuple(error["loc"])
            if len(location) >= 2 and location[0] == "react" and location[1] in legacy_only_fields:
                error["loc"] = (location[1], *location[2:])
            elif (
                location == ("react",)
                and "react" not in value
                and any(field in value for field in _LEGACY_REACT_FIELDS)
            ):
                error["loc"] = ()
            errors.append(error)
        raise ValidationError.from_exception_data(exc.title, errors) from None
    except (TypeError, ValueError):
        raise _validation_error((), "Execution configuration is not JSON-compatible") from None
