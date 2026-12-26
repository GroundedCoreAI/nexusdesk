"""Allowlisted, tenant-scoped overrides. Deployment secrets never enter the catalogue."""

import json
from contextvars import ContextVar
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, create_model
from sqlalchemy.ext.asyncio import AsyncEngine

from agent_platform.core_platform.platform_services.persistence.store import (
    DomainError,
    audit,
    execute,
    many,
    one,
)

from .settings import Settings


class General(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, str_strip_whitespace=True, str_min_length=1, str_max_length=60
    )
    name: str = "NexusDesk"
    language: Literal["zh-CN", "zh-TW", "en", "hi"] = "zh-CN"
    timezone: Literal["Asia/Shanghai", "UTC", "Asia/Kolkata"] = "Asia/Shanghai"
    showVersion: bool = True
    assistant: bool = True
    assistantAgentId: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$"
    )
    announcements: bool = True
    incidents: bool = True
    sessionReminder: bool = True
    compactDates: bool = False


FIELDS = {
    "conversation": [
        "history_turns",
        "max_model_rounds",
        "max_tool_calls",
        "tool_concurrency",
        "queue_timeout_seconds",
        "run_timeout_seconds",
    ],
    "skill": [
        "skill_test_timeout_seconds",
        "skill_test_max_input_chars",
        "skill_test_max_output_chars",
    ],
    "retention": [
        "memory_injection_log_retention_days",
        "monitor_notification_retention_days",
        "monitor_scan_retention_days",
        "monitor_prune_interval_seconds",
        "execution_event_retention_days",
        "execution_workdir_retention_seconds",
        "execution_workdir_failed_retention_seconds",
    ],
    "memory": [
        "memory_alert_cooldown_minutes",
        "memory_alert_pending_task_max_age_minutes",
        "memory_alert_pending_backlog_threshold",
        "memory_alert_vector_fallback_rate",
        "memory_extract_recent_messages",
        "memory_extract_debounce_seconds",
        "memory_confidence_auto",
        "memory_confidence_pending",
        "memory_inject_max_items",
        "memory_event_inject_max",
        "memory_flag_inject_max",
        "memory_reinforce_sample_rate",
        "summary_max_input_messages",
        "summary_max_output_chars",
    ],
    "monitor": [
        "monitor_" + name
        for name in [
            "fast_interval_seconds",
            "business_interval_seconds",
            "integration_interval_seconds",
            "model_probe_interval_seconds",
            "daily_interval_seconds",
            "p0_confirm_rounds",
            "p1_confirm_rounds",
            "p2_confirm_rounds",
            "recover_rounds",
            "reminder_minutes",
            "pg_latency_warn_ms",
            "pool_warn_ratio",
            "pool_fail_ratio",
            "cpu_warn_ratio",
            "cpu_fail_ratio",
            "memory_warn_ratio",
            "memory_fail_ratio",
            "queue_warn_age_seconds",
            "queue_fail_age_seconds",
            "worker_heartbeat_timeout_seconds",
            "probe_warn_age_minutes",
            "probe_fail_age_minutes",
            "model_success_warn_ratio",
            "model_success_fail_ratio",
            "model_error_warn_ratio",
            "model_latency_warn_ratio",
            "model_latency_fail_ratio",
            "quota_warn_ratio",
            "quota_fail_ratio",
            "run_failure_warn_ratio",
            "run_failure_fail_ratio",
            "tool_failure_warn_ratio",
            "tool_failure_fail_ratio",
            "handoff_warn_age_seconds",
            "handoff_fail_age_seconds",
        ]
    ],
}
MODELS = {
    group: create_model(
        group,
        __config__=ConfigDict(extra="forbid", strict=True, allow_inf_nan=False),
        **{
            key: (Settings.model_fields[key].annotation, Settings.model_fields[key]) for key in keys
        },
    )
    for group, keys in FIELDS.items()
}
MODELS["general"] = General


def defaults(settings, group):
    if group not in MODELS:
        raise DomainError("unknown_settings_group", 404)
    return (
        General().model_dump()
        if group == "general"
        else {k: getattr(settings, k) for k in FIELDS[group]}
    )


