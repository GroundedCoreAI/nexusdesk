"""Measure SQL during ASGI simulation requests without logging SQL or parameters."""

import asyncio
import re
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import event

from agent_platform.core_platform.platform_services.monitoring.service import MonitoringService

_DML = re.compile(
    r"\b(insert\s+into|update|delete\s+from|merge\s+into|truncate(?:\s+table)?)\s+"
    r'(?:public\.)?"?([a-z_][a-z_0-9]*)"?',
    re.IGNORECASE,
)
_ALLOWED = {
    "insert execution_step_streams",
    "update execution_step_streams",
    "insert execution_steps",
    "insert audit_records",
}
_MONITOR = {"monitor_checks", "monitor_scans", "notifications"}


class SimulationWrites:
    def __init__(self):
        self.allowed = Counter()
        self.background = Counter()
        self.unexpected = Counter()
        self.active = ContextVar("simulation_request", default=False)

    def observe(self, conn, cursor, statement, parameters, context, executemany):
        sql = statement.lstrip().lower()
        if not sql.startswith(("insert", "update", "delete", "merge", "truncate", "with")):
            return
        # A CTE may itself contain DML. Skip the upsert clause on a stream insert.
        for match in _DML.finditer(sql):
            op, table = match.groups()
            if op == "update" and table == "set":
                continue
            key = op.split()[0] + " " + table
            if self.active.get() and key in _ALLOWED:
                self.allowed[key] += 1
            elif (
                not self.active.get()
                and table in _MONITOR
                and getattr(asyncio.current_task().get_coro(), "cr_code", None)
                is MonitoringService.serve.__code__
            ):
                self.background[key] += 1
            else:
                self.unexpected[key] += 1

    @contextmanager
    def watch(self, runtime):
        engine = runtime.repository.engine.sync_engine
        token = self.active.set(True)
        event.listen(engine, "before_cursor_execute", self.observe)
        try:
            yield
        finally:
            event.remove(engine, "before_cursor_execute", self.observe)
            self.active.reset(token)
