"""Platform-level check registrations.

Capability-level checks (memory / knowledge / channel / open-platform queues and
business metrics) are registered by the application composition root, because
``core_platform`` must not depend on ``business_capabilities``.
"""

from agent_platform.core_platform.platform_services.monitoring.translations import messages

from . import collectors, resources
from .registry import Action, Cadence, Check, CheckKind, Registration, Severity
from .rules import JUDGES

OBSERVABILITY = Action(messages.text("open_observability"), "/observability")
MODEL_CONNECTIONS = Action(messages.text("view_model_connections"), "/models/connections")
MODEL_PROFILES = Action(messages.text("view_model_profiles"), "/models/profiles")


def _check(
    check_id: str,
    group: str,
    kind: CheckKind,
    severity: Severity,
    cadence: Cadence,
    title: str,
    action: Action,
    *,
    scoped: bool = True,
) -> Check:
    return Check(
        id=check_id,
        group=group,
        kind=kind,
        severity=severity,
        cadence=cadence,
        action=action,
        scoped=scoped,
        title=title,
    )


PLATFORM_REGISTRATIONS: tuple[Registration, ...] = (
    Registration(
        _check(
            "infra.pg.connection",
            "middleware",
            "required",
            "P0",
            "fast",
            messages.text("postgresql_connection"),
            Action(messages.text("view_system_status"), "/observability"),
            scoped=False,
        ),
        collectors.pg_connection,
        JUDGES["infra.pg.connection"],
    ),
    Registration(
        _check(
            "infra.pg.migration",
            "middleware",
            "required",
            "P0",
            "fast",
            messages.text("database_migration_version"),
            OBSERVABILITY,
            scoped=False,
        ),
        collectors.pg_migration,
        JUDGES["infra.pg.migration"],
    ),
    Registration(
        _check(
            "infra.pgvector",
            "middleware",
            "optional",
            "P1",
            "fast",
            messages.text("pgvector_extension"),
            OBSERVABILITY,
            scoped=False,
        ),
        collectors.pgvector,
        JUDGES["infra.pgvector"],
    ),
    Registration(
        _check(
            "infra.db.pool",
            "middleware",
            "required",
            "P1",
            "fast",
            messages.text("database_connection_pool"),
            OBSERVABILITY,
            scoped=False,
        ),
        collectors.db_pool,
        JUDGES["infra.db.pool"],
    ),
    Registration(
        _check(
            "infra.cpu.usage",
            "middleware",
            "required",
            "P2",
            "fast",
            messages.text("cpu_usage"),
            OBSERVABILITY,
            scoped=False,
        ),
        resources.cpu_usage,
        JUDGES["infra.cpu.usage"],
    ),
    Registration(
        _check(
            "infra.memory.usage",
            "middleware",
            "required",
            "P2",
            "fast",
            messages.text("memory_usage"),
            OBSERVABILITY,
            scoped=False,
        ),
        resources.memory_usage,
        JUDGES["infra.memory.usage"],
    ),
    Registration(
        _check(
            "infra.config.required",
            "middleware",
            "required",
            "P0",
            "fast",
            messages.text("required_settings"),
            OBSERVABILITY,
            scoped=False,
        ),
        collectors.required_config,
        JUDGES["infra.config.required"],
    ),
    Registration(
        _check(
            "infra.credential.resolve",
            "middleware",
            "conditional",
            "P0",
            "fast",
            messages.text("model_credentials"),
            MODEL_CONNECTIONS,
            scoped=False,
        ),
        collectors.credential_resolve,
        JUDGES["infra.credential.resolve"],
    ),
    Registration(
        _check(
            "integration.milvus",
            "middleware",
            "conditional",
            "P1",
            "integration",
            messages.text("milvus_availability"),
            Action(messages.text("view_knowledge_base_settings"), "/knowledge"),
            scoped=False,
        ),
        collectors.milvus,
        JUDGES["integration.milvus"],
    ),
    Registration(
        _check(
            "integration.object_storage",
            "middleware",
            "conditional",
            "P1",
            "integration",
            messages.text("object_storage"),
            Action(messages.text("view_knowledge_base_settings"), "/knowledge"),
            scoped=False,
        ),
        collectors.object_storage,
        JUDGES["integration.object_storage"],
    ),
    Registration(
        # Only legacy Office formats, scanned PDFs and OFD/CAJ archives need the
        # external parser; txt/md/csv/pdf/docx/pptx/xlsx are all parsed in-process,
        # so an unset parser URL is a capability choice, not an outage.
        _check(
            "integration.knowledge_parser",
            "middleware",
            "optional",
            "P2",
            "integration",
            messages.text("external_file_parsing_optional"),
            Action(messages.text("view_knowledge_base_settings"), "/knowledge"),
            scoped=False,
        ),
        collectors.knowledge_parser,
        JUDGES["integration.knowledge_parser"],
    ),
    Registration(
        _check(
            "model.chat.available",
            "models",
            "required",
            "P0",
            "fast",
            messages.text("available_chat_providers"),
            MODEL_PROFILES,
        ),
        collectors.model_chat_available,
        JUDGES["model.chat.available"],
    ),
    Registration(
        _check(
            "model.profile.capability",
            "models",
            "required",
            "P0",
            "fast",
            messages.text("model_capabilities_match_profile_requirements"),
            MODEL_PROFILES,
        ),
        collectors.model_profile_capability,
        JUDGES["model.profile.capability"],
    ),
    Registration(
        _check(
            "model.profile.consistency",
            "models",
            "required",
            "P0",
            "fast",
            messages.text("profile_reference_consistency"),
            MODEL_PROFILES,
        ),
        collectors.model_profile_consistency,
        JUDGES["model.profile.consistency"],
    ),
    Registration(
        _check(
            "model.probe.freshness",
            "models",
            "conditional",
            "P1",
            "fast",
            messages.text("model_provider_verification"),
            MODEL_CONNECTIONS,
        ),
        collectors.model_probe_freshness,
        JUDGES["model.probe.freshness"],
    ),
    Registration(
        _check(
            "model.success_rate",
            "models",
            "required",
            "P1",
            "business",
            messages.text("model_request_success_rate"),
            OBSERVABILITY,
        ),
        collectors.model_success_rate,
        JUDGES["model.success_rate"],
    ),
    Registration(
        _check(
            "model.error_class",
            "models",
            "required",
            "P1",
            "business",
            messages.text("model_error_types"),
            OBSERVABILITY,
        ),
        collectors.model_error_class,
        JUDGES["model.error_class"],
    ),
    Registration(
        _check(
            "model.latency",
            "models",
            "required",
            "P2",
            "business",
            messages.text("model_latency"),
            OBSERVABILITY,
        ),
        collectors.model_latency,
        JUDGES["model.latency"],
    ),
    Registration(
        _check(
            "model.quota",
            "models",
            "required",
            "P1",
            "fast",
            messages.text("model_concurrency_limit"),
            OBSERVABILITY,
        ),
        collectors.model_quota,
        JUDGES["model.quota"],
    ),
    Registration(
        _check(
            "worker.runtime.heartbeat",
            "queues",
            "required",
            "P1",
            "fast",
            messages.text("worker_heartbeat"),
            OBSERVABILITY,
        ),
        collectors.worker_heartbeat,
        JUDGES["worker.runtime.heartbeat"],
    ),
    Registration(
        _check(
            "queue.runtime",
            "queues",
            "required",
            "P1",
            "fast",
            messages.text("run_queue_backlog"),
            OBSERVABILITY,
        ),
        collectors.queue_runtime,
        JUDGES["queue.runtime"],
    ),
    Registration(
        _check(
            "runtime.lease_expired",
            "queues",
            "required",
            "P1",
            "fast",
            messages.text("expired_run_leases"),
            OBSERVABILITY,
        ),
        collectors.runtime_lease_expired,
        JUDGES["runtime.lease_expired"],
    ),
    Registration(
        _check(
            "monitor.scan",
            "queues",
            "required",
            "P1",
            "fast",
            messages.text("scanner_heartbeat"),
            OBSERVABILITY,
            scoped=False,
        ),
        collectors.monitor_scan,
        JUDGES["monitor.scan"],
    ),
)
