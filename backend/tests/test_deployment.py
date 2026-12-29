import importlib.util
import re
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "deployment_bootstrap", ROOT / "deploy/container/bootstrap.py"
)
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)


def configuration(**kwargs):
    values = {
        "database_url": "postgresql+asyncpg://test:test@localhost/test",
        "environment": "production",
        "api_token": "a-valid-deployment-token",
        "embedded_worker": False,
        "model_backend": "openai",
        "model_name": "test-model",
        "model_api_key": "test-key",
    }
    values.update(kwargs)
    return Settings(_env_file=None, **values)


def test_local_token_is_persistent_and_never_blank(tmp_path):
    path = tmp_path / "credentials/local-access.token"
    first = bootstrap.local_token(path)
    assert len(first) >= 32
    assert bootstrap.local_token(path) == first
    path.write_text("injected\nnginx directive")
    with pytest.raises(RuntimeError, match="Invalid local"):
        bootstrap.local_token(path)


def test_production_rejects_demo_and_placeholder_credentials():
    settings = configuration()
    bootstrap.validate_production(settings)
    bootstrap.validate_production(
        settings.model_copy(
            update={"model_backend": "unconfigured", "model_name": "", "model_api_key": None}
        )
    )
    for changes in (
        {"model_backend": "demo"},
        {"api_token": "REPLACE_ME"},
        {"embedded_worker": True},
        {"embedded_channel_worker": True},
    ):
        with pytest.raises(RuntimeError):
            bootstrap.validate_production(settings.model_copy(update=changes))
    with pytest.raises(ValidationError, match="quickstart_mode requires demo"):
        configuration(quickstart_mode=True)


def test_demo_seed_switch_is_retired():
    assert "seed_workspace_demo" not in Settings.model_fields
    assert "workspace_demo_enabled" not in dir(Settings)
    assert not hasattr(configuration(), "workspace_demo_enabled")


def test_legacy_demo_seeding_is_removed():
    """Base initialization is the only startup write path; legacy demo seeds are gone."""

    for name in (
        "seed_examples",
        "seed_industry_cases",
        "seed_memory_demo",
        "seed_sample_skills",
        "seed_execution_platform",
        "seed_execution_governance",
        "seed_service_applications",
        "configure_knowledge_runtime_demo",
    ):
        assert not hasattr(bootstrap, name), name
    legacy_modules = (
        "seed",
        "seed_demo",
        "seed_industries",
        "seed_knowledge_center",
        "seed_knowledge_runtime_demo",
        "seed_memory_acceptance",
        "seed_memory_common",
        "seed_memory_demo",
        "seed_memory_i18n",
        "seed_models",
        "seed_sample_skills",
        "seed_service_apps",
        "seed_execution_platform",
        "seed_execution_governance",
        "seed_execution_orchestrator",
        "workspace_bootstrap",
        "workspace_demo",
    )
    for name in legacy_modules:
        assert importlib.util.find_spec(f"agent_platform.applications.{name}") is None, name


def test_migrate_runs_only_base_initialization(monkeypatch):
    """Migrate records only the base initialization, ignoring legacy seed env vars."""

    import types

    steps = []

    class FakeAsyncio:
        @staticmethod
        def run(coroutine):
            steps.append(coroutine.cr_code.co_name)
            coroutine.close()

    monkeypatch.setattr(bootstrap, "asyncio", FakeAsyncio)
    monkeypatch.setattr(
        bootstrap, "subprocess", types.SimpleNamespace(run=lambda *args, **kwargs: None)
    )
    monkeypatch.setattr(bootstrap, "Settings", lambda: configuration())
    for env in ("true", "false"):
        monkeypatch.setenv("AGENT_SEED_WORKSPACE_DEMO", env)
        steps.clear()
        bootstrap.main("migrate")
        assert steps == ["initialize_base"]


def test_official_resources_import_requires_seed_switch(monkeypatch):
    import asyncio

    from agent_platform.applications.resource_loader import importer

    async def fake_import_all(settings, scope, **kwargs):
        return {"employees": {"created": []}}

    monkeypatch.setattr(importer, "import_all", fake_import_all)
    assert asyncio.run(bootstrap.initialize_official_resources(configuration())) is None
    settings = configuration(
        environment="development",
        quickstart_mode=False,
        model_backend="unconfigured",
        seed_execution_governance_demo=True,
    )
    assert asyncio.run(bootstrap.initialize_official_resources(settings)) == {
        "employees": {"created": []}
    }


