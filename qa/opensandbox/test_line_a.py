"""Offline Line A regressions. No external endpoints or real deployment credentials."""

import importlib.util
import inspect
import secrets
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import codex_fixture
import codex_trial
import desktop_trial
import httpx
import receipt_trial
from opensandbox.pool_async import (
    AcquirePolicy,
    SandboxPoolAsync,
    policy_falls_through_to_direct_create,
)

root = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "manage", root / "deploy/opensandbox/manage.py"
)
manage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(manage)


class Deployment(unittest.TestCase):
    @patch.object(manage.subprocess, "check_output")
    @patch.object(manage, "cache")
    def test_local_id_is_never_a_release_digest(self, cache, inspect_image):
        image = "sha256:" + "a" * 64
        endpoint = "https://127.0.0.1:18443"
        with self.assertRaises(ValueError):
            manage.pins(image)
        for target, ref in [
            (endpoint, "nexusdesk-tools:d-local"),
            ("https://example.invalid", image),
        ]:
            with self.assertRaises(ValueError):
                manage.desktop_cache(target, ref)
        cache.assert_not_called()
        inspect_image.return_value = image
        manage.desktop_cache(endpoint, image)
        cache.assert_called_once_with(manage.pins(), False)
        inspect_image.return_value = "sha256:" + "b" * 64
        with self.assertRaises(ValueError):
            manage.desktop_cache(endpoint, image)

    def test_nearest_rank(self):
        samples = [{"ready": i} for i in range(20, 0, -1)]
        with self.assertRaises(ValueError):
            desktop_trial.summarize(samples[:1])
        self.assertEqual(desktop_trial.summarize(samples), {"ready": [10, 19]})

    def test_sdk_pool_policy(self):
        default = (
            inspect.signature(SandboxPoolAsync.acquire).parameters["policy"].default
        )
        self.assertTrue(policy_falls_through_to_direct_create(default))
        for policy in (AcquirePolicy.FAIL_FAST, AcquirePolicy.RETRY_NEXT_IDLE):
            self.assertFalse(policy_falls_through_to_direct_create(policy))

    def test_distinct_projects(self):
        self.assertNotEqual(
            manage.project_name("demo-a"), manage.project_name("demo-b")
        )
        self.assertEqual(manage.project_name("demo-a"), "demo-a-opensandbox")
        for bad in ("", "-p", "../bad"):
            with self.assertRaises(ValueError):
                manage.project_name(bad)

    def test_pins_and_origins(self):
        self.assertEqual(len(manage.pins()), 3)
        for bad in (
            "http://example.invalid",
            "https://example.invalid/extra",
            "https://example.invalid:65536",
        ):
            with self.assertRaises(ValueError):
                manage.origin(bad)
        with self.assertRaises(ValueError):
            manage.pins("example.invalid/codex:latest")

    @patch.object(manage.http.client, "HTTPSConnection")
    def test_gateway(self, connection):
        key = secrets.token_hex()
        client = connection.return_value
        for statuses in ([200, 401, 200], [200, 200], [200, 403, 401], [302]):
            client.reset_mock()
            client.getresponse.side_effect = [
                SimpleNamespace(
                    status=s, read=lambda limit: b'{"items":[],"pagination":{}}'
                )
                for s in statuses
            ]
            if statuses[-1] == 200 and len(statuses) == 3:
                manage.verify("https://example.invalid", key)
            else:
                with self.assertRaises(ValueError):
                    manage.verify("https://example.invalid", key)
            for i, c in enumerate(client.request.call_args_list):
                self.assertEqual(c.args[0], "GET")
                self.assertEqual(bool(c.kwargs["headers"]), i == 2)

    @patch.object(manage.subprocess, "run")
    def test_no_create_on_missing_cache(self, run):
        run.side_effect = manage.subprocess.CalledProcessError(1, "docker")
        with self.assertRaises(manage.subprocess.CalledProcessError):
            manage.cache(manage.pins(), False)
        self.assertEqual(run.call_args.args[0][:3], ["docker", "image", "inspect"])

    @patch.object(manage, "compose")
    @patch.object(manage, "verify", side_effect=ValueError("denied"))
    def test_external_failure_never_provisions(self, verify, compose):
        with (
            patch.dict(
                manage.os.environ,
                {
                    "NEXUSDESK_OPENSANDBOX_MODE": "external",
                    "AGENT_OPENSANDBOX_API_KEY": secrets.token_hex(),
                    "AGENT_OPENSANDBOX_ENDPOINT": "https://example.invalid",
                },
                clear=True,
            ),
            patch.object(manage.sys, "argv", ["manage.py", "prepare"]),
            self.assertRaises(ValueError),
        ):
            manage.main()
        verify.assert_called_once()
        compose.assert_not_called()

    def test_protocol_validation(self):
        with self.assertRaises(ValueError):
            codex_fixture.rpc_reply(b'{"id":2,"result":{}}', 1)
        self.assertEqual(codex_fixture.rpc_reply(b'{"id":1,"result":{}}', 1), {})
        with self.assertRaises(ValueError):
            list(codex_fixture.parse_events([b'{"type":"turn.', b'completed"}\n{']))
        self.assertEqual(
            list(codex_fixture.parse_events([b'{"n":', b"1}\n"])), [{"n": 1}]
        )


