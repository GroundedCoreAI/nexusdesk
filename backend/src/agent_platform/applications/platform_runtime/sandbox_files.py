"""File bridge for a bound OpenSandbox command. No storage credentials enter the box."""

import hashlib
import ssl
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from agent_platform.business_capabilities.attachments import artifacts, ingestion, projects, service
from agent_platform.core_platform.authorization.bindings import restore_binding
from agent_platform.core_platform.platform_services.integrations.sandbox.codex_runs import (
    Claim,
    Publication,
)
from agent_platform.core_platform.platform_services.persistence.store import DomainError
from agent_platform.core_platform.platform_services.platform_settings.settings import Settings

from .attachment_inputs import budget
from .attachment_tools import AttachmentTools, Empty

if TYPE_CHECKING:
    from opensandbox import Sandbox

# The probe runs in the task image. Never interpolate a path into a shell command.
PROJECT_DIRS = """
import os,sys
directory,path=sys.argv[1:]
parts=path.split('/')
if any(not p or p.startswith('.') for p in parts): raise ValueError()
flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
root=os.open(directory,flags)
for part in parts[:-1]:
    try: os.mkdir(part,0o700,dir_fd=root)
    except FileExistsError: pass
    root=os.open(part,flags,dir_fd=root)
"""


PROBE = """
import hashlib,os,stat,sys
directory,name,size,mode=sys.argv[1:]
root=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
*parents,name=name.split('/')
for part in parents:
    if not part or part.startswith('.'): raise ValueError()
    root=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=root)
fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=root)
info=os.fstat(fd)
if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size!=int(size):
    sys.exit(1)
if mode=='input' and (info.st_uid!=0 or info.st_mode&0o222 or os.fstat(root).st_uid!=0 or os.fstat(root).st_mode&0o022):
    sys.exit(1)
with os.fdopen(fd,'rb') as f:
    print(hashlib.sha256(f.read(int(size)+1)).hexdigest())
"""


