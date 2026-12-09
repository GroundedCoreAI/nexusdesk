import json
import logging
from collections.abc import Mapping
from typing import Literal, NoReturn
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from sqlalchemy.exc import IntegrityError

from agent_platform.core_platform.agent_execution.contracts.capabilities import EngineCapabilities
from agent_platform.core_platform.agent_execution.contracts.config import (
    CapabilityName,
    CodexConfig,
    EngineIdentity,
    ExecutionConfig,
    ReactConfig,
    normalize_execution_config,
)
from agent_platform.core_platform.agent_execution.contracts.errors import (
    ConfigurationError,
    ExecutionErrorCode,
)
from agent_platform.core_platform.agent_execution.registry import (
    AdapterDescriptor,
    AdapterRegistry,
    EngineDescriptor,
    EngineRegistry,
    ProtocolDescriptor,
    ProtocolRegistry,
)
from agent_platform.core_platform.platform_services.model_gateway.contracts import (
    ChatRequest,
    Message,
)
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    many,
    one,
    required,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    resource_scope_clause,
    resource_scope_values,
)

from .classification import INDUSTRIES, TAGS

logger = logging.getLogger(__name__)

# Engines whose configuration surface binds a platform model profile through the
# Gateway catalog. A CLI engine owns its provider and model inside its own config
# (09 stage-A design §3), and ``AgentConfig.normalize_execution`` already
# normalizes the legacy model aliases to ``None`` for it, so requiring a profile
# here would make every CLI-engine Agent unpublishable (P7 defect D-1). The set
# is explicit rather than "anything that is not react": a new engine has to opt
# out of the platform catalog deliberately.
MODEL_PROFILE_ENGINES: frozenset[str] = frozenset({"react"})


class AgentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    system_prompt: str = Field(min_length=1, max_length=16000)
    tool_names: list[str] = Field(default_factory=list, max_length=30)
    knowledge_base_ids: list[UUID] = Field(default_factory=list, max_length=30)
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


def _metadata_only_factory() -> NoReturn:
    raise AssertionError("metadata-only AgentService registry must not resolve adapters")


def _standalone_execution_registry() -> AdapterRegistry:
    """Provide strict React validation for isolated service tests and scripts.

    The React ``AdapterDescriptor`` below mirrors the production metadata in
    ``applications/platform_runtime/runtime_composition._build_execution_orchestrator``;
    ``test_react_descriptor_metadata_matches_between_standalone_and_production_registries``
    locks the two to stay field-identical.
    """

    engines = EngineRegistry()
    engines.register(EngineDescriptor(engine_id="react"))
    protocols = ProtocolRegistry()
    protocols.register(ProtocolDescriptor(protocol_id="native"))
    registry = AdapterRegistry(engines, protocols)
    registry.register(
        AdapterDescriptor(
            engine_id="react",
            protocol_id="native",
            adapter_version="v1",
            config_schema=ReactConfig,
            declared=EngineCapabilities(
                streaming=True,
                cancellation=True,
                tool_calling=True,
                native_events=True,
            ),
            probe_id="react-probe",
            policy_provider_id="react-policy",
            instruction_provider_id="react-native",
        ),
        _metadata_only_factory,
    )
    return registry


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
    """The short core fields the create wizard collects before asking for a draft."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    job_title: str = Field(default="", max_length=128)
    job_description: str = Field(default="", max_length=4000)


# The model must answer with a bare JSON object: the wizard pre-fills form fields from
# it, so prose or a fenced code block would have to be stripped by guesswork.
_SUGGEST_SYSTEM = (
    "你是企业 AI 员工配置助手。用户给出 AI 员工的名称、岗位名称和一句话岗位描述，"
    "你据此补全三项配置。严格只输出一个 JSON 对象，不要输出任何解释或代码块围栏。\n"
    "字段：\n"
    "- system_prompt：给该 AI 员工的行为指令，说明它扮演的角色、思考与回答方式，"
    "200 字以内，用第二人称。\n"
    "- job_description：完整的岗位职责说明，200 字以内。\n"
    "- work_scope：该员工负责处理的工作范围与边界，200 字以内。\n"
    "三项都必须用简体中文填写，不得为空。"
)


def _parse_suggestion(content: str) -> dict[str, str]:
    """Read the model's JSON answer, tolerating a fenced code block around it.

    Models routinely wrap JSON in ``` fences even when told not to. A malformed answer
    is a model failure rather than a client error, so it surfaces as
    ``model_suggestion_invalid`` and the wizard keeps the form editable.
    """
    text = content.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1] if "\n" in text else text
        text = text.rsplit("```", 1)[0]
    text = text.strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        text = text[start : end + 1]
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError):
        raise DomainError("model_suggestion_invalid", 502) from None
    if not isinstance(parsed, dict):
        raise DomainError("model_suggestion_invalid", 502)
    fields = {}
    for key in ("system_prompt", "job_description", "work_scope"):
        value = parsed.get(key)
        if not isinstance(value, str) or not value.strip():
            raise DomainError("model_suggestion_invalid", 502)
        fields[key] = value.strip()
    return fields


