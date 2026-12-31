"""QA-initiated application simulations only. No sandbox credentials or outbound connectivity."""

import pytest
from sandbox_simulation_checks import SimulationWrites
from test_platform_postgres import create_agent
from test_platform_postgres import platform as _platform
from test_service_application_v2_preview_api import (
    _add_handoff_skill,
    _add_http_connection,
    _create_application,
    _publish,
)
from test_service_application_v2_services import _add_http_connection as orders

platform = _platform
pytestmark = [pytest.mark.asyncio, pytest.mark.postgres]


async def test_four_scenarios_and_boundaries(platform, request):
    driver = getattr(request.config, "nexusdesk_retest", None)

    def record(**fields):
        if driver:
            driver.append(fields)

    api, runtime, settings = platform
    assert not settings.simulation_gateway_approvals
    agent, _ = await create_agent(api, ["ticket_lookup", "propose_ticket"])
    key = (await _create_application(api, agent))["key"]
    prefix = f"/api/v1/service-apps/{key}"
    path = prefix + "/simulations"
    res = await api.post(
        prefix + "/skills",
        json={"key": "demo-search", "name": "QA knowledge", "type": "knowledge"},
    )
    assert res.status_code == 201
    await _publish(api, key)
    pub = (await api.get(path + "/snapshot?version=1")).json()
    assert set(pub["scenarios"]) == {"knowledge-v1"}
    await _add_handoff_skill(api, key)
    await orders(api, key)
    await _add_http_connection(api, key)
    for name, skill_type, conn in [
        ("ticket_lookup", "query", "orders"),
        ("propose_ticket", "action", "tickets"),
    ]:
        schema = {"type": "object", "additionalProperties": False, "properties": {}}
        body = {
            "key": name,
            "name": name,
            "connection_key": conn,
            "type": skill_type,
            "parameters": schema,
            "result_schema": {"type": "object", "additionalProperties": True},
        }
        if skill_type == "action":
            body.update(write_operation=True, safety={"requires_confirmation": True})
        assert (await api.post(prefix + "/skills", json=body)).status_code == 201
    draft = (await api.get(path + "/snapshot")).json()
    effects = {
        "knowledge-v1": "simulated_read",
        "lookup-v1": "simulated_read",
        "ticket-v1": "would_write",
        "handoff-v1": "would_handoff",
    }
    record(event="snapshots", draft=draft, published=pub)
    assert set(draft["scenarios"]) == set(effects)
    writes = SimulationWrites()
    with writes.watch(runtime):
        for name, effect in effects.items():
            res = await api.post(path, json={"scenario": name, "digest": draft["digest"]})
            assert res.status_code == 200
            data = res.json()
            assert data["effects"] == [effect] and data["status"] == "completed"
            field, expected = {
                "knowledge-v1": ("return_window_days", 7),
                "lookup-v1": ("total_cents", 2500),
                "ticket-v1": ("proposal_only", True),
                "handoff-v1": ("queue", "DEMO-QUEUE"),
            }[name]
            assert data["fixture_result"][field] == expected
            steps = (await api.get("/api/v1" + data["steps_url"])).json()["items"]
            assert not any(s["kind"].startswith("sandbox.") for s in steps)
            record(
                event="IT-2-02",
                scenario=name,
                simulation_id=data["simulation_id"],
                effects=data["effects"],
                fixture_result=data["fixture_result"],
                steps=[s["kind"] for s in steps],
            )
        good = {"scenario": "knowledge-v1", "digest": draft["digest"]}
        for patch, status in [
            ({"scenario": "unknown"}, 422),
            ({"customer_id": "synthetic"}, 422),
            ({"digest": "sha256:" + "0" * 64}, 409),
        ]:
            res = await api.post(path, json={**good, **patch})
            assert res.status_code == status
            record(event="IT-2-03", field=next(iter(patch)), http=status)
        cases = [
            (
                {"scenario": "ticket-v1", "version": 1, "digest": pub["digest"]},
                "fixture_unavailable",
            )
        ]
        cases.extend(
            [({**good, "mode": "gateway", "consent": v}, "policy_denied") for v in (False, True)]
        )
        for body, reason in cases:
            res = await api.post(path, json=body)
            data = res.json()
            assert data["status"] == "blocked" and data["reason"] == reason
            record(
                event="IT-2-05" if "consent" in body else "IT-2-03",
                consent=body.get("consent"),
                reason=reason,
                simulation_id=data["simulation_id"],
            )
    record(
        event="IT-2-06",
        non_audit_or_step_writes=sum(writes.unexpected.values()),
        unexpected=writes.unexpected,
        simulation=writes.allowed,
        monitoring=writes.background,
    )
    assert writes.allowed["insert execution_steps"] > 0
    assert not writes.unexpected
