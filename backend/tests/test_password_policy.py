import pytest
from pydantic import ValidationError

from agent_platform.core_platform.platform_services.identity.local_admin import validate_password
from agent_platform.core_platform.platform_services.identity.local_routes import (
    LoginInput,
    PasswordInput,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


@pytest.mark.parametrize(("policy", "minimum"), [("simple", 6), ("complex", 12)])
def test_password_boundaries(policy, minimum):
    for value in ("a" * minimum, "😀" * 128, " " + "x" * (minimum - 2) + " "):
        validate_password(value, policy)
        LoginInput(username="admin", password=value)
        PasswordInput(old_password=value, new_password=value)
    for value in ("x" * (minimum - 1), "x" * 129, " " * minimum, "\t　" * minimum):
        with pytest.raises(DomainError):
            validate_password(value, policy)


@pytest.mark.parametrize("length", [5, 129])
def test_change_schema_rejects_passwords_outside_both_policies(length):
    with pytest.raises(ValidationError):
        PasswordInput(old_password="old", new_password="x" * length)


def test_password_policy_environment_defaults(monkeypatch):
    monkeypatch.delenv("AGENT_PASSWORD_POLICY", raising=False)
    assert Settings(_env_file=None, environment="development").password_policy == "simple"
    production = {"_env_file": None, "environment": "production", "api_token": "test-token"}
    assert Settings(**production).password_policy == "complex"
    monkeypatch.setenv("AGENT_PASSWORD_POLICY", "simple")
    assert Settings(**production).password_policy == "simple"
    monkeypatch.setenv("AGENT_PASSWORD_POLICY", "invalid")
    with pytest.raises(ValidationError):
        Settings(**production)