def checked(settings, group, overrides):
    base = defaults(settings, group)
    try:
        values = MODELS[group].model_validate(base | overrides).model_dump()
    except ValidationError:
        raise DomainError("invalid_settings", 422) from None
    if group == "conversation" and overrides.get("queue_timeout_seconds", 0) > 2147483647:
        raise DomainError("invalid_settings", 422)
    if group == "memory" and values["memory_confidence_pending"] > values["memory_confidence_auto"]:
        raise DomainError("invalid_threshold_order", 422)
    for key, value in values.items():
        other = key.replace("_warn_", "_fail_")
        if other == key or other not in values:
            continue
        invalid = value <= values[other] if "model_success" in key else value >= values[other]
        if invalid:
            raise DomainError("invalid_threshold_order", 422)
    return values


_ASSISTANT_FIELDS = {"assistant", "assistantAgentId"}
_BINDINGS = "_workspace_assistants"


def _workspace_key(scope):
    if scope is None or (scope.business_id, scope.workspace_id) == ("customer-service", "default"):
        return None
    return json.dumps([scope.business_id, scope.workspace_id], separators=(",", ":"))


def visible_overrides(group: str, stored: dict, scope=None) -> dict:
    if group != "general":
        return stored
    result = stored.copy()
    bindings = result.pop(_BINDINGS, {})
    key = _workspace_key(scope)
    if key is not None:
        for field in _ASSISTANT_FIELDS:
            result.pop(field, None)
        result.update(bindings.get(key, {}))
    return result


def _merge_overrides(group, stored, visible, scope):
    if group != "general":
        return visible
    result = visible.copy()
    bindings = stored.get(_BINDINGS, {}).copy()
    key = _workspace_key(scope)
    if key is not None:
        binding = {field: result.pop(field) for field in _ASSISTANT_FIELDS if field in result}
        if binding:
            bindings[key] = binding
        else:
            bindings.pop(key, None)
        result.update({field: stored[field] for field in _ASSISTANT_FIELDS if field in stored})
    if bindings:
        result[_BINDINGS] = bindings
    return result


async def read_group(conn, settings, group, scope=None):
    base = defaults(settings, group)
    row = await one(
        conn,
        "SELECT version,overrides FROM system_settings WHERE tenant_id=:t AND group_key=:g",
        t=settings.tenant_id,
        g=group,
    ) or {"version": 0, "overrides": {}}
    row = {**row, "overrides": visible_overrides(group, row["overrides"], scope)}
    fields = MODELS[group].model_json_schema()["properties"]
    if group == "conversation":
        fields["tool_concurrency"]["maximum"] = settings.tool_concurrency
        fields["queue_timeout_seconds"]["maximum"] = 2147483647
    return {
        **row,
        "values": checked(settings, group, row["overrides"]),
        "defaults": base,
        "fields": fields,
    }


