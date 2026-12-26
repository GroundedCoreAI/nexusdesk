import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import text
from test_platform_postgres import platform as _platform
from test_wiki_m2 import setup_library

from agent_platform.business_capabilities.knowledge.wiki.governance import facts, inspect_pages

platform = _platform


def test_diagnostics() -> None:
    now = datetime.now(UTC)

    def row(i: int, title: str, body: str) -> dict:
        return {
            "id": i,
            "title": title,
            "body": body,
            "version": 1,
            "created_at": now,
            "published": True,
        }

    first = row(1, "标准", "退货期：7 天\n[[例外]]")
    second = row(2, "例外", "退货期: 15天\n[[失效]]")
    third = row(3, "旧版", "退货期：30天")
    third["valid_until"] = now.date() - timedelta(days=1)
    other = row(4, "旧文", "会员退货期：20天")
    other["created_at"] = now - timedelta(days=91)
    report = inspect_pages([first, second, third, other], now)
    assert report["flagged"] == 4
    assert {i["kind"] for i in report["issues"]} == {
        "conflict",
        "link",
        "expired",
        "aging",
        "isolated",
    }
    assert all("30天" not in i["detail"] for i in report["issues"])
    assert not facts("> 退货期：7天\n~~~\n退货期：8天\n~~~")
    assert not inspect_pages([first, dict(second, body="会员退货期：15天")], now)["issues"]
    assert "duplicate" in {
        i["kind"] for i in inspect_pages([first, dict(second, title="标准")], now)["issues"]
    }


async def setup(platform):
    client, runtime, _ = platform
    url, data = await setup_library(platform)
    assert (await client.put(url, json={"generation": 0, "enabled": True})).status_code == 200
    pid = (await client.post(url + "/pages", json=data)).json()["id"]
    return client, runtime, url, url + "/pages/" + pid, data


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_review_and_withdraw(platform) -> None:
    client, _, url, page, data = await setup(platform)
    first = {"generation": 1, "expected_version": 1}
    assert (await client.post(page + "/publish", json=first)).status_code == 200
    assert (
        await client.put(page + "/draft", json={**data, "body": "changed", "expected_version": 1})
    ).status_code == 200
    decision = {**first, "expected_version": 2, "action": "return", "reason": "verify source"}
    assert (
        await client.post(page + "/review", json={**decision, "reason": " "})
    ).status_code == 422
    assert (await client.post(page + "/review", json=decision)).status_code == 200
    assert (
        await client.post(page + "/publish", json={**first, "expected_version": 2})
    ).status_code == 409
    assert (await client.get(page + "/draft")).json()["reviews"][0]["reason"] == "verify source"
    assert (await client.get(page)).json()["version"] == 1
    assert "reviews" not in (await client.get(page)).json()
    assert (
        await client.post(
            page + "/review", json={**decision, "action": "withdraw", "expected_version": 1}
        )
    ).status_code == 200
    assert (await client.get(page)).status_code == 404
    assert not (await client.post(url + "/search", json={"query": "year"})).json()["items"]
    assert (
        await client.put(page + "/draft", json={**data, "expected_version": 2})
    ).status_code == 200
    v3 = {**first, "expected_version": 3}
    results = await asyncio.gather(
        client.post(page + "/publish", json=v3),
        client.post(page + "/review", json={**decision, **v3}),
    )
    assert sorted(r.status_code for r in results) == [200, 409]


@pytest.mark.postgres
@pytest.mark.asyncio
async def test_expiry_and_revocation(platform) -> None:
    client, runtime, url, page, data = await setup(platform)
    approval = {"generation": 1, "expected_version": 1}
    assert (await client.post(page + "/publish", json=approval)).status_code == 200
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text(
                "UPDATE knowledge_wiki_revisions SET valid_until=current_date-2 WHERE page_id=:id"
            ),
            {"id": UUID(page.split("/")[-1])},
        )
    assert (await client.get(page)).status_code == 404
    assert not (await client.get(url + "/pages")).json()
    assert not (await client.post(url + "/search", json={"query": "year"})).json()["items"]
    assert (await client.get(page + "/draft")).json()["expired"]
    report = (await client.get(url + "/health")).json()
    assert report["issues"][0]["kind"] == "expired"
    assert (
        await client.put(
            page + "/draft", json={**data, "expected_version": 1, "valid_until": "2000-01-01"}
        )
    ).status_code == 200
    assert (
        await client.post(page + "/publish", json={**approval, "expected_version": 2})
    ).status_code == 409
    async with runtime.repository.engine.begin() as c:
        await c.execute(
            text("UPDATE knowledge_chunks SET enabled=false WHERE id=:id"),
            {"id": UUID(data["sources"][0]["chunk_id"])},
        )
    assert (await client.get(url + "/health")).json()["total"] == 0
