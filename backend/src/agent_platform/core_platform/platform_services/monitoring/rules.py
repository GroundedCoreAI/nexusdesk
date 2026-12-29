"""Status judgements for platform checks.

Pure functions only: no I/O, no clock except what the collector already put in
the sample, and every threshold comes from ``Settings``. That keeps the truth
tables cheap to test and makes the numbers tunable without a code change.
"""

from agent_platform.core_platform.platform_services.monitoring.translations import messages

from ..platform_settings.settings import Settings
from .registry import Judgment


def _float(value: object, default: float = 0.0) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _ratio(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def judge_pg_connection(sample: dict, settings: Settings) -> Judgment:
    latency = int(_float(sample.get("latency_ms")))
    limit = settings.monitor_pg_latency_warn_ms
    if latency > limit:
        return Judgment(
            "warn",
            messages.text("database_queries_are_slow"),
            {"latency_ms": latency, "threshold": limit},
        )
    return Judgment(
        "pass", messages.text("database_connection_is_healthy"), {"latency_ms": latency}
    )


def judge_pg_migration(sample: dict, settings: Settings) -> Judgment:
    evidence = {
        "revision": sample.get("revision", ""),
        "heads": ",".join(sample.get("heads") or []),
    }
    if sample.get("multi_head"):
        return Judgment("fail", messages.text("multiple_migration_heads_detected"), evidence)
    if sample.get("behind"):
        return Judgment("fail", messages.text("database_migrations_are_behind_the_code"), evidence)
    return Judgment("pass", messages.text("database_migrations_are_up_to_date"), evidence)


def judge_pgvector(sample: dict, settings: Settings) -> Judgment:
    version = sample.get("version", "")
    if not sample.get("installed"):
        return Judgment(
            "warn",
            messages.text("pgvector_is_missing_vector_search_falls_back_to_keyword_search"),
            {},
        )
    return Judgment("pass", messages.text("pgvector_is_available"), {"version": version})


def judge_db_pool(sample: dict, settings: Settings) -> Judgment:
    ratio = _ratio(_float(sample.get("checked_out")), _float(sample.get("capacity")))
    evidence = {"checked_out": sample.get("checked_out"), "capacity": sample.get("capacity")}
    if ratio >= settings.monitor_pool_fail_ratio:
        return Judgment(
            "fail",
            messages.text("database_connection_pool_exhausted"),
            {**evidence, "ratio": round(ratio, 3)},
        )
    if ratio >= settings.monitor_pool_warn_ratio:
        return Judgment(
            "warn",
            messages.text("database_connection_pool_usage_is_high"),
            {**evidence, "ratio": round(ratio, 3)},
        )
    return Judgment("pass", messages.text("database_connection_pool_is_healthy"), evidence)


def _judge_capacity(sample: dict, label: str, warn_ratio: float, fail_ratio: float) -> Judgment:
    """Shared host-capacity judgement: warn and fail are both upper bounds."""

    percent = _float(sample.get("percent"))
    evidence = {
        "percent": round(percent, 1),
        "warn_threshold": round(warn_ratio * 100),
        "fail_threshold": round(fail_ratio * 100),
        "source": sample.get("source", ""),
    }
    if percent >= fail_ratio * 100:
        return Judgment("fail", label + messages.text("is_critically_high"), evidence)
    if percent >= warn_ratio * 100:
        return Judgment("warn", label + messages.text("is_high"), evidence)
    return Judgment("pass", label + messages.text("is_normal"), evidence)


def judge_cpu_usage(sample: dict, settings: Settings) -> Judgment:
    return _judge_capacity(
        sample,
        messages.text("cpu_usage"),
        settings.monitor_cpu_warn_ratio,
        settings.monitor_cpu_fail_ratio,
    )


def judge_memory_usage(sample: dict, settings: Settings) -> Judgment:
    return _judge_capacity(
        sample,
        messages.text("memory_usage"),
        settings.monitor_memory_warn_ratio,
        settings.monitor_memory_fail_ratio,
    )


def judge_required_config(sample: dict, settings: Settings) -> Judgment:
    missing = sample.get("missing", "")
    if sample.get("missing_count"):
        return Judgment(
            "fail", messages.text("required_settings_are_missing"), {"missing": missing}
        )
    return Judgment("pass", messages.text("all_required_settings_are_present"), {})


def judge_credential_resolve(sample: dict, settings: Settings) -> Judgment:
    # A credential store we cannot read is an outage, not a neutral state: the
    # platform cannot decrypt a single stored secret in that case.
    if not sample.get("readable"):
        return Judgment(
            "fail",
            messages.text("model_credentials_are_unreadable"),
            {"exists": sample.get("exists", False)},
        )
    return Judgment("pass", messages.text("model_credentials_are_readable"), {})


def judge_milvus(sample: dict, settings: Settings) -> Judgment:
    if not sample.get("configured"):
        return Judgment("not_configured", messages.text("milvus_is_not_configured"), {})
    status_code = int(_float(sample.get("http_status")))
    raw_code = sample.get("code")
    code = -1 if raw_code is None else int(_float(raw_code))
    evidence = {
        "http_status": status_code,
        "code": code,
        "latency_ms": sample.get("latency_ms"),
    }
    if status_code >= 500:
        return Judgment("warn", messages.text("milvus_health_check_failed"), evidence)
    if status_code != 200 or code != 0:
        return Judgment("warn", messages.text("milvus_rejected_the_request"), evidence)
    return Judgment("pass", messages.text("milvus_is_available"), evidence)


def judge_object_storage(sample: dict, settings: Settings) -> Judgment:
    # No "not configured" escape hatch: if the endpoint cannot be probed, the
    # capability is broken for every upload that needs archiving. Report it as a
    # fault so it is either wired up or taken out of the checklist.
    if not sample.get("configured"):
        return Judgment(
            "fail", messages.text("object_storage_is_not_configured"), {"integrated": False}
        )
    return Judgment(
        "pass",
        messages.text("object_storage_is_available"),
        {"bucket": sample.get("bucket", ""), "latency_ms": sample.get("latency_ms")},
    )


def judge_knowledge_parser(sample: dict, settings: Settings) -> Judgment:
    # Optional capability, not an outage: txt/md/csv/pdf/docx/pptx/xlsx are parsed
    # in-process, so only legacy Office files, scanned PDFs and OFD/CAJ need the
    # external service. The check is registered as optional, so this never rings.
    if not sample.get("configured"):
        return Judgment(
            "fail",
            messages.text("external_parsing_is_disabled_doc_xls_and_scanned_files_will_be_skipped"),
            {"integrated": False, "local_formats_only": True},
        )
    status_code = int(_float(sample.get("http_status")))
    evidence = {"http_status": status_code, "latency_ms": sample.get("latency_ms")}
    if status_code >= 500:
        return Judgment("fail", messages.text("knowledge_parser_unavailable"), evidence)
    if status_code == 404:
        return Judgment(
            "pass", messages.text("knowledge_parser_reachable_without_a_health_endpoint"), evidence
        )
    return Judgment("pass", messages.text("knowledge_parser_available"), evidence)


def judge_model_chat_available(sample: dict, settings: Settings) -> Judgment:
    usable = int(_float(sample.get("usable")))
    evidence = {"usable": usable, "published": sample.get("published", 0)}
    if usable <= 0:
        return Judgment("fail", messages.text("no_live_chat_provider_is_available"), evidence)
    return Judgment("pass", messages.text("model_provider_available"), evidence)


def judge_model_profile_capability(sample: dict, settings: Settings) -> Judgment:
    missing = int(_float(sample.get("missing_tools")))
    if missing:
        return Judgment(
            "fail",
            messages.text("the_model_lacks_tool_calling_required_by_a_published_profile"),
            {"missing_tools": missing},
        )
    return Judgment("pass", messages.text("model_capabilities_match_profile_requirements"), {})


def judge_model_profile_consistency(sample: dict, settings: Settings) -> Judgment:
    broken = int(_float(sample.get("broken")))
    evidence = {
        "broken": broken,
        "disabled_profile": sample.get("disabled_profile", 0),
        "disabled_model": sample.get("disabled_model", 0),
        "disabled_connection": sample.get("disabled_connection", 0),
    }
    if broken:
        return Judgment(
            "fail",
            messages.text("a_published_profile_references_a_disabled_model_or_connection"),
            evidence,
        )
    return Judgment("pass", messages.text("published_profile_references_are_valid"), evidence)


def judge_model_success_rate(sample: dict, settings: Settings) -> Judgment:
    samples = int(_float(sample.get("samples")))
    completed = int(_float(sample.get("completed")))
    if samples < 10:
        return Judgment(
            "unknown",
            messages.text("insufficient_calls_in_the_last_24_hours"),
            {"samples": samples},
        )
    rate = _ratio(completed, samples)
    evidence = {"samples": samples, "rate": round(rate, 3)}
    if rate < settings.monitor_model_success_fail_ratio:
        return Judgment(
            "fail", messages.text("model_request_success_rate_is_critically_low"), evidence
        )
    if rate < settings.monitor_model_success_warn_ratio:
        return Judgment("warn", messages.text("model_request_success_rate_is_falling"), evidence)
    return Judgment("pass", messages.text("model_request_success_rate_is_normal"), evidence)


def judge_model_error_class(sample: dict, settings: Settings) -> Judgment:
    samples = int(_float(sample.get("samples")))
    bad = int(_float(sample.get("bad")))
    if samples < 10:
        return Judgment(
            "unknown",
            messages.text("insufficient_calls_in_the_last_24_hours"),
            {"samples": samples},
        )
    rate = _ratio(bad, samples)
    evidence = {"samples": samples, "bad": bad, "rate": round(rate, 3)}
    if rate > settings.monitor_model_error_warn_ratio:
        return Judgment(
            "warn",
            messages.text("timeouts_and_transport_errors_account_for_a_high_share_of_failures"),
            evidence,
        )
    return Judgment("pass", messages.text("error_distribution_is_normal"), evidence)


def judge_model_latency(sample: dict, settings: Settings) -> Judgment:
    samples = int(_float(sample.get("samples")))
    p95 = sample.get("p95_ms")
    baseline = sample.get("baseline_p95_ms")
    if samples < 10 or p95 is None:
        return Judgment(
            "unknown", messages.text("insufficient_model_requests"), {"samples": samples}
        )
    if baseline is None or _float(baseline) <= 0:
        return Judgment(
            "unknown",
            messages.text("no_latency_baseline"),
            {"samples": samples, "p95_ms": round(_float(p95))},
        )
    ratio = _float(p95) / _float(baseline)
    evidence = {"p95_ms": round(_float(p95)), "baseline_ms": round(_float(baseline))}
    if ratio > 1 + settings.monitor_model_latency_fail_ratio:
        return Judgment(
            "fail",
            messages.text("model_latency_has_increased_sharply"),
            {**evidence, "ratio": round(ratio, 3)},
        )
    if ratio > 1 + settings.monitor_model_latency_warn_ratio:
        return Judgment(
            "warn", messages.text("model_latency_is_rising"), {**evidence, "ratio": round(ratio, 3)}
        )
    return Judgment(
        "pass", messages.text("model_latency_is_normal"), {**evidence, "ratio": round(ratio, 3)}
    )


def judge_model_quota(sample: dict, settings: Settings) -> Judgment:
    capacity = int(_float(sample.get("capacity"), 1))
    active = int(_float(sample.get("active_leases")))
    ratio = _ratio(active, capacity)
    evidence = {"active_leases": active, "capacity": capacity, "ratio": round(ratio, 3)}
    if ratio >= settings.monitor_quota_fail_ratio:
        return Judgment("fail", messages.text("model_concurrency_limit_reached"), evidence)
    if ratio >= settings.monitor_quota_warn_ratio:
        return Judgment("warn", messages.text("model_concurrency_is_near_the_limit"), evidence)
    return Judgment("pass", messages.text("model_concurrency_capacity_is_sufficient"), evidence)


def judge_model_probe_freshness(sample: dict, settings: Settings) -> Judgment:
    age = sample.get("age_seconds")
    if age is None:
        return Judgment(
            "fail",
            messages.text("model_provider_has_never_passed_verification"),
            {"probe_samples": 0},
        )
    age_minutes = _float(age) / 60
    evidence = {
        "age_minutes": round(age_minutes, 1),
        "probe_samples": sample.get("probe_samples", 0),
        "last_probe_status": sample.get("last_probe_status", ""),
    }
    if age_minutes > settings.monitor_probe_fail_age_minutes:
        # Stale verification is hygiene, not a fault: the channel's real health
        # is measured by model.chat.available and model.success_rate. Failing
        # here only punished an idle box that simply had no traffic.
        return Judgment("warn", messages.text("model_provider_verification_is_outdated"), evidence)
    if age_minutes > settings.monitor_probe_warn_age_minutes:
        return Judgment("warn", messages.text("model_provider_verification_is_aging"), evidence)
    return Judgment("pass", messages.text("model_provider_recently_passed_verification"), evidence)


def judge_worker_heartbeat(sample: dict, settings: Settings) -> Judgment:
    expected = str(sample.get("expected") or "")
    missing = str(sample.get("missing") or "")
    stale = str(sample.get("stale") or "")
    evidence = {
        "roles": expected,
        "missing": missing,
        "stale": stale,
        "alive": int(_float(sample.get("alive"))),
        "total": int(_float(sample.get("total"))),
        "age_seconds": round(_float(sample.get("age_seconds")), 1),
    }
    if "scheduler_scan_age_seconds" in sample:
        evidence["scheduler_scan_age_seconds"] = round(
            _float(sample["scheduler_scan_age_seconds"]), 1
        )
    if missing and stale:
        return Judgment(
            "fail", messages.text("worker_has_not_started_and_its_heartbeat_timed_out"), evidence
        )
    if missing:
        return Judgment("fail", messages.text("worker_has_not_started"), evidence)
    if stale:
        return Judgment("fail", messages.text("worker_heartbeat_timed_out"), evidence)
    return Judgment("pass", messages.text("worker_heartbeat_is_healthy"), evidence)


def judge_queue_runtime(sample: dict, settings: Settings) -> Judgment:
    queued = int(_float(sample.get("queued")))
    if not queued:
        return Judgment("pass", messages.text("run_queue_is_idle"), {"queued": 0})
    oldest = _float(sample.get("oldest_seconds"))
    evidence = {"queued": queued, "oldest_seconds": round(oldest)}
    if oldest > settings.monitor_queue_fail_age_seconds:
        return Judgment("fail", messages.text("run_queue_backlog_is_overdue"), evidence)
    if oldest > settings.monitor_queue_warn_age_seconds:
        return Judgment("warn", messages.text("run_queue_has_a_backlog"), evidence)
    return Judgment("pass", messages.text("run_queue_is_healthy"), evidence)


def judge_runtime_lease_expired(sample: dict, settings: Settings) -> Judgment:
    expired = int(_float(sample.get("expired")))
    if expired:
        return Judgment("warn", messages.text("expired_run_leases_detected"), {"expired": expired})
    return Judgment("pass", messages.text("run_leases_are_healthy"), {"expired": 0})


def judge_monitor_scan(sample: dict, settings: Settings) -> Judgment:
    age = _float(sample.get("age_seconds"))
    limit = settings.monitor_fast_interval_seconds * 2
    evidence = {"age_seconds": round(age), "threshold": limit}
    if age > limit:
        return Judgment("fail", messages.text("monitoring_scanner_stopped"), evidence)
    return Judgment("pass", messages.text("monitoring_scanner_is_running"), evidence)


JUDGES = {
    "infra.pg.connection": judge_pg_connection,
    "infra.pg.migration": judge_pg_migration,
    "infra.pgvector": judge_pgvector,
    "infra.db.pool": judge_db_pool,
    "infra.cpu.usage": judge_cpu_usage,
    "infra.memory.usage": judge_memory_usage,
    "infra.config.required": judge_required_config,
    "infra.credential.resolve": judge_credential_resolve,
    "integration.milvus": judge_milvus,
    "integration.object_storage": judge_object_storage,
    "integration.knowledge_parser": judge_knowledge_parser,
    "model.chat.available": judge_model_chat_available,
    "model.profile.capability": judge_model_profile_capability,
    "model.profile.consistency": judge_model_profile_consistency,
    "model.success_rate": judge_model_success_rate,
    "model.error_class": judge_model_error_class,
    "model.latency": judge_model_latency,
    "model.quota": judge_model_quota,
    "model.probe.freshness": judge_model_probe_freshness,
    "worker.runtime.heartbeat": judge_worker_heartbeat,
    "queue.runtime": judge_queue_runtime,
    "runtime.lease_expired": judge_runtime_lease_expired,
    "monitor.scan": judge_monitor_scan,
}
