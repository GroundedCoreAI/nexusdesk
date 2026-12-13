from pathlib import Path

import pytest
from pydantic import ValidationError

from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent

# Switches that used to be real fields. ``extra="ignore"`` swallows an unknown
# ``AGENT_*`` variable without a word, so a leftover line in a template is a knob
# that lies to whoever edits the deployment: it looks configurable and is not.
RETIRED_AGENT_KEYS = (
    "AGENT_APPLICATION_TAB_ENABLED",
    "AGENT_ASSISTANT_PROFILE_MODE",
    "AGENT_AUTHORIZATION_BULK_MODE",
    "AGENT_AUTHORIZATION_EMERGENCY_MODE",
    "AGENT_AUTHORIZATION_EXPLORER_MODE",
    "AGENT_AUTHORIZATION_MODE",
    "AGENT_AUTHORIZATION_READINESS_ID",
    "AGENT_AUTHORIZATION_SIMULATION_MODE",
    "AGENT_CODEX_CLI_PERSISTENT_SESSIONS_ENABLED",
    "AGENT_EXECUTION_EVENT_CLEANUP_ENABLED",
    "AGENT_EXECUTION_NETWORK_DEFAULT_DENY",
    "AGENT_EXECUTION_ORCHESTRATOR_ENABLED",
    "AGENT_EXECUTION_OUTBOX_ENABLED",
    "AGENT_EXECUTION_PARSER_RAW_SAMPLE_ENABLED",
    "AGENT_EXECUTION_PHASE3_ENABLED",
    "AGENT_EXECUTION_RUNTIME_HOST_ENABLED",
    "AGENT_KNOWLEDGE_ACL_MODE",
    "AGENT_KNOWLEDGE_RUNTIME_ENABLED",
    "AGENT_KNOWLEDGE_WORKER_EXPECTED",
    "AGENT_MEMORY_ALERT_ENABLED",
    "AGENT_MEMORY_DECAY_ENABLED",
    "AGENT_MEMORY_EVENT_ENABLED",
    "AGENT_MEMORY_EXTRACT_ENABLED",
    "AGENT_MEMORY_INJECTION_LOG_ENABLED",
    "AGENT_MEMORY_INJECT_ENABLED",
    "AGENT_MEMORY_VECTOR_ENABLED",
    "AGENT_MONITOR_ENABLED",
    "AGENT_SERVICE_APP_PREVIEW_WRITE_ENABLED",
    "AGENT_SKILL_AI_GENERATION_ENABLED",
    "AGENT_SKILL_LIVE_TOOL_TESTS_ENABLED",
    "AGENT_SKILL_QUERY_EXECUTION_ENABLED",
    "AGENT_STREAM_MODEL_DELTAS",
    "AGENT_SUMMARY_ENABLED",
)

DEPLOYMENT_TEMPLATES = (
    BACKEND / ".env.example",
    REPO / "deploy/production/.env.example",
    REPO / "deploy/quickstart/.env.example",
    REPO / "deploy/quickstart/compose.yaml",
    REPO / "deploy/production/compose.yaml",
    REPO / "deploy/production/compose.bundled.yaml",
    REPO / "deploy/production/compose.postgres.yaml",
    REPO / "deploy/demo/compose.yaml",
    REPO / "deploy/knowledge/compose.yaml",
)


@pytest.mark.parametrize("operator", ["admin-secret", "", " "])
def test_role_tokens_cannot_be_ambiguous(operator):
    with pytest.raises(ValidationError, match="role tokens must be nonempty and distinct"):
        Settings(_env_file=None, api_token="admin-secret", operator_api_token=operator)


@pytest.mark.parametrize(
    ("embedded_worker", "channel_flag", "expected"),
    [
        (True, None, True),
        (False, None, False),
        (False, True, True),
        (True, False, False),
    ],
)
def test_channel_worker_follows_or_overrides_embedded_worker(
    embedded_worker, channel_flag, expected
):
    settings = Settings(
        _env_file=None,
        embedded_worker=embedded_worker,
        embedded_channel_worker=channel_flag,
    )
    assert settings.channel_worker_embedded is expected


def test_retired_switches_are_not_settings_fields():
    for key in RETIRED_AGENT_KEYS:
        field = key.removeprefix("AGENT_").lower()
        assert field not in Settings.model_fields, key


def test_deployment_templates_do_not_advertise_retired_switches():
    for template in DEPLOYMENT_TEMPLATES:
        text = template.read_text(encoding="utf-8")
        for key in RETIRED_AGENT_KEYS:
            assert key not in text, f"{key} is still advertised in {template}"
