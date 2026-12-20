"""Offline Phase 0 probes. No request can leave the SDK mock transport."""

import json
import secrets
import unittest
from datetime import timedelta
from importlib.metadata import version
from uuid import uuid4

import httpx
from opensandbox import Sandbox, SandboxManager
from opensandbox.config import ConnectionConfig
from opensandbox.exceptions.sandbox import SandboxException
from opensandbox.models.sandboxes import NetworkPolicy, SandboxFilter
from opensandbox.transport.retry import RetryPolicy

from qualification import CANDIDATE, ready, recovery


class Compatibility(unittest.IsolatedAsyncioTestCase):
    def test_manifest(self):
        self.assertFalse(ready(CANDIDATE, credential_present=True))
        valid = dict(CANDIDATE, endpoint="https://fixture.invalid")
        for key in ("server", "execd", "egress", "workload"):
            valid[key + "_digest"] = "sha256:" + "1" * 64
        self.assertTrue(ready(valid, credential_present=True))
        self.assertFalse(ready(valid, credential_present=False))
        for key in valid:
            self.assertFalse(ready({**valid, key: None}, credential_present=True), key)

    def test_inventory(self):
        for count, complete, owned, expired, absent, expected in [
            (1, True, True, False, False, "cleanup"),
            (1, True, False, True, True, "hold"),
            (2, True, True, True, True, "hold"),
            (0, False, False, True, True, "hold"),
            (0, True, False, False, True, "hold"),
            (0, True, False, True, False, "hold"),
            (0, True, False, True, True, "release"),
        ]:
            self.assertEqual(
                recovery(
                    count,
                    complete=complete,
                    owned=owned,
                    expired=expired,
                    independently_absent=absent,
                ),
                expected,
            )

    async def test_sdk_wire(self):
        self.assertEqual(version("opensandbox"), "1.3.1")
        requests = []

        async def interrupt(request):
            requests.append(request)
            raise httpx.ReadTimeout("synthetic lost acknowledgement", request=request)

        config = ConnectionConfig(
            domain="fixture.invalid",
            protocol="https",
            api_key=secrets.token_hex(16),
            transport=httpx.MockTransport(interrupt),
            disable_metrics=True,
            retry_policy=RetryPolicy(max_retries=0, wake_retry_enabled=False),
        )
        metadata = {"correlation_id": uuid4().hex}
        with self.assertRaises((SandboxException, httpx.ReadTimeout)):
            await Sandbox.create(
                image="fixture.invalid/python@sha256:" + "1" * 64,
                timeout=timedelta(seconds=90),
                metadata=metadata,
                resource={"cpu": "500m", "memory": "256Mi"},
                network_policy=NetworkPolicy(defaultAction="deny", egress=[]),
                connection_config=config,
            )
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].method, "POST")
        body = json.loads(requests[0].content)
        self.assertEqual(body["metadata"], metadata)
        self.assertEqual(body["timeout"], 90)
        self.assertEqual(body["networkPolicy"], {"defaultAction": "deny", "egress": []})
        manager = await SandboxManager.create(connection_config=config)
        try:
            with self.assertRaises((SandboxException, httpx.ReadTimeout)):
                await manager.list_sandbox_infos(
                    SandboxFilter(metadata=metadata, page=2, page_size=10)
                )
        finally:
            await manager.close()
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[1].method, "GET")
        self.assertIn(metadata["correlation_id"], str(requests[1].url))
        self.assertEqual(requests[1].url.params["page"], "2")
