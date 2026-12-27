from uuid import uuid4

import pytest

from agent_platform.applications.customer_service import trace_resources as trace
from agent_platform.applications.customer_service.trace_safety import safe


def test_projections_keep_only_live_hits_and_pair_parallel_calls():
    doc = uuid4()
    nodes = {1: {"resources": [], "status": "completed"}}
    events = [
        {
            "run_id": 1,
            "type": "tool.started",
            "data": {"call_id": i, "name": "fetch", "args": "secret-value"},
        }
        for i in ("a", "b")
    ]
    events.extend(
        [
            {
                "run_id": 1,
                "type": "tool.completed",
                "data": {"call_id": "b", "name": "fetch", "ok": True, "duration_ms": 23},
            },
            {
                "run_id": 1,
                "type": "knowledge.retrieved",
                "data": {
                    "query": "budget",
                    "sources": [
                        {"document_id": str(doc), "excerpt": "secret-value"},
                        {"document_id": str(uuid4())},
                    ],
                },
            },
        ]
    )
    trace._events(events, nodes, {doc: (1, "Policy")}, {"knowledge.read", "tool.read"})
    first, second, kb = nodes[1]["resources"]
    assert first["status"] == "unknown" and second["duration"] == 23
    assert kb["hits"] == 1 and kb["name"] == "Policy"
    assert "secret-value" not in str(nodes)
    nodes[1]["resources"] = []
    trace._events(events, nodes, {doc: (1, "Policy")}, set())
    assert "Policy" not in str(nodes) and "fetch" not in str(nodes)


@pytest.mark.asyncio
async def test_skill_injection_and_demo_attempt(monkeypatch):
    sid = uuid4()

    async def lookup(c, sql, **kwargs):
        if "FROM skills" in sql:
            return [{"id": sid, "name": "Slides", "skill_key": "deck"}]
        assert "gateway_attempts" in sql
        return [
            {
                "run_id": 1,
                "operation": "chat",
                "demo": True,
                "status": "completed",
                "duration_ms": 20,
                "model_name": "hidden",
            }
        ]

    monkeypatch.setattr(trace, "many", lookup)
    rows = [
        {
            "id": 1,
            "skills": [{"id": str(sid), "version": 2}],
            "skill_prompt": "base\n\n[Skill deck v2]\nprivate",
        }
    ]
    node = {"resources": []}
    await trace._skills(None, {}, rows, {1: node})
    assert node["resources"][0]["status"] == "injected"
    rows[0]["skill_prompt"] = ""
    await trace._skills(None, {}, rows, {1: node})
    assert node["resources"][1]["status"] == "configured"
    await trace._models(None, {}, {1: node}, set())
    assert node["demo"] and "hidden" not in str(node) and "private" not in str(node)


@pytest.mark.parametrize(
    "text",
    [
        '{"password":"private-value"}',
        "authorization: Bearer private-value",
        "api_key=private-value",
        "密码: private-value",
    ],
)
def test_redacted_previews(text):
    assert "private-value" not in safe(text)
