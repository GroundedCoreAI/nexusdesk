"""The publish chain: version listing, publish, rollback, snapshot and diff.

These row-level state transitions share one transaction shape — lock the agent,
validate the config being promoted, write the version — so they live together.
A draft edit never enters this module; it belongs to ``AgentService``.
"""

from __future__ import annotations

import json

from agent_platform.business_capabilities.skill_library.agent_bindings import (
    SkillEngine,
    instruction_prompt,
    resolve_skill_refs,
    validate_skill_bindings,
)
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
)
from agent_platform.extension_contracts import BusinessScope

from .config_models import canonical_config_diff
from .global_resources import publication_config, resolve_resources


def catalog_tools(config):
    """Codex read tools are resolved by the private run-bound MCP listener."""
    names = config.tool_names
    if not config.codex:
        return names
    if len(names) != len(set(names)):
        raise DomainError("duplicate_tool_names")
    private = {
        "list_attachments",
        "get_attachment_info",
        "read_attachment",
        "search_attachment",
        "read_attachment_table",
    }
    return [name for name in names if name not in private]


def _check_app_server(config, app_server_ready: bool) -> None:
    if (
        config.codex
        and config.codex.protocol.value == "app_server"
        and (not app_server_ready or config.codex.version != "0.177.0")
    ):
        raise DomainError("codex_adapter_unavailable", 409)


