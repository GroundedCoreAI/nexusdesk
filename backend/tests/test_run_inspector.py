from agent_platform.core_platform.platform_services.observability.run_detail import (
    run_metadata,
    tokens,
)


def test_usage_missing_and_partial():
    assert tokens({"status": "unknown"}) == {}
    assert tokens({"input_tokens": 0, "output_tokens": None}) == {"input_tokens": 0}
    assert (
        tokens({"input_tokens": 9, "output_tokens": 3, "cached_input_tokens": 4})["total_tokens"]
        == 12
    )
    assert tokens({"total_tokens": False, "cost": 4, "input_tokens": -2}) == {}


def test_run_metadata_excludes_payloads_and_distinguishes_legacy_runs():
    assert run_metadata({}, None)["skills"] is None
    config = {
        "system_prompt": "private",
        "skill_refs": [{"id": "s", "version": 1, "name": "private"}],
        "engine": {"engine_id": "codex", "protocol_id": "cli_exec"},
    }
    row = run_metadata(
        {"config": {"agent": {"config": config, "version": 2}}, "output": "private"},
        {"secret": "private"},
    )
    assert row["engine"] == "codex" and row["agent_version"] == 2 and row["has_prompt"]
    assert row["skills"] == [{"id": "s", "version": 1}]
    assert "private" not in str(row)


def test_termination_reason_is_bounded_and_preserves_unknowns():
    from agent_platform.core_platform.platform_services.observability.run_detail import (
        termination_reason,
    )

    assert termination_reason(None, "user") == "user"
    assert termination_reason(None, "parent") == "parent"
    assert termination_reason(None, "private") is None
    assert termination_reason({"last_error_code": "private"}, None) is None
    assert termination_reason({"exit_code": 1}, None) == "abnormal"
    assert termination_reason({"exit_code": 0}, None) is None
    for code, reason in [
        ("recovery_terminated", "recovered"),
        ("wall_timeout", "timeout"),
        ("resource_exceeded", "resource"),
        ("output_limit_exceeded", "resource"),
        ("cancelled", "cancelled"),
    ]:
        assert termination_reason({"last_error_code": "runtime_host_" + code}, None) == reason