async def change(engine, settings, group, actor, version, operation, values, target, *, scope=None):
    defaults(settings, group)
    params = {"t": settings.tenant_id, "g": group}
    async with engine.begin() as conn:
        await execute(
            conn,
            "INSERT INTO system_settings(tenant_id,group_key) VALUES (:t,:g) ON CONFLICT DO NOTHING",
            **params,
        )
        row = await one(
            conn,
            "SELECT version,overrides FROM system_settings WHERE tenant_id=:t AND group_key=:g FOR UPDATE",
            **params,
        )
        if row["version"] != version:
            raise DomainError("settings_conflict", 409)
        if operation == "rollback":
            prior = await one(
                conn,
                """SELECT overrides FROM system_setting_revisions
                WHERE tenant_id=:t AND group_key=:g AND version=:v""",
                **params,
                v=target,
            )
            if not prior:
                raise DomainError("unknown_settings_revision", 404)
            overrides = visible_overrides(group, prior["overrides"], scope)
        elif operation == "reset":
            overrides = {}
        else:
            overrides = visible_overrides(group, row["overrides"], scope) | values
            if overrides.keys() - MODELS[group].model_fields.keys():
                raise DomainError("invalid_settings", 422)
            overrides = {k: v for k, v in overrides.items() if v is not None}
        checked(settings, group, overrides)
        if (
            group == "general"
            and overrides.get("assistantAgentId")
            and (operation == "rollback" or "assistantAgentId" in values)
            and not await one(
                conn,
                """SELECT id FROM agents WHERE tenant_id=:tenant
                AND business_id=:business AND workspace_id=:workspace
                AND id=CAST(:aid AS uuid) AND work_enabled AND NOT archived
                AND published_version IS NOT NULL""",
                tenant=settings.tenant_id,
                aid=overrides["assistantAgentId"],
                business=scope.business_id if scope else None,
                workspace=scope.workspace_id if scope else None,
            )
        ):
            raise DomainError("assistant_unavailable", 409)
        if (
            group == "conversation"
            and overrides.get("tool_concurrency", 0) > settings.tool_concurrency
        ):
            raise DomainError("invalid_settings", 422)
        overrides = _merge_overrides(group, row["overrides"], overrides, scope)
        if overrides != row["overrides"]:
            params.update(v=version + 1, data=json.dumps(overrides))
            await execute(
                conn,
                """UPDATE system_settings SET overrides=CAST(:data AS jsonb),version=:v
                WHERE tenant_id=:t AND group_key=:g""",
                **params,
            )
            await execute(
                conn,
                """INSERT INTO system_setting_revisions
                (tenant_id,group_key,version,overrides,actor,operation)
                VALUES (:t,:g,:v,CAST(:data AS jsonb),:actor,:op)""",
                **params,
                actor=actor,
                op=operation,
            )
            await audit(
                conn,
                settings.tenant_id,
                actor,
                "settings." + operation,
                group,
                version=version + 1,
                target=target,
            )
        return await read_group(conn, settings, group, scope)


_current = ContextVar("managed_settings", default=None)


def effective(settings):
    bound = _current.get()
    if bound and bound[0] is settings:
        return bound[1]
    return settings


async def settings_table_present(conn) -> bool:
    """Whether tenant-scoped settings have been migrated into this schema.

    Runtime paths can execute against a pre-0100 schema during a rolling
    migration, a rollback window, or migration compatibility tests (which
    deliberately migrate a database back to an older revision and then drive
    current code against it). In that case the table does not exist yet and
    callers must fall back to the deployment defaults in Settings instead of
    failing the operation with an undefined-table error.
    """
    row = await one(conn, "SELECT to_regclass('system_settings') IS NOT NULL AS present")
    return bool(row and row["present"])


async def tenant_overrides(conn, tenant, group):
    if not await settings_table_present(conn):
        return {}
    row = await one(
        conn,
        "SELECT overrides FROM system_settings WHERE tenant_id=:t AND group_key=:g",
        t=tenant,
        g=group,
    )
    if not row:
        return {}
    values = MODELS[group].model_validate(visible_overrides(group, row["overrides"]))
    return values.model_dump(exclude_unset=True)


async def load(engine, settings, groups):
    if not isinstance(engine, AsyncEngine):
        return settings
    async with engine.connect() as conn:
        rows = await many(
            conn,
            """SELECT group_key,overrides FROM system_settings
            WHERE tenant_id=:t AND group_key=ANY(CAST(:groups AS text[]))""",
            t=settings.tenant_id,
            groups=list(groups),
        )
    values = {}
    for row in rows:
        group = row["group_key"]
        overrides = visible_overrides(group, row["overrides"])
        checked(settings, group, overrides)
        values.update(overrides)
    return settings.model_copy(update=values) if values else settings


async def bind_snapshot(engine, settings, groups):
    snapshot = await load(engine, settings, groups)
    return _current.set((settings, snapshot))


def reset_snapshot(token):
    _current.reset(token)


async def scoped(engine, settings, groups, action):
    token = await bind_snapshot(engine, settings, groups)
    try:
        return await action()
    finally:
        _current.reset(token)
