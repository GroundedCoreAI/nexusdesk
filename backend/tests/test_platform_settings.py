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
    REPO / "deploy/production/compose-mid.yaml",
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


def test_quickstart_enables_scoped_authorization_defaults_without_scope_env():
    settings = Settings(_env_file=None, quickstart_mode=True, tenant_id="local")
    scope = settings.authorization_governance_scope
    assert scope is not None
    assert scope.model_dump() == {
        "tenant_id": "local",
        "business_id": "customer-service",
        "workspace_id": "default",
    }
    assert settings.assistant_profile_scope == scope
    assert settings.skill_query_contract_scope == scope
    assert settings.knowledge_directory_scope is not None
    assert settings.knowledge_directory_scope.scope == scope


def test_non_quickstart_keeps_scopes_explicit():
    settings = Settings(_env_file=None, quickstart_mode=False, tenant_id="local")
    assert settings.authorization_governance_scope is None
    assert settings.skill_query_contract_scope is None
    assert settings.knowledge_directory_scope is None


def test_deployment_templates_do_not_advertise_retired_switches():
    for template in DEPLOYMENT_TEMPLATES:
        text = template.read_text(encoding="utf-8")
        for key in RETIRED_AGENT_KEYS:
            assert key not in text, f"{key} is still advertised in {template}"


def test_runtime_overrides_stay_out_of_deployment_templates():
    from agent_platform.core_platform.platform_services.platform_settings.managed import FIELDS

    managed = {f"AGENT_{key.upper()}" for group in FIELDS.values() for key in group}
    for path in (
        BACKEND / ".env.example",
        REPO / "deploy/production/.env.example",
        REPO / "deploy/quickstart/.env.example",
    ):
        names = {
            line.lstrip("# ").split("=", 1)[0].strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if "=" in line
        }
        assert not names.intersection(managed), path
        if path.parent.name != "quickstart":
            assert {
                "AGENT_DATABASE_URL",
                "AGENT_MILVUS_URL",
                "AGENT_KNOWLEDGE_PARSER_MODE",
                "AGENT_KNOWLEDGE_INTERNAL_PARSER_FORMATS",
                "AGENT_KNOWLEDGE_EXTERNAL_PARSER_FORMATS",
                "AGENT_KNOWLEDGE_MINERU_API_TOKEN",
                "AGENT_KNOWLEDGE_PARSER_URL",
                "AGENT_KNOWLEDGE_VECTOR_BACKEND",
                "AGENT_KNOWLEDGE_S3_ENDPOINT",
                "AGENT_SKILL_S3_BUCKET",
            } <= names


@pytest.mark.parametrize(
    "path", [BACKEND / ".env.example", REPO / "deploy/production/.env.example"]
)
def test_optional_deployment_entries_documented_once_without_activation(path):
    from collections import Counter

    groups = {
        "CODEX": "PATH_ENV CREDENTIAL_REF MODEL MODEL_PROVIDER MODEL_BASE_URL CREDENTIAL_ENV_KEY",
        "EXECUTION": "SANDBOX_PROVIDER SANDBOX_DOCKER_IMAGE SANDBOX_DOCKER_PROXY_ENDPOINT SANDBOX_DOCKER_ALLOWLIST SANDBOX_REQUIRED RESOURCE_ENFORCEMENT_REQUIRED UNTRUSTED_TENANTS_ENABLED",
        "MEMORY_ALERT": "WEBHOOK_URL WEBHOOK_TIMEOUT_SECONDS SCAN_INTERVAL_MINUTES",
    }
    expected = {
        f"AGENT_{group}_{field}" for group, fields in groups.items() for field in fields.split()
    }
    expected.update(
        f"AGENT_{k}"
        for k in (
            "OPERATOR_API_TOKEN",
            "VIEWER_API_TOKEN",
            "SERVICE_APP_CREDENTIAL_KEY_FILE",
            "MODEL_GATEWAY_ALLOWED_HOSTS",
            "TOOL_ALLOWED_HOSTS",
            "TOOL_ALLOW_PRIVATE_NETWORKS",
            "WORKER_CONCURRENCY",
            "EMBEDDED_CHANNEL_WORKER",
            "QUEUE_CAPACITY",
            "TENANT_CAPACITY",
        )
    )
    if path.parent.name == "production":
        expected.update(
            {
                "NEXUSDESK_VERSION",
                "NEXUSDESK_BIND",
                "NEXUSDESK_PORT",
                "NEXUSDESK_IMAGE_REGISTRY",
                "NEXUSDESK_DATABASE_MODE",
                "POSTGRES_USER",
                "POSTGRES_PASSWORD",
                "POSTGRES_DB",
            }
        )
    lines = path.read_text(encoding="utf-8").splitlines()
    names = Counter(line.lstrip("# ").partition("=")[0] for line in lines if "=" in line)
    assert "AGENT_CODEX_CLI_EXECUTABLE_PATH" not in names
    expected.update({"AGENT_OPENSANDBOX_VALIDATION_SCOPES", "AGENT_OPENSANDBOX_INPUT_KEY"})
    for key in expected:
        assert names[key] == 1, key
        assert any(line.startswith(f"# {key}=") for line in lines), key
    for key in ("AGENT_OPERATOR_API_TOKEN", "AGENT_VIEWER_API_TOKEN", "POSTGRES_PASSWORD"):
        if key in expected:
            assert f"# {key}=" in lines
