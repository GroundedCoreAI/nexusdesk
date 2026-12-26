"""AI employee persistence: drafts, the catalogue, and profile records.

Publishing (`publishing`), publish-time validation (`validation`) and the model
suggestion (`suggestions`) live in their own modules and are assembled here as
mixins. This module owns what is left: the row-level draft lifecycle and the
profile attached to it.

The value objects moved to `config_models` but are re-exported below, so the
twenty-odd existing `from ...agent_config.service import AgentConfig` sites stay
valid and there is still exactly one definition of each.
"""

from __future__ import annotations

import json
import logging
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from agent_platform.business_capabilities.skill_library.agent_bindings import (
    validate_skill_bindings,
)
from agent_platform.core_platform.agent_execution.registry import AdapterRegistry
from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    many,
    one,
    required,
    transaction,
)
from agent_platform.core_platform.platform_services.tenant_isolation.service import (
    resource_scope_clause,
    resource_scope_values,
)

from .classification import INDUSTRIES, TAGS
from .config_models import (
    MODEL_PROFILE_ENGINES,
    AgentConfig,
    AgentDraft,
    AgentProfilePatch,
    AgentProfileSuggest,
    canonical_config_diff,
)
from .global_resources import publication_config
from .publishing import PublishingMixin
from .suggestions import SuggestionMixin
from .validation import ValidationMixin, standalone_execution_registry

logger = logging.getLogger(__name__)

# Historical private names other modules and tests import. Aliased rather than
# copied, so there is one implementation.
_standalone_execution_registry = standalone_execution_registry

__all__ = [
    "MODEL_PROFILE_ENGINES",
    "AgentConfig",
    "AgentDraft",
    "AgentProfilePatch",
    "AgentProfileSuggest",
    "AgentService",
    "canonical_config_diff",
]


class AgentService(ValidationMixin, PublishingMixin, SuggestionMixin):
    def __init__(
        self,
        engine,
        tools,
        model_catalog=None,
        adapter_registry: AdapterRegistry | None = None,
    ):
        self.engine, self.tools, self.model_catalog = engine, tools, model_catalog
        self.adapter_registry = adapter_registry or standalone_execution_registry()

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

    async def create(self, tenant, actor, body, *, connection=None):
        self.validate_execution(body.config)
        scope_values = resource_scope_values()
        async with transaction(self.engine, connection) as c:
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
            await validate_skill_bindings(c, tenant, row["id"], publication_config(body.config))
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
            await validate_skill_bindings(c, tenant, aid, publication_config(body.config))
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