@dataclass
class SandboxFiles:
    engine: AsyncEngine
    settings: Settings
    runtime: dict
    claim: Claim
    box: "Sandbox"

    async def check(self, c: AsyncConnection) -> None:
        if not self.settings.opensandbox_artifacts_enabled:
            raise DomainError("artifacts_disabled", 403)
        await artifacts.authorize(c, restore_binding(self.runtime), self.claim, self.box.id)
        if self.runtime["config"].get("attachment_ids"):
            files = await AttachmentTools(None, self.engine, self.runtime).invoke(
                c, "list_attachments", Empty()
            )
            if [f["id"] for f in files] != self.runtime["config"]["attachment_ids"]:
                raise DomainError("attachment_denied", 403)

    async def probe(self, kind: str, name: str, size: int, digest: str) -> None:
        result = await self.box.commands.run(
            [
                "/usr/bin/python3",
                "-I",
                "-S",
                "-c",
                PROBE,
                "/workspace/" + kind,
                name,
                str(size),
                kind,
            ]
        )
        if (
            result.exit_code != 0
            or result.error
            or "".join(x.text for x in result.logs.stdout).strip() != digest
        ):
            raise DomainError("artifact_invalid_file", 422)

    async def send_input(self, name: str, raw: bytes, digest: str) -> None:
        from .sandbox_deployment import qualified_client

        client = qualified_client(self.settings)
        key = self.settings.opensandbox_input_key.get_secret_value()
        if not client or len(key) != 64:
            raise DomainError("artifact_input_unavailable", 503)
        async with httpx.AsyncClient(
            verify=ssl.create_default_context(), trust_env=False, follow_redirects=False, timeout=15
        ) as http:
            response = await http.put(
                f"https://{client.domain}/internal/inputs",
                content=raw,
                headers={
                    "Authorization": "Bearer " + key,
                    "X-Sandbox": str(UUID(str(self.box.id))),
                    "X-Correlation": self.claim.correlation_id.hex,
                    "X-Input": name,
                    "X-Content-SHA256": digest,
                },
            )
        if response.status_code != 204:
            raise DomainError("artifact_input_unavailable", 503)

    async def stage(self, available: int) -> None:
        binding = restore_binding(self.runtime)
        ids = [UUID(x) for x in self.runtime["config"].get("attachment_ids", [])]
        async with self.engine.begin() as c:
            await self.check(c)
            items = [await service.owned(c, binding, aid) for aid in ids]
            budget([(i["name"], i["size_bytes"]) for i in items], available)
        for n, aid in enumerate(ids, 1):
            async with self.engine.begin() as c:
                await self.check(c)
                item = await service.owned(c, binding, aid, "*", lock=" FOR SHARE")
                raw = await ingestion.original(item, self.settings)
            name = f"input-{n:02d}." + service.limits(item["name"])[0]
            await self.send_input(name, raw, item["digest"])
            await self.probe("input", name, len(raw), item["digest"])
            async with self.engine.begin() as c:
                await self.check(c)

    async def restore_project(
        self, sid: UUID, version: int, digest: str, available: int
    ) -> dict[str, bytes]:
        async with self.engine.begin() as c:
            await self.check(c)
            tree = await projects.restore(
                c, self.settings, restore_binding(self.runtime), sid, version, digest
            )
        budget([(path.rsplit("/", 1)[-1], len(raw)) for path, raw in tree.items()], available)
        for path, raw in tree.items():
            async with self.engine.begin() as c:
                await self.check(c)
            if "/" in path:
                result = await self.box.commands.run(
                    ["/usr/bin/python3", "-I", "-S", "-c", PROJECT_DIRS, "/workspace/project", path]
                )
                if result.exit_code != 0 or result.error:
                    raise DomainError("invalid_project_manifest", 422)
            await self.box.files.write_file("/workspace/project/" + path, raw, mode=600)
            await self.probe("project", path, len(raw), hashlib.sha256(raw).hexdigest())
        async with self.engine.begin() as c:
            await self.check(c)
        return tree

    async def collect(
        self,
        outputs: list[artifacts.Output],
        available: int,
        paths: dict[str, str] | None = None,
        parent: UUID | None = None,
    ) -> Publication:
        """After writers stop, extract the declared flat output set only."""
        budget([(o.name, o.size) for o in outputs], available)
        outputs = list(outputs)
        paths = dict(paths or {})
        names = {o.name for o in outputs}
        if len(names) != len(outputs) or (
            paths
            and (
                not set(paths) <= names
                or len(set(paths.values())) != len(paths)
                or not all(projects.allowed(p) for p in paths.values())
            )
        ):
            raise DomainError("invalid_artifact_manifest", 422)
        binding = restore_binding(self.runtime)
        prepared = []
        for out in outputs:
            async with self.engine.begin() as c:
                await self.check(c)
            await self.probe("output", out.name, out.size, out.digest)
            stream = await self.box.files.read_bytes_stream(
                "/workspace/output/" + out.name, range_header=f"bytes=0-{out.size}"
            )
            data = bytearray()
            try:
                async for chunk in stream:
                    if len(data) + len(chunk) > out.size:
                        raise DomainError("attachment_too_large", 413)
                    data.extend(chunk)
            finally:
                await stream.aclose()
            await self.probe("output", out.name, out.size, out.digest)
            prepared.append(
                await artifacts.prepare(
                    self.engine, self.settings, binding, self.claim, self.box.id, out, bytes(data)
                )
            )

        async def publish(c: AsyncConnection, row: dict) -> list[dict]:
            if row["correlation_id"] != self.claim.correlation_id:
                raise DomainError("artifact_denied", 403)
            await self.check(c)
            refs = [await item.publish(c, binding, self.claim.correlation_id) for item in prepared]
            if paths:
                files = {
                    paths[o.name]: ref
                    for o, ref in zip(outputs, refs, strict=True)
                    if o.name in paths
                }
                refs.append(
                    {
                        "project": await projects.save(
                            c, binding, self.claim.correlation_id, files, parent
                        )
                    }
                )
            return refs

        return publish

    async def collect_outputs(self, available: int, exports=None) -> Publication | None:
        """Enumerate a bounded flat directory, then recheck each file during transfer."""
        import json

        manifest = """
import hashlib,json,os,stat
root=os.open('/workspace/output',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
items=[]
total=0
with os.scandir(root) as entries:
    for entry in entries:
        if len(items)>=20 or not entry.is_file(follow_symlinks=False):
            raise ValueError()
        fd=os.open(entry.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=root)
        with os.fdopen(fd,'rb') as f:
            info=os.fstat(fd)
            total+=info.st_size
            if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or total>104857600:
                raise ValueError()
            items.append([entry.name,info.st_size,hashlib.sha256(f.read(info.st_size+1)).hexdigest()])
print(json.dumps(items))
"""
        result = await self.box.commands.run(["/usr/bin/python3", "-I", "-S", "-c", manifest])
        raw = "".join(line.text for line in result.logs.stdout)
        if result.error or result.exit_code != 0 or len(raw) > 65536:
            raise DomainError("invalid_artifact_manifest", 422)
        rows = json.loads(raw)
        if not isinstance(rows, list) or len(rows) > 20:
            raise DomainError("invalid_artifact_manifest", 422)
        outputs = []
        for name, size, digest in rows:
            if (
                not name
                or "/" in name
                or "\\" in name
                or name in (".", "..")
                or type(size) is not int
                or size < 0
            ):
                raise DomainError("invalid_artifact_manifest", 422)
            parent = exports.parents.get(name) if exports else None
            outputs.append(artifacts.Output(name, size, digest, parent))
        if not outputs:
            return None
        return await self.collect(
            outputs,
            available,
            exports.paths if exports else None,
            exports.snapshot if exports else None,
        )
