import httpx
import pytest

from agent_platform.applications.customer_service.main import create_app
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings


@pytest.mark.asyncio
async def test_database_outage_returns_503_without_exposing_connection_details():
    app = create_app(
        Settings(
            database_url="postgresql+asyncpg://agent:private-test-value@127.0.0.1:1/missing",
            embedded_worker=False,
        )
    )
    async with app.router.lifespan_context(app):  # noqa: SIM117
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            ready = await client.get("/api/v1/ready")
            assert ready.status_code == 503
            response = await client.post(
                "/api/v1/runs", json={"conversation_id": "outage", "message": "hello"}
            )
            assert response.status_code == 503
            assert "private-test-value" not in response.text


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_database_reconnect_retries_startup_before_admitting_requests(monkeypatch):
    import asyncio
    import os
    from contextlib import asynccontextmanager
    from uuid import uuid4

    from agent_platform.applications import application_factory

    attempts = 0
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Requires a migrated PostgreSQL test database")

    @asynccontextmanager
    async def recovering(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise ConnectionRefusedError()
        async with original(*args, **kwargs) as services:
            yield services

    original = application_factory.runtime_services
    monkeypatch.setattr(application_factory, "runtime_services", recovering)
    app = create_app(
        Settings(
            _env_file=None, embedded_worker=False, database_url=url, tenant_id=f"test-{uuid4()}"
        )
    )
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            assert (await client.get("/api/v1/ready")).status_code == 503
            async with asyncio.timeout(20):
                while app.state.database_unavailable:
                    await asyncio.sleep(0.1)
            assert (await client.get("/api/v1/ready")).status_code == 200
        assert attempts == 2
