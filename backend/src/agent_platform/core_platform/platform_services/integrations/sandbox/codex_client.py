"""Execution-node SDK adapter. One origin, no direct data endpoints or create retries."""

import hashlib
import json
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit
from uuid import UUID

from opensandbox import Sandbox, SandboxManager
from opensandbox.exceptions.sandbox import SandboxApiException, SandboxException
from opensandbox.models.sandboxes import NetworkPolicy, SandboxFilter

from .codex_lifecycle import Instance, Limits, Page
from .opensandbox_client import GatewayConnection

# Run before any tenant bytes arrive. Never rely on limits echoed in user metadata.
CHECK = """
import json,os,subprocess
from pathlib import Path
groups={}
for entry in Path('/proc/self/cgroup').read_text().splitlines():
    _,controllers,path=entry.split(':',2)
    if not path.startswith('/') or '..' in Path(path).parts:
        raise ValueError('invalid cgroup membership')
    for controller in controllers.split(','):
        groups[controller]=Path(path)
mounts={}
for entry in Path('/proc/self/mountinfo').read_text().splitlines():
    fields=entry.split()
    if fields[fields.index('-')+1] in ('cgroup','cgroup2'):
        mounts[Path(fields[4])]=Path(fields[3])
def read(controller,name):
    root=Path('/sys/fs/cgroup',controller).resolve(strict=True)
    current=groups[controller].relative_to(mounts[root])
    return (root/current/name).read_text().strip()
if Path('/sys/fs/cgroup/cgroup.controllers').exists():
    quota,period=map(int,read('','cpu.max').split())
    memory,pids=int(read('','memory.max')),int(read('','pids.max'))
else:
    quota,period=int(read('cpu','cpu.cfs_quota_us')),int(read('cpu','cpu.cfs_period_us'))
    memory,pids=int(read('memory','memory.limit_in_bytes')),int(read('pids','pids.max'))
if quota<=0 or period<=0:
    raise ValueError('unbounded cpu')
fs=os.statvfs('/workspace')
disk=fs.f_blocks*fs.f_frsize
if fs.f_flag & os.ST_RDONLY:
    expected={'/workspace/input','/workspace/output','/workspace/project','/workspace/tmp',
              '/home/ubuntu','/tmp','/dev/shm','/dev'}
    disk=0
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        parts=line.split()
        path,options,kind=parts[4],parts[5].split(','),parts[parts.index('-')+1]
        if 'rw' not in options:
            continue
        if path in expected:
            if kind!='tmpfs' or 'nosuid' not in options:
                raise ValueError('invalid temporary storage')
            st=os.statvfs(path)
            if st.f_blocks<=0:
                raise ValueError('unbounded temporary storage')
            disk+=st.f_blocks*st.f_frsize
            expected.remove(path)
        elif path=='/opt/opensandbox':
            if os.access(path,os.W_OK) or any(os.access(f,os.W_OK) for f in Path(path).rglob('*')):
                raise ValueError('writable runtime')
        elif path=='/sys/fs/cgroup' and kind=='tmpfs' and not os.access(path,os.W_OK):
            continue
        elif kind not in ('proc','devpts','mqueue') and not (
            path in ('/proc/kcore','/proc/keys','/proc/timer_list','/proc/sched_debug',
                     '/proc/latency_stats') and kind=='tmpfs' and Path(path).is_char_device()
        ):
            raise ValueError('unexpected writable mount')
    if expected or os.access('/workspace/input',os.W_OK):
        raise ValueError('missing storage isolation')
print(json.dumps([quota/period,memory,pids,
    disk,os.getuid(),os.path.exists('/var/run/docker.sock'),
    subprocess.check_output(['/opt/cli/node_modules/.bin/codex','--version'],text=True).strip()]))
"""


def verified_limits(data: str, limits: Limits) -> bool:
    cpu, memory, pids, disk, uid, socket, version = json.loads(data)
    return (
        cpu == limits.cpu
        and memory == limits.memory_mib * 1024**2
        and 0 < pids <= limits.processes
        and 0 < disk <= limits.disk_mib * 1024**2
        and uid == 1000
        and socket is False
        and version == "codex-cli 0.177.0"
    )


