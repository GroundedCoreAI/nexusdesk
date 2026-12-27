from fastapi.testclient import TestClient

from agent_platform.applications.customer_service.main import create_app

client = TestClient(create_app())


def test_health_contract():
    assert client.app.version == "0.4.0"
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": client.app.version}


def test_module_catalog_contract():
    response = client.get("/api/v1/modules")
    assert response.status_code == 200
    modules = response.json()
    assert len(modules) == 13
    assert len({module["id"] for module in modules}) == len(modules)
    assert all(module["status"] == "mvp" for module in modules)