def test_migrate_imports_official_resources_when_switch_enabled(monkeypatch):
    import types

    steps = []

    class FakeAsyncio:
        @staticmethod
        def run(coroutine):
            steps.append(coroutine.cr_code.co_name)
            coroutine.close()

    monkeypatch.setattr(bootstrap, "asyncio", FakeAsyncio)
    monkeypatch.setattr(
        bootstrap, "subprocess", types.SimpleNamespace(run=lambda *args, **kwargs: None)
    )
    monkeypatch.setattr(
        bootstrap,
        "Settings",
        lambda: configuration(seed_execution_governance_demo=True),
    )
    bootstrap.main("migrate")
    assert steps == ["initialize_base", "initialize_official_resources"]


def test_quickstart_imports_official_resources_in_default_scope(monkeypatch):
    import asyncio

    from agent_platform.applications.resource_loader import importer

    calls = {}

    async def fake_import_all(settings, scope, **kwargs):
        calls["settings"] = settings
        calls["scope"] = scope
        calls["kwargs"] = kwargs
        return {"examples": {"applications": []}}

    monkeypatch.setattr(importer, "import_all", fake_import_all)
    settings = configuration(
        environment="development",
        quickstart_mode=True,
        model_backend="demo",
        seed_execution_governance_demo=True,
    )
    report = asyncio.run(bootstrap.initialize_official_resources(settings))
    assert report == {"examples": {"applications": []}}
    assert calls["settings"] is settings
    assert calls["scope"].tenant_id == settings.tenant_id
    assert calls["scope"].business_id == "customer-service"
    assert calls["scope"].workspace_id == "default"
    assert calls["kwargs"] == {"once": True}


def test_quickstart_main_imports_official_resources_after_base(monkeypatch):
    import types

    steps = []
    exec_calls = []

    class FakeAsyncio:
        @staticmethod
        def run(coroutine):
            steps.append(coroutine.cr_code.co_name)
            coroutine.close()

    monkeypatch.setattr(bootstrap, "asyncio", FakeAsyncio)
    monkeypatch.setattr(bootstrap, "local_token", lambda path: "a-valid-deployment-token")
    monkeypatch.setattr(
        bootstrap,
        "Settings",
        lambda: configuration(
            quickstart_mode=True,
            model_backend="demo",
            seed_execution_governance_demo=True,
        ),
    )
    monkeypatch.setattr(bootstrap, "render_nginx_config", lambda settings: "server {}")
    monkeypatch.setattr(bootstrap.os, "execvp", lambda *args: exec_calls.append(args))
    monkeypatch.setattr(
        bootstrap.subprocess,
        "run",
        lambda *args, **kwargs: types.SimpleNamespace(returncode=0),
    )

    bootstrap.main("quickstart")
    assert steps == ["initialize_base", "initialize_official_resources"]
    assert exec_calls == [("supervisord", ["supervisord", "-c", "/app/deploy/supervisord.conf"])]


def test_report_official_resources_logs_failures_and_summary(capsys):
    report = {
        "employees": {"created": ["employee-1"]},
        "examples": {"applications": [{"key": "case-star_mall_service"}]},
        "skills": {
            "failed": [
                {
                    "key": "skill-creator",
                    "error": "skill_package_instructions_too_long",
                    "detail": "too long",
                }
            ]
        },
    }
    assert bootstrap.report_official_resources(report) is False
    out, err = capsys.readouterr()
    assert "Official resource import failed [skills] skill-creator" in err
    assert "too long" in err
    assert "imported with warnings: 1 new employees, 1 new example applications." in out


def test_report_official_resources_ready_summary(capsys):
    report = {
        "employees": {"created": ["employee-1", "employee-2"]},
        "examples": {"applications": [{"key": "case-star_mall_service"}]},
        "skills": {"failed": []},
    }
    assert bootstrap.report_official_resources(report) is True
    out, err = capsys.readouterr()
    assert err == ""
    assert "Official resources ready: 2 new employees, 1 new example applications." in out