class PublishingMixin:
    """Requires ``engine``, ``tools`` and the validation helpers on the host."""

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

    async def publish(
        self,
        tenant,
        actor,
        aid,
        revision,
        *,
        connection=None,
        app_server_ready: bool = False,
        persistent_cli_unavailable_reason: str | None = "persistent_session_disabled",
    ):
        scope_sql, scope_params = resource_scope_clause()
        async with transaction(self.engine, connection) as c:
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
            config = publication_config(config)
            _check_app_server(config, app_server_ready)
            await validate_skill_bindings(c, tenant, aid, config)
            if (
                config.codex
                and config.codex.session_mode == "persistent"
                and persistent_cli_unavailable_reason
            ):
                raise DomainError(persistent_cli_unavailable_reason, 409)
            self.validate_execution(config)
            await self.validate_model(tenant, config, c)
            await validate_wiki(c, tenant, config)
            # Issue #165 L1: validate the whole Codex credential chain before a
            # version is written, so a stale/out-of-scope reference can no longer
            # be published and only fail later as ``execution_error``.
            await self.validate_codex_credential(
                tenant, config, c, workspace_id=agent.get("workspace_id")
            )
            if agent["archived"]:
                raise DomainError("agent_archived", 409)
            tool_snapshot = await self.tools.resolve(tenant, catalog_tools(config), c)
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

    async def rollback(self, tenant, actor, aid, version, *, app_server_ready: bool = False):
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
            config = publication_config(config)
            _check_app_server(config, app_server_ready)
            await validate_skill_bindings(c, tenant, aid, config)
            self.validate_execution(config)
            await self.validate_model(tenant, config, c)
            await validate_wiki(c, tenant, config)
            await execute(
                c,
                "UPDATE agents SET published_version=:v,updated_at=now() WHERE id=:id",
                id=aid,
                v=version,
            )
            await audit(c, tenant, actor, "agent.rolled_back", aid, version=version)
            return {"agent_id": aid, "version": version}

    async def snapshot(
        self,
        tenant,
        aid,
        c,
        version=None,
        *,
        resource_query: str | None = None,
        resource_identity=None,
    ):
        scope_sql, scope_params = resource_scope_clause(alias="a")
        row = required(
            await one(
                c,
                """SELECT a.id,a.business_id,a.workspace_id,v.version AS published_version,a.archived,a.is_example,a.work_enabled,v.config,v.tool_snapshot FROM agents a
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
        config = self.parse_config(row["config"])
        if config.resource_mode == "global":
            if resource_query is None:
                raise DomainError("global_workspace_required", 409)
            scope = BusinessScope(
                tenant_id=tenant, business_id=row["business_id"], workspace_id=row["workspace_id"]
            )
            config = await resolve_resources(
                c, scope, config, self.tools, resource_query, resource_identity
            )
            specs = await self.tools.resolve(tenant, catalog_tools(config), c)
        else:
            current = await self.tools.resolve(tenant, catalog_tools(config), c)
            specs = row["tool_snapshot"] if row["tool_snapshot"] is not None else current
        self.validate_execution(config)
        await self.validate_model(tenant, config, c)
        refs = await resolve_skill_refs(c, tenant, aid, config)
        package = next((item for item in refs if item["package_id"]), None)
        pins = {}
        if package and SkillEngine.for_employee(config) == SkillEngine.REACT:
            pins["sandbox_pin"] = {
                "skill": package["skill_key"],
                "revision": package["version"],
                "digest": package["digest"],
            }
        return {
            **pins,
            "id": str(aid),
            "version": row["published_version"],
            "config": {
                **config.model_dump(mode="json"),
                "system_prompt": instruction_prompt(config.system_prompt, refs),
            },
            "tools": specs,
            # Rides along with the run config so the runtime can keep example
            # agents out of the memory extraction pipeline without a re-query.
            "is_example": row["is_example"],
            "work_enabled": row["work_enabled"],
        }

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


async def validate_wiki(c, tenant, config):
    ids = [kid for kid, mode in config.knowledge_strategies.items() if mode != "rag"]
    if not config.knowledge_strategies:
        return
    if (
        config.engine.engine_id != "react"
        or config.engine.protocol_id != "native"
        or "knowledge_search" not in config.tool_names
        or len(config.knowledge_base_ids) > 20
        or "tool_calling" in config.disabled_capabilities
    ):
        raise DomainError("wiki_agent_configuration_invalid", 409)
    scope, params = resource_scope_clause(alias="k")
    enrolled = await many(
        c,
        """SELECT k.id FROM knowledge_bases k
        JOIN knowledge_acl_enrollments e ON e.kb_id=k.id
        WHERE k.tenant_id=:tenant AND k.id=ANY(CAST(:ids AS uuid[]))"""
        + scope,
        tenant=tenant,
        ids=config.knowledge_base_ids,
        **params,
    )
    if enrolled and len(enrolled) != len(set(config.knowledge_base_ids)):
        raise DomainError("wiki_agent_mixed_acl", 409)
    if not ids:
        return
    ready = await many(
        c,
        """SELECT DISTINCT k.id FROM knowledge_bases k
        JOIN knowledge_wiki_settings s ON s.kb_id=k.id AND s.enabled
        JOIN knowledge_wiki_pages p ON p.kb_id=k.id
        JOIN knowledge_wiki_revisions r ON r.page_id=p.id AND r.version=p.published
        WHERE k.tenant_id=:tenant AND k.enabled AND k.id=ANY(CAST(:ids AS uuid[]))
        AND (r.valid_until IS NULL OR r.valid_until>=(now() AT TIME ZONE 'UTC')::date)
        AND EXISTS (SELECT 1 FROM knowledge_wiki_evidence e WHERE e.page_id=p.id AND e.version=p.published)
        AND NOT EXISTS (SELECT 1 FROM knowledge_wiki_evidence e
          LEFT JOIN knowledge_links l ON l.kb_id=k.id AND l.document_id=e.document_id
            AND l.published_version=e.published_version AND l.enabled
          LEFT JOIN knowledge_documents d ON d.id=l.document_id AND d.enabled AND d.processing<>'deleted'
            AND d.tenant_id=k.tenant_id AND d.workspace_id=k.workspace_id AND d.business_id=k.business_id
          LEFT JOIN knowledge_chunks ch ON ch.id=e.chunk_id AND ch.document_id=d.id
            AND ch.version=l.published_version AND ch.enabled
            AND encode(sha256(convert_to(ch.content,'UTF8')),'hex')=e.digest
          WHERE e.page_id=p.id AND e.version=p.published AND ch.id IS NULL)"""
        + scope,
        tenant=tenant,
        ids=ids,
        **params,
    )
    if len(ready) != len(ids):
        raise DomainError("wiki_agent_not_ready", 409)