class Remote(unittest.IsolatedAsyncioTestCase):
    async def test_loss_is_scoped_to_one_success(self):
        hook = receipt_trial.DropReceipt("POST", "/v1/sandboxes")

        def response(method, status):
            return httpx.Response(
                status,
                request=httpx.Request(method, "https://fixture.invalid/v1/sandboxes"),
            )

        await hook(response("GET", 200))
        self.assertEqual(hook.requests, 0)
        with self.assertRaises(httpx.ReadTimeout):
            await hook(response("POST", 202))
        await hook(response("POST", 202))
        self.assertEqual(hook.requests, 2)

    async def test_interrupt_preserves_instance(self):
        box = AsyncMock()
        box.commands.run.side_effect = [
            SimpleNamespace(id="job"),
            SimpleNamespace(error=None, exit_code=0),
        ]
        box.commands.get_command_status.side_effect = [
            SimpleNamespace(running=True),
            SimpleNamespace(running=False, exit_code=-1),
        ]
        await receipt_trial.interrupt(box)
        box.commands.interrupt.assert_awaited_once_with("job")
        box.kill.assert_not_awaited()
        box.destroy.assert_not_awaited()

    async def test_codex_project_staging(self):
        manager, box = AsyncMock(), AsyncMock()
        box.id = "instance"
        now = datetime.now(timezone.utc)
        manager.get_sandbox_info.return_value = SimpleNamespace(
            id=box.id,
            metadata={"correlation_id": "trial"},
            created_at=now,
            expires_at=now + timedelta(seconds=150),
            image=SimpleNamespace(image="expected"),
        )
        manager.get_sandbox_info.side_effect = [
            manager.get_sandbox_info.return_value,
            codex_trial.SandboxApiException(status_code=404),
        ]
        box.commands.run.side_effect = TimeoutError
        with (
            patch.object(codex_trial.SandboxManager, "create", return_value=manager),
            patch.object(codex_trial.Sandbox, "create", return_value=box),
            patch.object(codex_trial, "lookup", return_value="owned_match"),
            self.assertRaises(TimeoutError),
        ):
            await codex_trial.probe(
                "https://fixture.invalid",
                secrets.token_hex(),
                "expected",
                {"correlation_id": "trial", "elapsed_ms": {}},
            )
        target = "/workspace/project/trial.py"
        self.assertEqual(box.files.write_file.await_args.args[0], target)
        self.assertEqual(box.commands.run.await_args.args[0], ["python3", "-I", target])
        self.assertEqual(
            box.commands.run.await_args.kwargs["opts"].working_directory,
            "/workspace/project",
        )
        box.destroy.assert_awaited_once()

    async def test_refuse_before_upload(self):
        for case in ("image", "expiry", "foreign"):
            manager, box = AsyncMock(), AsyncMock()
            box.id = "instance"
            now = datetime.now(timezone.utc)
            manager.get_sandbox_info.return_value = SimpleNamespace(
                id=box.id,
                metadata={"correlation_id": "other" if case == "foreign" else "trial"},
                created_at=now,
                expires_at=now + timedelta(seconds=200 if case == "expiry" else 150),
                image=SimpleNamespace(image="other" if case == "image" else "expected"),
            )
            with (
                patch.object(
                    codex_trial.SandboxManager, "create", return_value=manager
                ),
                patch.object(codex_trial.Sandbox, "create", return_value=box),
                self.assertRaises(ValueError),
            ):
                await codex_trial.probe(
                    "https://fixture.invalid",
                    secrets.token_hex(),
                    "expected",
                    {"correlation_id": "trial", "elapsed_ms": {}},
                )
            box.files.write_file.assert_not_awaited()
            self.assertEqual(box.destroy.await_count, int(case != "foreign"))
            manager.close.assert_awaited_once()