@pytest.mark.asyncio
async def test_unconfigured_model_never_falls_back_to_demo():
    from agent_platform.core_platform.agent_runtime.schemas import RuntimeFault
    from agent_platform.core_platform.platform_services.model_gateway.service import build_model

    settings = configuration().model_copy(
        update={"model_backend": "unconfigured", "model_name": "", "model_api_key": None}
    )
    with pytest.raises(RuntimeFault, match="model_not_configured"):
        await build_model(settings, []).ainvoke([])


@pytest.mark.asyncio
async def test_existing_encrypted_credentials_require_original_key(tmp_path, monkeypatch):
    class Engine:
        @asynccontextmanager
        async def connect(self):
            yield self

        async def scalar(self, statement):
            return 1

        async def dispose(self):
            pass

    monkeypatch.setattr(bootstrap, "create_engine", lambda _: Engine())
    with pytest.raises(RuntimeError, match="original master.key"):
        await bootstrap.initialize_key(
            SimpleNamespace(model_credential_key_file=tmp_path / "missing.key")
        )
    assert not (tmp_path / "missing.key").exists()


def test_quickstart_worker_info_logging_preserves_root_and_existing_loggers():
    config = ROOT / "deploy/quickstart/uvicorn-logging.yaml"
    probe = """
import logging
import sys
from uvicorn.config import Config

root = logging.getLogger()
root.handlers.clear()
root.setLevel(logging.WARNING)
existing = logging.getLogger("deployment_existing")
existing.handlers.clear()
existing.disabled = False
existing.setLevel(logging.INFO)
existing.propagate = False
existing.addHandler(logging.StreamHandler(sys.stdout))
Config("example:app", log_config=sys.argv[1]).configure_logging()
assert root.level == logging.WARNING
assert existing.disabled is False
uvicorn_error = logging.getLogger("uvicorn.error")
assert uvicorn_error.disabled is False
assert uvicorn_error.getEffectiveLevel() == logging.INFO
assert logging.getLogger("uvicorn.access").getEffectiveLevel() == logging.INFO
worker = logging.getLogger("agent_platform.core_platform.agent_runtime.worker")
assert worker.getEffectiveLevel() == logging.INFO
assert len(worker.handlers) == 1
assert worker.propagate is False
worker.info("r17_worker_info_visible")
uvicorn_error.info("r17_uvicorn_info_visible")
existing.info("r17_existing_info_visible")
"""
    result = subprocess.run(
        [sys.executable, "-c", probe, str(config)],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    output = result.stdout + result.stderr
    assert "r17_worker_info_visible" in output
    assert "r17_uvicorn_info_visible" in output
    assert "r17_existing_info_visible" in output


def test_quickstart_uvicorn_log_config_is_packaged_and_wired():
    supervisor = (ROOT / "deploy/quickstart/supervisord.conf").read_text(encoding="utf-8")
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "--log-config /app/deploy/uvicorn-logging.yaml" in supervisor
    assert (
        "COPY deploy/quickstart/uvicorn-logging.yaml /app/deploy/uvicorn-logging.yaml" in dockerfile
    )


@pytest.mark.parametrize(
    "directory",
    [".", "deploy/demo", "deploy/knowledge", "deploy/production", "deploy/quickstart"],
)
def test_compose_inputs_have_env_examples(directory: str) -> None:
    from agent_platform.core_platform.platform_services.platform_settings.managed import FIELDS

    managed = {f"AGENT_{key.upper()}" for group in FIELDS.values() for key in group}
    folder = ROOT / directory
    template = (folder / ".env.example").read_text(encoding="utf-8")
    names = re.findall(r"^(?:# )?([A-Z][A-Z0-9_]*)=", template, re.MULTILINE)
    assert len(names) == len(set(names))
    for path in folder.glob("compose*.yaml"):
        inputs = set(re.findall(r"(?<!\$)\$\{([A-Z][A-Z0-9_]*)", path.read_text(encoding="utf-8")))
        missing = inputs.difference(names, managed)
        assert not missing, (path, missing)


@pytest.mark.parametrize("directory", ["frontend", "frontend-workspace"])
def test_vite_inputs_have_env_examples(directory: str) -> None:
    folder = ROOT / directory
    template = (folder / ".env.example").read_text(encoding="utf-8")
    names = set(re.findall(r"^(?:# )?(VITE_[A-Z0-9_]+)=", template, re.MULTILINE))
    for path in [folder / "vite.config.ts", *(folder / "src").rglob("*.ts*")]:
        inputs = set(re.findall(r"\.(VITE_[A-Z0-9_]+)\b", path.read_text(encoding="utf-8")))
        assert not inputs.difference(names), (path, inputs.difference(names))


def test_quickstart_serves_workspace_from_the_app_image() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    stage = dockerfile.split("FROM backend AS quickstart", 1)[1].split("\nFROM ", 1)[0]
    assert "COPY --from=workspace-build /build/dist /app/web/workspace" in stage
    nginx = (ROOT / "deploy/quickstart/nginx.conf.template").read_text(encoding="utf-8")
    assert "root /app/web;" in nginx
    redirect = nginx.split("location = /workspace {", 1)[1].split("}", 1)[0]
    assert "absolute_redirect off;" in redirect
    assert "return 301 /workspace/$is_args$args;" in redirect
    assets = nginx.split("location ^~ /workspace/assets/ {", 1)[1].split("}", 1)[0]
    assert "try_files $uri =404;" in assets
    spa = nginx.split("location ^~ /workspace/ {", 1)[1].split("}", 1)[0]
    assert "try_files $uri $uri/ /workspace/index.html;" in spa


def test_deployment_topologies_and_no_secret_copy():
    import yaml

    quick = yaml.safe_load((ROOT / "deploy/quickstart/compose.yaml").read_text(encoding="utf-8"))
    prod = yaml.safe_load((ROOT / "deploy/production/compose.yaml").read_text(encoding="utf-8"))
    assert set(quick["services"]) == {"postgres", "app", "mock-business"}
    # Quickstart must default to loopback-only; NEXUSDESK_BIND may widen it.
    assert quick["services"]["app"]["ports"][0].startswith("${NEXUSDESK_BIND:-127.0.0.1}:")
    # The bundled Codex CLI runs tool calls through bwrap, which needs
    # unprivileged user namespaces that Docker's default seccomp profile
    # blocks. Quickstart opts out so the demo can run local commands; the
    # production worker keeps the default profile.
    assert quick["services"]["app"]["security_opt"] == ["seccomp:unconfined"]
    assert "seccomp:unconfined" not in prod["services"]["runtime-worker"].get("security_opt", [])
    assert "ports" not in quick["services"]["postgres"]
    # The demo business upstream ships with quickstart for local trials only: it
    # authenticates nobody, so it must stay loopback-bound.
    assert quick["services"]["mock-business"]["ports"][0].startswith("127.0.0.1:")
    assert set(prod["services"]) == {
        "migrate",
        "api",
        "web",
        "workspace",
        "runtime-worker",
        "channel-worker",
        "knowledge-worker",
        "memory-worker",
        "scheduler-worker",
        "mock-business",
        # One-shot root-shape preparation for the execution volume; it exits
        # before the runtime worker starts (see the Phase 4 deployment test).
        "execution-volume-init",
    }
    # Production keeps the demo upstream on the internal network only; it must
    # never publish a host port, and real deployments remove it before go-live.
    assert "ports" not in prod["services"]["mock-business"]
    # Workspace is a distinct static container behind the web tier. It must
    # never publish its own host port or the /workspace/ path can bypass TLS.
    assert "ports" not in prod["services"]["workspace"]
    workspace_build = prod["services"]["workspace"]["build"]
    assert workspace_build["target"] == "workspace"
    assert "dockerfile" not in workspace_build
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "FROM ${NGINX_IMAGE} AS workspace\n" in dockerfile
    assert "COPY --from=workspace-build /build/dist /usr/share/nginx/html" in dockerfile
    workspace_conf = "deploy/production/workspace.nginx.conf"
    assert (ROOT / workspace_conf).is_file()
    assert f"COPY {workspace_conf} /etc/nginx/conf.d/default.conf" in dockerfile
    for name in (
        "api",
        "runtime-worker",
        "channel-worker",
        "knowledge-worker",
        "memory-worker",
        "scheduler-worker",
    ):
        assert prod["services"][name]["environment"]["AGENT_EMBEDDED_WORKER"] == "false"
        assert (
            prod["services"][name]["depends_on"]["migrate"]["condition"]
            == "service_completed_successfully"
        )
    assert prod["services"]["channel-worker"]["command"] == [
        "python",
        "-m",
        "agent_platform.applications.worker.channel",
    ]
    # The memory worker is a standalone claim loop reusing the backend image.
    assert prod["services"]["memory-worker"]["command"] == [
        "python",
        "-m",
        "agent_platform.applications.worker.memory",
    ]
    production_nginx = (ROOT / "deploy/production/nginx.conf").read_text(encoding="utf-8")
    assert "__LOCAL_TOKEN__" not in production_nginx
    assert "location = /workspace {\n    absolute_redirect off;" in production_nginx
    assert "location ^~ /workspace/" in production_nginx
    assert "rewrite ^/workspace/(.*)$ /$1 break;" in production_nginx
    assert "proxy_pass http://$nexusdesk_workspace;" in production_nginx
    deploy_script = (ROOT / "scripts/deploy-production.sh").read_text(encoding="utf-8")
    app_services = next(
        line for line in deploy_script.splitlines() if line.startswith("APP_SERVICES=")
    )
    assert "workspace" in app_services
    scheduler = prod["services"]["scheduler-worker"]
    assert scheduler["image"] == prod["services"]["api"]["image"]
    assert scheduler["command"] == ["python", "-m", "agent_platform.applications.worker.scheduler"]
    assert scheduler["healthcheck"]["test"] == ["CMD", *scheduler["command"], "--healthcheck"]
    assert "ports" not in scheduler and "scheduler-worker" in app_services
    assert "'scheduler-worker'" in (ROOT / "nexusdesk.ps1").read_text(encoding="utf-8")
    for directory, service in (("quickstart", "app"), ("demo", "app")):
        config = yaml.safe_load((ROOT / "deploy" / directory / "compose.yaml").read_text("utf-8"))
        environment = config["services"][service].get("environment", {})
        assert environment["AGENT_EMBEDDED_WORKER"] == "true"
        assert "scheduler-worker" not in config["services"]
        assert "AGENT_SEED_WORKSPACE_DEMO" not in environment
        assert "AGENT_SEED_KNOWLEDGE_RUNTIME_DEMO" not in environment
        assert "AGENT_SEED_LOCALE" not in environment
    template = (ROOT / "deploy/production/.env.example").read_text(encoding="utf-8")
    assert "AGENT_SEED_WORKSPACE_DEMO" not in template
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "AGENT_SEED_WORKSPACE_DEMO" not in dockerfile
    quick_nginx = (ROOT / "deploy/quickstart/nginx.conf.template").read_text(encoding="utf-8")
    assert "proxy_set_header Authorization $http_authorization;" in quick_nginx
    assert quick_nginx.count("proxy_set_header X-Real-IP $remote_addr;") == 2
    assert quick_nginx.count("proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;") == 2
    assert quick_nginx.count("proxy_set_header X-Forwarded-Proto $scheme;") == 2
    # Neither entry point injects an identity: an unauthenticated request must
    # reach the API unchanged and be rejected there.
    assert "__LOCAL_TOKEN__" not in quick_nginx
    assert "nexusdesk_auth" not in quick_nginx
    assert "**/*.key" in (ROOT / ".dockerignore").read_text(encoding="utf-8")


def test_quickstart_serves_https_and_production_leaves_tls_outside():
    import yaml

    quick = yaml.safe_load((ROOT / "deploy/quickstart/compose.yaml").read_text(encoding="utf-8"))
    quick_nginx = (ROOT / "deploy/quickstart/nginx.conf.template").read_text(encoding="utf-8")

    # Quickstart terminates TLS itself so a LAN address is still a secure context.
    assert "listen 8080 ssl;" in quick_nginx
    assert "ssl_certificate __TLS_CERTIFICATE__;" in quick_nginx
    assert "ssl_certificate_key __TLS_KEY__;" in quick_nginx
    # HSTS would make falling back to plain HTTP on the same host impractical.
    assert "Strict-Transport-Security" not in quick_nginx
    # The host list reaches the container so the certificate can cover a LAN address.
    assert "AGENT_TLS_HOSTS" in quick["services"]["app"]["environment"]

    # Production must stay untouched: TLS belongs to the host or an ingress proxy.
    production_nginx = (ROOT / "deploy/production/nginx.conf").read_text(encoding="utf-8")
    assert "ssl" not in production_nginx
    prod = yaml.safe_load((ROOT / "deploy/production/compose.yaml").read_text(encoding="utf-8"))
    for name in ("api", "web"):
        assert "AGENT_TLS_HOSTS" not in prod["services"][name].get("environment", {})

    assert "https://localhost:${NEXUSDESK_PORT:-8080}" in (ROOT / "nexusdesk").read_text(
        encoding="utf-8"
    )
    assert "https://localhost:$port" in (ROOT / "nexusdesk.ps1").read_text(encoding="utf-8")


def test_standalone_demo_key_paths_are_writable_by_the_runtime_user():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    standalone = dockerfile.split("FROM quickstart AS demo-standalone", 1)[1]
    env_block = standalone.split("\nUSER nexusdesk", 1)[0]
    for setting in (
        "AGENT_MODEL_CREDENTIAL_KEY_FILE=/data/credentials/master.key",
        "AGENT_EXECUTION_CREDENTIAL_KEY_FILE=/data/credentials/execution.key",
        "AGENT_EXECUTION_WORKDIR_ROOT=/data/execution",
        "AGENT_EXECUTION_RESOURCE_MEMORY_BYTES=1073741824",
    ):
        assert setting in env_block
    # A relative default would resolve under /app, which the runtime user
    # cannot write; every bootstrap-created file must live under /data.
    assert "AGENT_EXECUTION_CREDENTIAL_KEY_FILE=data/" not in env_block
    assert "chown -R nexusdesk:nexusdesk /data" in dockerfile


def test_bootstrap_failure_keeps_traceback_and_redacts_secrets(monkeypatch):
    secret = "sk-standalone-diagnostic-secret-1234"
    monkeypatch.setenv("AGENT_MODEL_API_KEY", secret)

    def fail():
        raise PermissionError(f"cannot write {secret} under data/credentials")

    try:
        fail()
    except PermissionError as exc:
        rendered = bootstrap.redacted_traceback(exc)

    assert "Traceback (most recent call last)" in rendered
    assert "PermissionError" in rendered
    assert "data/credentials" in rendered
    assert secret not in rendered
    assert "[REDACTED]" in rendered


def test_healthcheck_matches_the_quickstart_scheme():
    healthcheck = (ROOT / "deploy/container/healthcheck.py").read_text(encoding="utf-8")
    assert 'url = "https://127.0.0.1:8080/api/v1/ready"' in healthcheck
    # The generated certificate is self-signed, so the probe cannot verify it.
    assert "verify_mode = ssl.CERT_NONE" in healthcheck
    assert 'url = "http://127.0.0.1:8000/api/v1/ready"' in healthcheck
    # The API rejects anonymous callers and the entry point injects no identity,
    # so the probe must authenticate with the bootstrap-minted local token.
    assert "local-access.token" in healthcheck


def test_tls_hosts_accepts_a_comma_separated_list(monkeypatch):
    from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

    base = {"_env_file": None, "database_url": "postgresql+asyncpg://test:test@localhost/test"}
    monkeypatch.setenv("AGENT_TLS_HOSTS", "192.168.1.50, nexusdesk.test")
    assert Settings(**base).tls_hosts == ["192.168.1.50", "nexusdesk.test"]
    # Compose passes an empty value when the operator sets nothing.
    monkeypatch.setenv("AGENT_TLS_HOSTS", "")
    assert Settings(**base).tls_hosts == []
    # A JSON array keeps working for anyone who already uses that form.
    monkeypatch.setenv("AGENT_TLS_HOSTS", '["10.0.0.7"]')
    assert Settings(**base).tls_hosts == ["10.0.0.7"]


def test_deploy_workflow_forwards_the_tls_host_list():
    import yaml

    workflow = yaml.safe_load((ROOT / ".github/workflows/deploy.yml").read_text(encoding="utf-8"))
    deploy = workflow["jobs"]["deploy"]
    # The server is reached by its public address, so the certificate has to cover
    # it. Without this the SAN stays loopback-only and a browser reports a name
    # mismatch even after ca.crt has been imported.
    assert deploy["env"]["NEXUSDESK_TLS_HOSTS"] == (
        "${{ vars.NEXUSDESK_TLS_HOSTS || secrets.DEPLOY_HOST }}"
    )
    step = next(s for s in deploy["steps"] if s.get("name") == "Deploy to test server")
    assert "NEXUSDESK_TLS_HOSTS" in step["with"]["envs"].split(",")
    assert 'export NEXUSDESK_TLS_HOSTS="${NEXUSDESK_TLS_HOSTS}"' in step["with"]["script"]


def test_docker_hub_mirror_cannot_fail_a_deploy():
    import yaml

    workflow = yaml.safe_load((ROOT / ".github/workflows/deploy.yml").read_text(encoding="utf-8"))
    build = workflow["jobs"]["build"]
    steps = {step["name"]: step for step in build["steps"] if isinstance(step.get("name"), str)}

    login = steps["Login to Docker Hub"]
    # An expired Docker Hub token or an outage there must not fail the deploy.
    assert login["continue-on-error"] is True
    # The gate reads a repository variable, never a secret. Step-level `if` has no
    # access to the secrets context, so gating on the token would silently never match.
    assert "vars.DOCKERHUB_USERNAME" in login["if"]
    assert "secrets." not in login["if"]

    mirror = next(step for step in build["steps"] if step.get("id") == "mirror")
    assert mirror["continue-on-error"] is True
    assert "steps.dockerhub.outcome" in mirror["if"]

    script = mirror["run"]
    # Registry-to-registry copy: the GHCR index is reproduced rather than rebuilt
    # from the runner's own platform.
    assert "imagetools create" in script
    assert "ghcr.io/" in script
    # The destination comes from configuration so a fork can publish under its own
    # account without editing the workflow.
    assert "${DOCKERHUB_NAMESPACE}/nexusdesk-quickstart" in script

    # A mirror failure selects the authenticated GHCR path and still deploys.
    select_registry = steps["Select deployment registry"]["run"]
    assert "steps.mirror.outcome" in select_registry
    assert "image_registry=${DOCKERHUB_NAMESPACE}/" in select_registry
    assert "image_registry=ghcr.io/" in select_registry

    deploy = workflow["jobs"]["deploy"]
    deploy_step = next(s for s in deploy["steps"] if s.get("name") == "Deploy to test server")
    assert "IMAGE_REGISTRY" in deploy_step["with"]["envs"].split(",")
    assert 'export NEXUSDESK_IMAGE_REGISTRY="${IMAGE_REGISTRY}"' in deploy_step["with"]["script"]
    assert (
        'export NEXUSDESK_IMAGE_REGISTRY="ghcr.io/${GHCR_NAMESPACE}/"'
        in (deploy_step["with"]["script"])
    )
    assert deploy_step["with"]["command_timeout"] == "60m"


def test_deploy_workflow_persists_the_verified_image_tag_in_env():
    import yaml

    workflow = yaml.safe_load((ROOT / ".github/workflows/deploy.yml").read_text(encoding="utf-8"))
    deploy_step = next(
        s for s in workflow["jobs"]["deploy"]["steps"] if s.get("name") == "Deploy to test server"
    )
    script = deploy_step["with"]["script"]

    # CD exports the tag only for the current shell. Without persisting it, a
    # later manual `docker compose up -d` reads a stale .env pin and silently
    # rolls the running stack back to an older image.
    assert "IMAGE_TAG" in deploy_step["with"]["envs"].split(",")
    assert "deploy/quickstart/.env" in script
    assert "NEXUSDESK_VERSION=${IMAGE_TAG}" in script

    # Only a deploy that passed --wait and the healthcheck may pin the tag.
    assert script.index("healthcheck.py quickstart") < script.index(
        "NEXUSDESK_VERSION=${IMAGE_TAG}"
    )


def test_deploy_workflow_only_deploys_ci_verified_integration_commits():
    import yaml

    workflow = yaml.safe_load((ROOT / ".github/workflows/deploy.yml").read_text(encoding="utf-8"))

    # Branch-management spec V2: deploys happen only when the CI workflow
    # completes for a push to `integration`; `main` events, release tags and
    # GitHub Releases never deploy. Manual dispatch redeploys a historical
    # integration commit by SHA.
    triggers = workflow[True] if True in workflow else workflow["on"]
    assert "push" not in triggers
    assert "release" not in triggers
    workflow_run = triggers["workflow_run"]
    assert workflow_run["workflows"] == ["CI"]
    assert workflow_run["types"] == ["completed"]
    assert set(workflow_run["branches"]) == {"integration", "main"}
    sha_input = triggers["workflow_dispatch"]["inputs"]["commit_sha"]
    assert sha_input["required"] is True

    # The guard accepts successful pushes and distinguishes publication from deployment.
    guard = workflow["jobs"]["guard"]
    guard_run = "\n".join(step.get("run", "") for step in guard["steps"])
    assert '"${WR_EVENT}" != "push"' in guard_run
    integration_case = guard_run.split("integration)", 1)[1].split(";;", 1)[0]
    main_case = guard_run.split("main)", 1)[1].split(";;", 1)[0]
    assert 'echo "should_deploy=false"' in guard_run
    assert 'echo "should_deploy=true"' in integration_case
    assert 'echo "should_deploy=true"' not in main_case
    assert 'echo "should_build=true"' in guard_run
    assert '"${WR_CONCLUSION}" != "success"' in guard_run
    assert "^[0-9a-f]{40}$" in guard_run

    # The image is built from the exact commit the upstream CI verified,
    # tagged with that commit's short SHA — never the branch tip or `latest`.
    build = workflow["jobs"]["build"]
    checkout = next(s for s in build["steps"] if s.get("name") == "Checkout the verified commit")
    assert checkout["with"]["ref"] == "${{ needs.guard.outputs.commit_sha }}"
    build_push = next(
        s for s in build["steps"] if s.get("name") == "Build and push quickstart image"
    )
    assert "nexusdesk-quickstart:${{ env.IMAGE_TAG }}" in build_push["with"]["tags"]

    deploy = workflow["jobs"]["deploy"]
    # Test-server deploys run without approval on the `testing` Environment.
    assert deploy["environment"] == "testing"
    assert deploy["if"] == "needs.guard.outputs.should_deploy == 'true'"
    assert ":latest" not in yaml.dump(deploy)

    # Credential isolation: SSH deploy secrets appear only in the deploy job,
    # never in guard/build, and no job creates git tags or GitHub Releases.
    all_steps_dump = yaml.dump({k: v.get("steps", []) for k, v in workflow["jobs"].items()})
    assert "git tag" not in all_steps_dump
    for job_name in ("guard", "build"):
        job_dump = yaml.dump(workflow["jobs"][job_name])
        assert "DEPLOY_SSH_KEY" not in job_dump
        assert "DEPLOY_HOST" not in job_dump


@pytest.mark.asyncio
async def test_container_password_policy_only_applies_to_initial_setup(monkeypatch):
    engine = MagicMock()
    engine.dispose = AsyncMock()
    connection = engine.begin.return_value.__aenter__.return_value
    result = MagicMock()
    result.scalar_one_or_none.return_value = bootstrap.hash_password("nexusdesk", "simple")
    connection.execute = AsyncMock(return_value=result)
    monkeypatch.setattr(bootstrap, "create_engine", lambda settings: engine)
    monkeypatch.setattr(bootstrap, "seed_default_admin", AsyncMock())
    monkeypatch.setenv("AGENT_INITIAL_ADMIN_PASSWORD", "abc123")
    with pytest.raises(DomainError, match="password_requires_12_to_128_characters"):
        await bootstrap.initialize_administrator(configuration(password_policy="complex"))
    assert connection.execute.await_count == 1
    await bootstrap.initialize_administrator(configuration(password_policy="simple"))
    assert connection.execute.await_count == 3
    result.scalar_one_or_none.return_value = None
    await bootstrap.initialize_administrator(configuration(password_policy="complex"))
    assert connection.execute.await_count == 4
