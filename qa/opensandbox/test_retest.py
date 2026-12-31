"""Exercise qualification paths with isolated test doubles only."""

import json
import secrets
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock, patch

from opensandbox.exceptions.sandbox import SandboxApiException

import evidence
import qualification as q


def valid():
    return {
        **q.CANDIDATE,
        "endpoint": "https://private.invalid",
        **{name: "sha256:" + "1" * 64 for name in q.PINS},
    }


def inventory(items, page=1, total=1, pages=1):
    return Obj(
        sandbox_infos=items,
        pagination=Obj(
            page=page, total_items=total, total_pages=pages, has_next_page=page < pages
        ),
    )


class Retest(unittest.IsolatedAsyncioTestCase):
    def test_invalid_private_copy(self):
        for endpoint in [
            "http://example.invalid",
            "https://user@example.invalid",
            "https://example.invalid?key=x",
            "https://example.invalid:99999",
            "https://example.invalid/path",
        ]:
            self.assertFalse(
                q.ready(dict(valid(), endpoint=endpoint), credential_present=True)
            )
        for key, value in [
            ("access_profile", "direct"),
            ("concurrency", True),
            ("ttl_seconds", 0),
            ("policy", {}),
            ("secret", "invalid"),
        ]:
            self.assertFalse(q.ready({**valid(), key: value}, credential_present=True))

    def test_packet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packet = evidence.template(valid())
            path = root / "index.json"
            artifact = root / "original"
            self.assertEqual(len(evidence.check(valid(), packet, root)), 23)
            for case, required in evidence.CASES.items():
                for key in required:
                    artifact.write_text("restricted marker " + case + key)
                    evidence.attach(valid(), packet, path, case, key, artifact)
            self.assertEqual(
                evidence.check(valid(), json.loads(path.read_text()), root), []
            )
            self.assertNotIn("restricted marker", path.read_text())
            self.assertTrue(
                evidence.check(
                    dict(valid(), endpoint="https://other.invalid"), packet, root
                )
            )
            (root / "P0-IT-04" / "foreign_sentinel.json").write_text("{}")
            self.assertEqual(
                evidence.check(valid(), packet, root), ["P0-IT-04.foreign_sentinel"]
            )

    async def asyncSetUp(self):
        self.record = {"correlation_id": "opaque", "elapsed_ms": {}}
        now = datetime.now(UTC)
        self.info = Obj(
            id="owned",
            metadata={"correlation_id": "opaque"},
            created_at=now,
            expires_at=now + timedelta(seconds=90),
            image=Obj(image="fixture/python@" + valid()["workload_digest"]),
        )
        self.manager = AsyncMock()
        self.box = AsyncMock()
        self.box.id = "owned"
        self.box.commands.run.return_value = Obj(
            exit_code=0,
            error=None,
            logs=Obj(stderr=[], stdout=[Obj(text='{"total_cents":2500}')]),
        )
        self.manager.list_sandbox_infos.return_value = inventory([self.info])
        self.manager.get_sandbox_info.side_effect = [
            self.info,
            SandboxApiException("missing", status_code=404),
        ]
        self.enterContext(
            patch.object(q.SandboxManager, "create", return_value=self.manager)
        )
        self.create = self.enterContext(
            patch.object(q.Sandbox, "create", return_value=self.box)
        )

    async def run_trial(self):
        await q.trial(valid(), secrets.token_hex(16), "fixture/python", self.record)

    async def test_known_instance(self):
        await self.run_trial()
        self.assertIs(self.create.await_args.kwargs["secure_access"], False)
        self.assertTrue(
            self.create.await_args.kwargs["connection_config"].use_server_proxy
        )
        self.box.destroy.assert_awaited_once()
        self.assertEqual(self.record["cleanup"], "sdk_404_pending_observer")
        self.assertEqual(
            list(self.record["elapsed_ms"]),
            ["create", "write", "run", "destroy", "inspect"],
        )
        self.assertNotIn("private.invalid", str(self.record))

    async def test_ambiguous_create(self):
        self.create.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            await self.run_trial()
        self.create.assert_awaited_once()
        self.box.commands.run.assert_not_awaited()
        self.box.destroy.assert_not_awaited()
        self.assertEqual(self.record["lookup"], "unverified_matches")

    async def test_foreign_owner(self):
        self.info.metadata = {}
        with self.assertRaises(ValueError):
            await self.run_trial()
        self.box.destroy.assert_not_awaited()
        self.box.close.assert_awaited_once()

    async def test_failed_command(self):
        self.box.commands.run.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            await self.run_trial()
        self.box.destroy.assert_awaited_once()

    async def test_destroy_timeout(self):
        self.box.destroy.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            await self.run_trial()
        self.assertEqual(self.record["cleanup"], "unknown")
        self.create.assert_awaited_once()

    async def test_inconclusive_inspection(self):
        self.manager.get_sandbox_info.side_effect = [
            self.info,
            SandboxApiException("denied", status_code=403),
        ]
        with self.assertRaises(SandboxApiException):
            await self.run_trial()
        self.assertEqual(self.record["cleanup"], "unknown")

    async def test_foreign_second_page(self):
        foreign = Obj(id="other", metadata={})
        self.manager.list_sandbox_infos.side_effect = [
            inventory([self.info], 1, 2, 2),
            inventory([foreign], 2, 2, 2),
        ]
        with self.assertRaises(ValueError):
            await self.run_trial()
        self.assertEqual(self.record["lookup"], "unknown")
        self.box.commands.run.assert_not_awaited()
        self.box.destroy.assert_awaited_once()
