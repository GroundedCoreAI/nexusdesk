"""Offline negative controls for the isolated rehearsal."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import server_recovery as recovery
from pydantic import SecretStr


class RecoveryGuards(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.settings = SimpleNamespace(
            database_url=SecretStr(recovery.DATABASE),
            opensandbox_codex_enabled=False,
            opensandbox_codex_qualification="a" * 64,
        )

    def test_shared_database_and_active_dispatch_refused_before_sdk(self):
        with patch.object(recovery, "configured_client") as sdk:
            self.settings.database_url = SecretStr("postgresql+asyncpg://localhost/shared")
            with self.assertRaisesRegex(ValueError, "isolated"):
                recovery.check_target(self.settings)
            self.settings.database_url = SecretStr(recovery.DATABASE)
            self.settings.opensandbox_codex_enabled = True
            with self.assertRaisesRegex(ValueError, "dispatch"):
                recovery.check_target(self.settings)
            sdk.assert_not_called()

    def test_mismatched_deployment_rejected(self):
        with patch.object(recovery, "configured_client") as sdk:
            sdk.return_value.deployment = "b" * 64
            with self.assertRaisesRegex(ValueError, "pins"):
                recovery.check_target(self.settings)

    async def test_stale_publication_must_be_fenced(self):
        runs = AsyncMock()
        with self.assertRaisesRegex(ValueError, "published"):
            await recovery.stale_owner(runs, object())
        runs.finish.side_effect = recovery.DomainError("codex_lease_lost", 409)
        await recovery.stale_owner(runs, object())

    async def test_relay_rejects_unexpected_authorization(self):
        client = SimpleNamespace(network="deny", deployment="a" * 64)
        box = AsyncMock()
        box.get_egress_policy.return_value = client.network
        result = box.commands.run.return_value
        result.error = None
        result.logs.stdout = [SimpleNamespace(text=f"204 {client.deployment} 200")]
        inventory = SimpleNamespace(
            error=None, exit_code=0, logs=SimpleNamespace(stdout=[SimpleNamespace(text="{}")])
        )
        box.commands.run.side_effect = [inventory, result]
        target = SimpleNamespace(model="10.1.1.1", mcp="10.1.1.2")
        with self.assertRaisesRegex(ValueError, "relay"):
            await recovery.probe(box, client, target)

    def test_recovery_requires_both_workers_to_exit_cleanly(self):
        with patch.object(recovery.multiprocessing, "get_context") as context:
            worker = context.return_value.Process.return_value
            worker.exitcode = None
            worker.is_alive.return_value = True
            with self.assertRaisesRegex(ValueError, "recovery worker"):
                recovery.competing_recovery()
            self.assertEqual(context.return_value.Process.call_count, 2)
            self.assertEqual(worker.kill.call_count, 2)

    def test_crash_requires_owner_death(self):
        with self.assertRaisesRegex(ValueError, "owner"):
            recovery.require_crash(0)
        with self.assertRaisesRegex(ValueError, "owner"):
            recovery.require_crash(None)
        recovery.require_crash(-9)