class CodexClient(GatewayConnection):
    @staticmethod
    def identity(settings, policy: NetworkPolicy) -> tuple[str, str, str]:
        """Public pins suffice to register descriptors on an API without SDK keys."""
        endpoint = settings.opensandbox_endpoint
        image = settings.opensandbox_codex_image
        if (
            not re.fullmatch(r"https://[a-zA-Z0-9.-]+(?::[0-9]+)?/?", endpoint)
            or not re.fullmatch(
                r"[a-z0-9.-]+(?::[0-9]+)?(/[a-z0-9._-]+)+@sha256:[0-9a-f]{64}", image
            )
            or policy.default_action != "deny"
        ):
            raise ValueError("invalid remote Codex configuration")
        target = urlsplit(endpoint)
        if target.port == 0:
            raise ValueError("invalid gateway port")
        digest = hashlib.sha256(
            policy.model_dump_json(by_alias=True, exclude_none=True).encode()
        ).hexdigest()
        deployment = hashlib.sha256(
            f"{target.netloc.lower()}|{image}|{digest}".encode()
        ).hexdigest()
        return target.netloc, digest, deployment

    def __init__(self, settings, policy: NetworkPolicy):
        self.key = settings.opensandbox_api_key.get_secret_value()
        if len(self.key.strip()) < 32:
            raise ValueError("missing sandbox credential")
        self.image = settings.opensandbox_codex_image
        self.network = policy.model_copy(deep=True)
        self.domain, self.policy, self.deployment = self.identity(settings, self.network)
        self.commands: dict[str, str] = {}

    @asynccontextmanager
    async def manager(self) -> AsyncIterator[SandboxManager]:
        try:
            manager = await SandboxManager.create(connection_config=self.config())
            try:
                yield manager
            finally:
                await manager.close()
        except SandboxException:
            raise OSError("sandbox management unavailable") from None

    @asynccontextmanager
    async def connect(self, handle: str) -> AsyncIterator[Sandbox]:
        try:
            box = await Sandbox.connect(
                handle, connection_config=self.config(), connect_timeout=timedelta(seconds=5)
            )
            try:
                yield box
            finally:
                await box.close()
        except SandboxException:
            raise OSError("sandbox data channel unavailable") from None

    def metadata(self, correlation):
        return {
            "correlation_id": correlation.hex,
            # OpenSandbox labels are limited to 63 characters. Keep all 256 bits.
            "deployment": self.deployment[:32],
            "deployment2": self.deployment[32:],
            "policy": self.policy[:32],
            "policy2": self.policy[32:],
        }

    async def create(self, correlation: UUID, limits: Limits, deadline: datetime) -> str:
        if (
            limits != Limits()
            or not datetime.now(UTC) < deadline <= datetime.now(UTC) + limits.lifetime
        ):
            raise ValueError("invalid lifetime")
        try:
            box = await Sandbox.create(
                image=self.image,
                metadata=self.metadata(correlation),
                timeout=limits.lifetime,
                ready_timeout=timedelta(seconds=12),
                network_policy=self.network,
                resource={
                    "cpu": str(limits.cpu),
                    "memory": f"{limits.memory_mib}Mi",
                    "disk": f"{limits.disk_mib}Mi",
                },
                connection_config=self.config(),
            )
            try:
                return box.id
            finally:
                await box.close()
        except SandboxException:
            raise OSError("unconfirmed creation") from None

    async def search(self, correlation: UUID, page: int) -> Page:
        meta = self.metadata(correlation)
        async with self.manager() as manager:
            result = await manager.list_sandbox_infos(
                SandboxFilter(metadata=meta, page=page, page_size=10)
            )
        for item in result.sandbox_infos:
            if any((item.metadata or {}).get(k) != v for k, v in meta.items()):
                raise ValueError("unfiltered listing")
        p = result.pagination
        if not p.has_next_page and p.total_pages > page:
            raise ValueError("truncated listing")
        return Page(
            p.page, p.total_items, tuple(item.id for item in result.sandbox_infos), p.has_next_page
        )

    async def inspect(self, handle: str) -> Instance | None:
        async with self.manager() as manager:
            try:
                info = await manager.get_sandbox_info(handle)
            except SandboxApiException as exc:
                if exc.status_code == 404:
                    return None
                raise
        meta = info.metadata or {}
        if not info.image or not info.expires_at or info.id != handle:
            raise ValueError("invalid sandbox identity")
        return Instance(
            info.id,
            UUID(hex=meta.get("correlation_id", "invalid")),
            meta.get("deployment", "") + meta.get("deployment2", ""),
            info.image.image,
            meta.get("policy", "") + meta.get("policy2", ""),
            Limits(),
            info.created_at,
            info.expires_at,
            info.status.state == "Running",
        )

    async def verify(self, box: Sandbox) -> None:
        if await box.get_egress_policy() != self.network:
            raise ValueError("egress drift")
        result = await box.commands.run(["/usr/bin/python3", "-I", "-c", CHECK])
        if (
            result.error
            or result.exit_code != 0
            or result.logs.stderr
            or not verified_limits("".join(line.text for line in result.logs.stdout), Limits())
        ):
            raise ValueError("unverified workload limits")

    async def interrupt(self, handle: str) -> None:
        if execution := self.commands.get(handle):
            async with self.connect(handle) as box:
                await box.commands.interrupt(execution)

    async def destroy(self, handle: str) -> None:
        async with self.manager() as manager:
            await manager.kill_sandbox(handle)