class AgentService:
    def __init__(
        self,
        engine,
        tools,
        model_catalog=None,
        adapter_registry: AdapterRegistry | None = None,
    ):
        self.engine, self.tools, self.model_catalog = engine, tools, model_catalog
        self.adapter_registry = adapter_registry or _standalone_execution_registry()

    @staticmethod
    def parse_config(value: Mapping[str, object]) -> AgentConfig:
        try:
            return AgentConfig.model_validate(value)
        except ValidationError:
            raise DomainError("execution_configuration_invalid", 409) from None

    def validate_execution(self, config: AgentConfig) -> None:
        try:
            self.adapter_registry.validate_config(config.execution_config())
        except ValidationError:
            raise DomainError("execution_configuration_invalid", 409) from None
        except ConfigurationError as exc:
            if exc.error.code == ExecutionErrorCode.INVALID_REQUEST:
                raise DomainError("execution_configuration_invalid", 409) from None
            raise DomainError("execution_engine_unavailable", 409) from None

    async def validate_codex_credential(
        self, tenant, config, c, *, workspace_id: str | None = None
    ) -> None:
        """Issue #165 L1: refuse to publish a broken Codex credential chain.

        Historically a stale, revoked, rotated-out or wrong-scope ``credential_ref``
        published cleanly and only failed at run time, where the Broker denial
        degraded to the opaque ``execution_error``. Resolve the effective reference
        (Gateway connection in the Q3 lane, the published Codex block in the
        legacy lane), then require an existing, active, codex-scoped record with
        at least one allowed workspace, and the Agent's own workspace when it is
        known. Only lifecycle metadata is selected — never ``encrypted_secret``.
        The stored reference is canonicalized from
        the DB row so a client cannot persist a look-alike value.
        """
        if config.engine.engine_id != "codex" or config.codex is None:
            return
        reference: object | None = config.codex.credential_ref
        if config.codex.model_profile_id is not None and self.model_catalog is not None:
            try:
                snapshot = await self.model_catalog.resolve(
                    tenant, config.codex.model_profile_id, config.codex.model_profile_version, c
                )
                routes = snapshot["routes"]
                connection = routes[0]["connection"] if routes else {}
                reference = connection.get("execution_credential_ref")
            except (DomainError, KeyError, TypeError, AttributeError, IndexError):
                raise DomainError("codex_credential_invalid", 409) from None
        if reference is None or not str(reference):
            raise DomainError("codex_credential_invalid", 409)
        try:
            ref_uuid = UUID(str(reference))
        except (ValueError, TypeError, AttributeError):
            raise DomainError("codex_credential_invalid", 409) from None
        row = await one(
            c,
            "SELECT credential_ref, status, allowed_engines, allowed_workspaces "
            "FROM execution_credentials WHERE credential_ref=:ref AND tenant_id=:t "
            "ORDER BY version DESC LIMIT 1",
            ref=ref_uuid,
            t=tenant,
        )
        if row is None:
            raise DomainError("codex_credential_invalid", 409)
        try:
            status = row["status"]
            engines = row["allowed_engines"]
            workspaces = row["allowed_workspaces"]
            if isinstance(engines, str):
                engines = json.loads(engines)
            if isinstance(workspaces, str):
                workspaces = json.loads(workspaces)
            engine_ids = [str(item) for item in engines]
            workspace_ids = list(workspaces)
            canonical_ref = str(UUID(str(row["credential_ref"])))
        except (KeyError, TypeError, ValueError, AttributeError):
            raise DomainError("codex_credential_invalid", 409) from None
        if status != "active" or "codex" not in engine_ids or not workspace_ids:
            raise DomainError("codex_credential_invalid", 409)
        if workspace_id and str(workspace_id) not in workspace_ids:
            raise DomainError("codex_credential_invalid", 409)
        # ``CodexConfig`` is frozen; replace the block through the mutable
        # business AgentConfig rather than bypassing pydantic immutability.
        config.codex = config.codex.model_copy(update={"credential_ref": canonical_ref})

    async def validate_model(self, tenant, config, c):
        # Q3: a Codex Agent may OPT IN to a ModelGateway chat profile. The pair
        # is optional so the legacy deployment-global lane stays publishable;
        # when bound, every route must be a tool-calling chat model (the Codex CLI
        # drives its turn with tools). React's MODEL_PROFILE_ENGINES requirement
        # below is deliberately unchanged.
        # Standalone/metadata-only services have no catalog. Skip the optional
        # Q3 profile branch instead of dereferencing None; the legacy lane below
        # still returns without requiring a profile.
        if (
            config.engine.engine_id == "codex"
            and config.codex is not None
            and config.codex.model_profile_id is not None
            and self.model_catalog is not None
        ):
            try:
                snapshot = await self.model_catalog.resolve(
                    tenant, config.codex.model_profile_id, config.codex.model_profile_version, c
                )
                routes = snapshot["routes"]
                valid = (
                    snapshot["spec"]["operation"] == "chat"
                    and bool(routes)
                    and all(route["model"]["tool_calling"] for route in routes)
                    # The pinned Codex CLI accepts only the Responses wire
                    # protocol; a connection still carrying ``chat`` (removed
                    # in Codex 0.169) would abort at run time.
                    and all(
                        (route.get("connection") or {}).get("codex_wire_api") in (None, "responses")
                        for route in routes
                    )
                )
            except (DomainError, KeyError, TypeError, AttributeError):
                # A missing/disabled profile version or a malformed snapshot is a
                # publish-time configuration error, not an internal exception.
                valid = False
            if not valid:
                raise DomainError("codex_model_profile_invalid", 409)
            return
        if config.engine.engine_id not in MODEL_PROFILE_ENGINES:
            # Nothing to resolve and nothing to compare: the engine's own
            # configuration selects the model, so no Gateway profile is part of
            # this Agent's contract. Any stray profile is already normalized
            # away, and inventing a requirement here would silently block
            # publish/rollback/snapshot for the whole engine.
            return
        if not config.model_profile_id:
            raise DomainError("agent_model_required", 409)
        if config.model_profile_id:
            snapshot = await self.model_catalog.resolve(
                tenant, config.model_profile_id, config.model_profile_version, c
            )
            if snapshot["spec"]["operation"] != "chat" or (
                config.tool_names
                and any(not r["model"]["tool_calling"] for r in snapshot["routes"])
            ):
                raise DomainError("agent_model_capability_mismatch")

    async def list(self, tenant, q="", include_archived=False):
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.connect() as c:
            return await many(
                c,
                "SELECT * FROM agents WHERE tenant_id=:t"
                + scope_sql
                + " AND (:archived OR NOT archived) AND (:q='' OR name ILIKE :pattern) ORDER BY created_at DESC LIMIT 200",
                t=tenant,
                archived=include_archived,
                q=q,
                pattern="%" + q + "%",
                **scope_params,
            )

    async def get(self, tenant, aid):
        scope_sql, scope_params = resource_scope_clause(alias="a")
        async with self.engine.connect() as c:
            return required(
                await one(
                    c,
                    """SELECT a.*, (to_jsonb(p) - ARRAY['agent_id','tenant_id']) ||
                         jsonb_build_object('department_name',d.external_id,'owner_name',u.name) AS profile
                       FROM agents a LEFT JOIN agent_profiles p
                         ON p.agent_id=a.id AND p.tenant_id=a.tenant_id
                       LEFT JOIN directory_nodes d ON d.tenant_id=p.tenant_id
                         AND d.namespace=p.department_namespace AND d.id=p.department_id
                       LEFT JOIN enterprise_users u ON u.tenant_id=p.tenant_id AND u.id=p.owner_id
                       WHERE a.tenant_id=:t"""
                    + scope_sql
                    + " AND a.id=:id",
                    t=tenant,
                    id=aid,
                    **scope_params,
                ),
                "agent_not_found",
            )

    async def profile_options(self, tenant: str) -> dict[str, object]:
        async with self.engine.connect() as c:
            departments = await many(
                c,
                """SELECT id, namespace, external_id FROM directory_nodes
                   WHERE tenant_id=:t AND kind='DEPARTMENT' AND active
                   ORDER BY namespace, external_id""",
                t=tenant,
            )
            owners = await many(
                c,
                """SELECT id, name FROM enterprise_users WHERE tenant_id=:t AND enabled
                   ORDER BY name, id""",
                t=tenant,
            )
        return {"departments": departments, "owners": owners}

    async def suggest_profile(
        self, tenant: str, gateway, name: str, job_title: str, job_description: str
    ) -> dict[str, str]:
        """Draft the long-form profile fields from the short ones the operator typed.

        The create wizard only asks for a name and a one-line job description; the
        behaviour prompt, the full job description and the work scope are generated
        here so the operator does not have to write them. Everything returned is a
        draft the wizard pre-fills and the operator may still edit — nothing is
        persisted by this call.

        The model is the tenant's first published ``chat`` profile whose published
        snapshot is backed by a real provider. Demo-protocol connections are skipped:
        they answer every prompt with a fixed placeholder, which can never satisfy the
        JSON contract below, so picking one would turn a working tenant into a
        permanent ``model_suggestion_invalid``.

        The protocol is read from ``gateway_profile_versions.snapshot`` rather than the
        live profile/model/connection rows: the gateway resolves a published version
        through that frozen snapshot, so a connection that was repointed after
        publishing must be judged by what the call will actually use. When no usable
        profile exists, ``model_profile_unavailable`` is raised so the wizard can tell
        the operator to configure the model gateway and fall back to manual entry.
        """
        async with self.engine.connect() as c:
            row = await one(
                c,
                """SELECT p.id, p.published_version FROM gateway_profiles p
                   JOIN gateway_profile_versions v
                     ON v.profile_id = p.id AND v.version = p.published_version
                   WHERE p.tenant_id=:t AND p.enabled AND p.published_version IS NOT NULL
                     AND p.spec->>'operation'='chat'
                     AND NOT EXISTS (
                       SELECT 1 FROM jsonb_array_elements(v.snapshot->'routes') route
                       WHERE route->'connection'->>'protocol' = 'demo'
                     )
                   ORDER BY p.created_at LIMIT 1""",
                t=tenant,
            )
        if not row:
            raise DomainError("model_profile_unavailable", 409)
        result = await gateway.invoke(
            tenant,
            row["id"],
            row["published_version"],
            ChatRequest(
                messages=[
                    Message(role="system", content=_SUGGEST_SYSTEM),
                    Message(
                        role="user",
                        content=json.dumps(
                            {
                                "name": name,
                                "job_title": job_title,
                                "job_description": job_description,
                            },
                            ensure_ascii=False,
                        ),
                    ),
                ]
            ),
        )
        return _parse_suggestion(result["payload"]["content"])

    async def _next_employee_no(self, c, tenant: str) -> str:
        """Allocate the next free ``EMP-####`` employee number for this tenant.

        Creating an AI employee must not require the operator to invent an employee
        number, so a missing one is allocated here. The advisory lock serialises
        concurrent creates inside the tenant; the unique index on
        ``agent_profiles.employee_no`` is still the final guard, and a caller that
        loses that race gets ``agent_employee_no_conflict`` and can retry.

        Numbers are derived from the existing rows rather than a sequence, so they
        stay contiguous with whatever the tenant already has (including numbers that
        were assigned by hand and do not match the ``EMP-`` shape).
        """
        await execute(c, "SELECT pg_advisory_xact_lock(71432020)")
        row = await one(
            c,
            """SELECT COALESCE(MAX(substring(employee_no from '[0-9]+$')::int), 0) AS seq
               FROM agent_profiles
               WHERE tenant_id=:t AND employee_no ~ '^[A-Za-z-]*[0-9]+$'""",
            t=tenant,
        )
        return f"EMP-{int(row['seq']) + 1:04d}"

    async def update_profile(
        self, tenant: str, actor: str, aid: UUID, patch: AgentProfilePatch
    ) -> dict[str, object]:
        scope_sql, scope_params = resource_scope_clause()
        try:
            async with self.engine.begin() as c:
                required(
                    await one(
                        c,
                        "SELECT id FROM agents WHERE tenant_id=:t AND id=:id"
                        + scope_sql
                        + " FOR UPDATE",
                        t=tenant,
                        id=aid,
                        **scope_params,
                    ),
                    "agent_not_found",
                )
                current = await one(
                    c,
                    "SELECT * FROM agent_profiles WHERE tenant_id=:t AND agent_id=:id",
                    t=tenant,
                    id=aid,
                )
                values = patch.model_dump()
                if current:
                    values.update(
                        {key: current[key] for key in values.keys() - patch.model_fields_set}
                    )
                # 统一以 AI 员工维度组织 agent：首次建档必须有工号。
                # 工号缺失时由后端自动分配（见 _next_employee_no），不再强制用户填写——
                # 创建向导只收核心信息，工号属于可后续在详情页调整的档案字段。
                # 已有档案的部分更新不强制，避免打断只改 work_scope 之类的调用。
                if not current and not values["employee_no"]:
                    values["employee_no"] = await self._next_employee_no(c, tenant)
                namespace, department = values["department_namespace"], values["department_id"]
                if (namespace is None) != (department is None):
                    raise DomainError("agent_profile_department_invalid", 422)
                department_changed = bool(
                    {"department_namespace", "department_id"} & patch.model_fields_set
                )
                if (
                    department_changed
                    and department
                    and not await one(
                        c,
                        """SELECT id FROM directory_nodes WHERE tenant_id=:t AND namespace=:namespace
                       AND id=:department AND kind='DEPARTMENT' AND active FOR SHARE""",
                        t=tenant,
                        namespace=namespace,
                        department=department,
                    )
                ):
                    raise DomainError("agent_profile_department_invalid", 422)
                if (
                    "owner_id" in patch.model_fields_set
                    and values["owner_id"]
                    and not await one(
                        c,
                        "SELECT id FROM enterprise_users WHERE tenant_id=:t AND id=:owner"
                        " AND enabled FOR SHARE",
                        t=tenant,
                        owner=values["owner_id"],
                    )
                ):
                    raise DomainError("agent_profile_owner_invalid", 422)
                row = await one(
                    c,
                    """INSERT INTO agent_profiles AS p
                       (tenant_id,agent_id,employee_no,job_title,job_description,
                        department_namespace,department_id,owner_id,work_scope,work_status)
                       VALUES (:t,:id,:employee_no,:job_title,:job_description,
                               :department_namespace,:department_id,:owner_id,:work_scope,:work_status)
                       ON CONFLICT (agent_id) DO UPDATE SET
                         employee_no=EXCLUDED.employee_no, job_title=EXCLUDED.job_title,
                         job_description=EXCLUDED.job_description, work_scope=EXCLUDED.work_scope,
                         department_namespace=EXCLUDED.department_namespace,
                         department_id=EXCLUDED.department_id, owner_id=EXCLUDED.owner_id,
                         work_status=EXCLUDED.work_status,
                         updated_at=now()
                       RETURNING (to_jsonb(p) - ARRAY['agent_id','tenant_id']) || jsonb_build_object(
                         'department_name', (
                           SELECT d.external_id FROM directory_nodes d WHERE d.tenant_id=p.tenant_id
                             AND d.namespace=p.department_namespace AND d.id=p.department_id
                         ),
                         'owner_name', (
                           SELECT u.name FROM enterprise_users u WHERE u.tenant_id=p.tenant_id
                             AND u.id=p.owner_id
                         )
                       ) AS profile""",
                    t=tenant,
                    id=aid,
                    **values,
                )
                await audit(c, tenant, actor, "agent.profile_updated", aid)
                return row["profile"]
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise DomainError("agent_employee_no_conflict", 409) from exc
            raise

    async def set_work_enabled(
        self, tenant: str, actor: str, aid: UUID, enabled: bool
    ) -> dict[str, bool]:
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.begin() as c:
            await execute(c, "SELECT pg_advisory_xact_lock(71432019)")
            row = required(
                await one(
                    c,
                    "UPDATE agents SET work_enabled=:enabled WHERE tenant_id=:t AND id=:id"
                    + scope_sql
                    + " RETURNING work_enabled",
                    t=tenant,
                    id=aid,
                    enabled=enabled,
                    **scope_params,
                ),
                "agent_not_found",
            )
            await audit(c, tenant, actor, "agent.work_enabled_updated", aid, enabled=enabled)
            return {"work_enabled": row["work_enabled"]}

    async def catalog(
        self,
        tenant,
        q="",
        include_archived=False,
        status="all",
        page=1,
        page_size=12,
        industries=None,
        tags=None,
        examples_only=False,
        created_by=None,
        department_id: UUID | None = None,
        team_id: UUID | None = None,
        archived_only=False,
    ):
        """Paged agent catalog.

        include_archived widens the result to archived rows as well;
        archived_only narrows it to archived rows exclusively (the console's
        「仅看已归档」 toggle). archived_only implies include_archived, so
        callers only need to pass archived_only=True.
        """
        include_archived = include_archived or archived_only
        scope_sql, scope_params = resource_scope_clause()
        where = (
            """tenant_id=:t AND (:archived OR NOT archived)
            AND (NOT :archived_only OR archived)
            AND (:q='' OR name ILIKE :pattern OR EXISTS (
                SELECT 1 FROM agent_profiles p WHERE p.agent_id=agents.id
                  AND p.tenant_id=agents.tenant_id AND p.employee_no ILIKE :pattern
            ))
            AND (:status='all' OR (:status='published' AND published_version IS NOT NULL)
                 OR (:status='unpublished' AND published_version IS NULL))
            AND (:all_industries OR industry=ANY(CAST(:industries AS text[])))
            AND (:all_tags OR tags && CAST(:tags AS text[]))
            AND (NOT :examples_only OR is_example)
            AND (:all_creators OR created_by=:creator)
            AND (CAST(:department AS uuid) IS NULL OR EXISTS (
              SELECT 1 FROM agent_profiles p WHERE p.tenant_id=agents.tenant_id
                AND p.agent_id=agents.id AND p.department_id=:department
            ))
            AND (CAST(:team AS uuid) IS NULL OR EXISTS (
              SELECT 1 FROM ai_team_members m WHERE m.tenant_id=agents.tenant_id
                AND m.agent_id=agents.id AND m.team_id=:team
            ))"""
            + scope_sql
        )
        params = {
            "t": tenant,
            "archived": include_archived,
            "archived_only": archived_only,
            "q": q,
            "pattern": "%" + q + "%",
            "status": status,
            "industries": [INDUSTRIES.get(v, v) for v in (industries or [])],
            "all_industries": not industries,
            "tags": [TAGS.get(v, v) for v in (tags or [])],
            "all_tags": not tags,
            "examples_only": examples_only,
            "all_creators": created_by is None,
            "creator": created_by or "",
            "department": department_id,
            "team": team_id,
            **scope_params,
        }
        async with self.engine.connect() as c:
            total = await one(c, "SELECT count(*) AS total FROM agents WHERE " + where, **params)
            items = await many(
                c,
                """SELECT agents.*,
                   (SELECT jsonb_build_object('employee_no',p.employee_no,'job_title',p.job_title,
                                              'job_description',p.job_description,
                                              'work_status',p.work_status,
                                              'department_name',d.external_id)
                    FROM agent_profiles p LEFT JOIN directory_nodes d ON d.tenant_id=p.tenant_id
                      AND d.namespace=p.department_namespace AND d.id=p.department_id
                    WHERE p.agent_id=agents.id AND p.tenant_id=agents.tenant_id) AS profile,
                   ARRAY(SELECT t.name FROM ai_team_members m JOIN ai_teams t ON t.id=m.team_id
                     WHERE m.agent_id=agents.id AND m.tenant_id=agents.tenant_id
                     ORDER BY t.name,t.id) AS team_names
                   FROM agents WHERE """
                + where
                + " ORDER BY created_at DESC,id DESC LIMIT :lim OFFSET :off",
                **params,
                lim=page_size,
                off=(page - 1) * page_size,
            )
            return {"items": items, "total": total["total"], "page": page, "page_size": page_size}

    async def create(self, tenant, actor, body):
        self.validate_execution(body.config)
        scope_values = resource_scope_values()
        async with self.engine.begin() as c:
            row = await one(
                c,
                """INSERT INTO agents(
                    id,tenant_id,business_id,workspace_id,name,description,draft,industry,tags,is_example,created_by
                )
                VALUES(
                    :id,:t,:business_id,:workspace_id,:name,:description,CAST(:draft AS jsonb),
                    :industry,:tags,:is_example,:creator
                ) RETURNING *""",
                id=uuid4(),
                t=tenant,
                **scope_values,
                name=body.name,
                description=body.description,
                draft=body.config.model_dump_json(),
                industry=body.industry,
                tags=list(dict.fromkeys(body.tags)),
                is_example=body.is_example,
                creator=actor,
            )
            await audit(c, tenant, actor, "agent.created", row["id"])
            return row

    async def update(self, tenant, actor, aid, body, revision):
        self.validate_execution(body.config)
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.begin() as c:
            # The FROM subquery snapshots the pre-update draft so the audit
            # record can carry the before/after values (FR-6/AC-11); it never
            # widens the match — the WHERE clause still owns id/tenant/revision.
            row = await one(
                c,
                """UPDATE agents SET name=:name,description=:description,draft=CAST(:draft AS jsonb),
                industry=CASE WHEN :set_industry THEN :industry ELSE industry END,
                tags=CASE WHEN :set_tags THEN CAST(:tags AS text[]) ELSE tags END,
                is_example=CASE WHEN :set_example THEN :is_example ELSE is_example END,
                draft_revision=draft_revision+1,updated_at=now()
                FROM (SELECT draft AS old_draft,name AS old_name,description AS old_description
                      FROM agents WHERE id=:id AND tenant_id=:t"""
                + scope_sql
                + """) old
                WHERE id=:id AND tenant_id=:t"""
                + scope_sql
                + """
                AND draft_revision=:revision RETURNING *, old.old_draft, old.old_name, old.old_description""",
                id=aid,
                t=tenant,
                name=body.name,
                description=body.description,
                draft=body.config.model_dump_json(),
                industry=body.industry,
                tags=list(dict.fromkeys(body.tags)),
                is_example=body.is_example,
                set_industry="industry" in body.model_fields_set,
                set_tags="tags" in body.model_fields_set,
                set_example="is_example" in body.model_fields_set,
                revision=revision,
                **scope_params,
            )
            if not row:
                raise DomainError("agent_missing_or_revision_conflict", 409)
            # Pop the snapshot columns so the API response keeps its old shape.
            old_draft = row.pop("old_draft") or {}
            old_values = {
                "name": row.pop("old_name"),
                "description": row.pop("old_description"),
            }
            # JSON-safe dump so UUID values (model_profile_id,
            # knowledge_base_ids) match the old JSONB draft shape and the
            # audit details stay json.dumps-able (AC-11).
            new_draft = body.config.model_dump(mode="json")
            try:
                config_changes = canonical_config_diff(old_draft, new_draft)
            except ValidationError:
                # Historical rows can carry drafts written before the strict
                # contract (e.g. migration seeds storing '{}'). The submitted
                # config already passed the parse and execution gates, so a
                # baseline that cannot be read must not 500 the save nor
                # block repairs with a 409: degrade the audit to an empty
                # field diff. The exception text is not logged because
                # drafts can contain customer-adjacent content.
                logger.warning(
                    "agent.updated audit diff skipped for agent %s: stored draft is not parseable",
                    aid,
                )
                config_changes = []
            changes = {
                change["field"]: {"from": change["published"], "to": change["draft"]}
                for change in config_changes
            }
            # description 已不再对前端暴露（统一以 agent_profiles.job_description 表达职责），
            # 从差异对比中去掉，避免产出 from:'' to:'' 之类的噪音。
            for field in ("name",):
                if old_values[field] != getattr(body, field):
                    changes[field] = {
                        "from": old_values[field],
                        "to": getattr(body, field),
                    }
            await audit(
                c,
                tenant,
                actor,
                "agent.updated",
                aid,
                revision=row["draft_revision"],
                changes=changes,
            )
            return row

    async def versions(self, tenant, aid):
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.connect() as c:
            required(
                await one(
                    c,
                    "SELECT id FROM agents WHERE id=:id AND tenant_id=:t" + scope_sql,
                    id=aid,
                    t=tenant,
                    **scope_params,
                )
            )
            return await many(
                c, "SELECT * FROM agent_versions WHERE agent_id=:id ORDER BY version DESC", id=aid
            )

    async def publish(self, tenant, actor, aid, revision):
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.begin() as c:
            agent = required(
                await one(
                    c,
                    "SELECT * FROM agents WHERE id=:id AND tenant_id=:t"
                    + scope_sql
                    + " FOR UPDATE",
                    id=aid,
                    t=tenant,
                    **scope_params,
                )
            )
            if agent["draft_revision"] != revision:
                raise DomainError("draft_revision_conflict", 409)
            config = self.parse_config(agent["draft"])
            self.validate_execution(config)
            await self.validate_model(tenant, config, c)
            # Issue #165 L1: validate the whole Codex credential chain before a
            # version is written, so a stale/out-of-scope reference can no longer
            # be published and only fail later as ``execution_error``.
            await self.validate_codex_credential(
                tenant, config, c, workspace_id=agent.get("workspace_id")
            )
            if agent["archived"]:
                raise DomainError("agent_archived", 409)
            tool_snapshot = await self.tools.resolve(tenant, config.tool_names, c)
            for kid in config.knowledge_base_ids:
                if not await one(
                    c,
                    "SELECT id FROM knowledge_bases WHERE id=:id AND tenant_id=:t"
                    + scope_sql
                    + " AND enabled",
                    id=kid,
                    t=tenant,
                    **scope_params,
                ):
                    raise DomainError("knowledge_base_unavailable")
            version = (
                await one(
                    c,
                    "SELECT COALESCE(max(version),0)+1 AS n FROM agent_versions WHERE agent_id=:id",
                    id=aid,
                )
            )["n"]
            await execute(
                c,
                "INSERT INTO agent_versions(agent_id,version,config,tool_snapshot) VALUES(:id,:v,CAST(:config AS jsonb),CAST(:tools AS jsonb))",
                id=aid,
                v=version,
                config=config.model_dump_json(),
                tools=json.dumps(tool_snapshot),
            )
            await execute(
                c,
                "UPDATE agents SET published_version=:v,updated_at=now() WHERE id=:id",
                id=aid,
                v=version,
            )
            await audit(c, tenant, actor, "agent.published", aid, version=version)
            return {"agent_id": aid, "version": version}

    async def rollback(self, tenant, actor, aid, version):
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.begin() as c:
            required(
                await one(
                    c,
                    "SELECT id FROM agents WHERE id=:id AND tenant_id=:t"
                    + scope_sql
                    + " FOR UPDATE",
                    id=aid,
                    t=tenant,
                    **scope_params,
                )
            )
            target = required(
                await one(
                    c,
                    "SELECT version,config FROM agent_versions WHERE agent_id=:id AND version=:v",
                    id=aid,
                    v=version,
                )
            )
            config = self.parse_config(target["config"])
            self.validate_execution(config)
            await self.validate_model(tenant, config, c)
            await execute(
                c,
                "UPDATE agents SET published_version=:v,updated_at=now() WHERE id=:id",
                id=aid,
                v=version,
            )
            await audit(c, tenant, actor, "agent.rolled_back", aid, version=version)
            return {"agent_id": aid, "version": version}

    async def snapshot(self, tenant, aid, c, version=None):
        scope_sql, scope_params = resource_scope_clause(alias="a")
        row = required(
            await one(
                c,
                """SELECT a.id,v.version AS published_version,a.archived,a.is_example,a.work_enabled,v.config,v.tool_snapshot FROM agents a
            LEFT JOIN agent_versions v ON v.agent_id=a.id AND v.version=COALESCE(CAST(:version AS integer),a.published_version)
            WHERE a.id=:id AND a.tenant_id=:t"""
                + scope_sql,
                id=aid,
                t=tenant,
                version=version,
                **scope_params,
            ),
            "agent_not_found",
        )
        if not row["config"]:
            raise DomainError("agent_not_published", 409)
        if row["archived"]:
            raise DomainError("agent_archived", 409)
        current = await self.tools.resolve(tenant, row["config"]["tool_names"], c)
        specs = row["tool_snapshot"] if row["tool_snapshot"] is not None else current
        config = self.parse_config(row["config"])
        self.validate_execution(config)
        await self.validate_model(tenant, config, c)
        return {
            "id": str(aid),
            "version": row["published_version"],
            "config": config.model_dump(mode="json"),
            "tools": specs,
            # Rides along with the run config so the runtime can keep example
            # agents out of the memory extraction pipeline without a re-query.
            "is_example": row["is_example"],
            "work_enabled": row["work_enabled"],
        }

    async def archive(self, tenant, actor, aid, archived, revision):
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.begin() as c:
            row = await one(
                c,
                "UPDATE agents SET archived=:a,draft_revision=draft_revision+1,updated_at=now() "
                "WHERE id=:id AND tenant_id=:t" + scope_sql + " AND draft_revision=:r RETURNING *",
                id=aid,
                t=tenant,
                a=archived,
                r=revision,
                **scope_params,
            )
            if not row:
                raise DomainError("agent_revision_conflict", 409)
            await audit(c, tenant, actor, "agent.archived" if archived else "agent.restored", aid)
            return row

    async def delete(self, tenant, actor, aid, revision):
        scope_sql, scope_params = resource_scope_clause()
        async with self.engine.begin() as c:
            # Same admission/conversation lock order as customer message submission.
            await execute(c, "SELECT pg_advisory_xact_lock(71432019)")
            agent = required(
                await one(
                    c,
                    "SELECT * FROM agents WHERE id=:id AND tenant_id=:t"
                    + scope_sql
                    + " FOR UPDATE",
                    id=aid,
                    t=tenant,
                    **scope_params,
                ),
                "agent_not_found",
            )
            if agent["draft_revision"] != revision:
                raise DomainError("agent_revision_conflict", 409)
            if not agent["archived"]:
                raise DomainError("agent_must_be_archived", 409)
            if await one(
                c,
                "SELECT team_id FROM ai_team_members WHERE tenant_id=:t AND agent_id=:id LIMIT 1",
                t=tenant,
                id=aid,
            ):
                raise DomainError("agent_has_team_memberships", 409)
            application_scope_sql, application_scope_params = resource_scope_clause(alias="sa")
            if await one(
                c,
                "SELECT sa.id FROM service_applications sa WHERE sa.agent_id=:id"
                + application_scope_sql
                + " LIMIT 1",
                id=aid,
                **application_scope_params,
            ):
                raise DomainError("agent_referenced_by_service_applications", 409)
            if await one(
                c, "SELECT id FROM evaluation_cases WHERE agent_id=:id LIMIT 1", id=aid
            ) or await one(
                c, "SELECT id FROM evaluation_reports WHERE agent_id=:id LIMIT 1", id=aid
            ):
                raise DomainError("agent_referenced_by_evaluations", 409)
            conversations = await many(
                c,
                "SELECT id,mode FROM runtime_conversations WHERE agent_id=:id ORDER BY id FOR UPDATE",
                id=aid,
            )
            if await one(
                c,
                """SELECT r.id FROM runtime_runs r
                JOIN runtime_conversations v ON v.id=r.conversation_id
                WHERE v.agent_id=:id AND r.status IN ('queued','running') LIMIT 1""",
                id=aid,
            ):
                raise DomainError("agent_has_active_runs", 409)
            if any(row["mode"] in {"waiting", "human"} for row in conversations) or await one(
                c,
                """SELECT h.id FROM handoffs h JOIN runtime_conversations v ON v.id=h.conversation_id
                WHERE v.agent_id=:id AND h.status IN ('waiting','active') LIMIT 1""",
                id=aid,
            ):
                raise DomainError("agent_has_open_handoffs", 409)
            if await one(
                c,
                """SELECT a.id FROM pending_actions a
                JOIN runtime_conversations v ON v.id=a.conversation_id
                WHERE v.agent_id=:id AND a.status='pending' AND a.expires_at>now() LIMIT 1""",
                id=aid,
            ):
                raise DomainError("agent_has_pending_actions", 409)
            snapshot = {
                "id": str(aid),
                "name": agent["name"],
                "published_version": agent["published_version"],
            }
            await execute(
                c,
                """UPDATE runtime_conversations SET agent_id=NULL, mode='closed',
                deleted_agent=CAST(:snapshot AS jsonb) WHERE agent_id=:id""",
                snapshot=json.dumps(snapshot),
                id=aid,
            )
            await execute(c, "DELETE FROM agent_versions WHERE agent_id=:id", id=aid)
            await execute(c, "DELETE FROM agents WHERE id=:id AND tenant_id=:t", id=aid, t=tenant)
            await audit(
                c,
                tenant,
                actor,
                "agent.deleted",
                aid,
                name=agent["name"],
                revision=revision,
                preserved_conversations=len(conversations),
            )
            return {"deleted": True, "id": aid, "preserved_conversations": len(conversations)}

    async def diff(self, tenant, aid, version):
        scope_sql, scope_params = resource_scope_clause(alias="a")
        async with self.engine.connect() as c:
            row = required(
                await one(
                    c,
                    "SELECT a.draft,v.config FROM agents a JOIN agent_versions v ON v.agent_id=a.id AND v.version=:v WHERE a.id=:id AND a.tenant_id=:t"
                    + scope_sql,
                    id=aid,
                    t=tenant,
                    v=version,
                    **scope_params,
                )
            )
            published = self.parse_config(row["config"])
            draft = self.parse_config(row["draft"])
            self.validate_execution(published)
            self.validate_execution(draft)
            return {
                "version": version,
                "changes": canonical_config_diff(row["config"], row["draft"]),
            }
