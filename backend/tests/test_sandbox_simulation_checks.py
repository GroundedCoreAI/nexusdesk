"""Regression for IT-2-06. Request context propagates to child tasks."""

import asyncio

import pytest
from sandbox_simulation_checks import SimulationWrites


@pytest.mark.asyncio
async def test_unrelated_business_writes_and_request_notifications_are_not_exempt():
    writes = SimulationWrites()

    def observe(sql):
        writes.observe(None, None, sql, None, None, False)

    observe("INSERT INTO tickets(id) VALUES ($1)")
    token = writes.active.set(True)
    try:

        async def child():
            observe("INSERT INTO notifications(id) VALUES ($1)")
            observe("UPDATE execution_steps_extra SET id=$1")
            observe("WITH row AS (DELETE FROM sandbox_jobs RETURNING *) SELECT * FROM row")
            observe("INSERT INTO execution_steps(id) VALUES ($1)")
            observe("INSERT INTO audit_records(id) VALUES ($1)")

        await asyncio.create_task(child())
    finally:
        writes.active.reset(token)
    assert writes.unexpected == {
        "insert tickets": 1,
        "insert notifications": 1,
        "update execution_steps_extra": 1,
        "delete sandbox_jobs": 1,
    }
    assert writes.allowed == {"insert execution_steps": 1, "insert audit_records": 1}
    assert not writes.background
