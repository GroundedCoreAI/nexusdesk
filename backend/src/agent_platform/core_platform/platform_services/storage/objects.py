import asyncio
import hashlib
import os
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from agent_platform.core_platform.platform_services.persistence.store import DomainError

_LOCAL_BUCKET = "quickstart-skill-packages"


def _store_local_package(path: Path, content: bytes) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            temporary = Path(tmp.name)
            tmp.write(content)
        # Windows requires the temporary file handle to be closed before cleanup.
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.read_bytes() != content:
                raise DomainError("skill_package_digest_mismatch", 409) from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class S3Archive:
    """Thin boto3 wrapper with per-profile credentials.

    ``profile`` selects a credential set. ``skill`` points at the Skill package
    bucket and falls back field by field to the knowledge bucket, so an
    existing single-bucket deployment keeps working after the Skill library
    starts storing archives.
    """

    def __init__(self, settings, profile: str = "knowledge"):
        self.settings = settings
        self.profile = profile
        # Never silently redirect an incomplete S3 configuration to a local disk.
        self._local = (
            profile == "skill"
            and getattr(settings, "quickstart_mode", False)
            and not any(
                getattr(settings, f"{kind}_s3_{field}", None)
                for kind in ("skill", "knowledge")
                for field in ("endpoint", "bucket", "access_key", "secret_key")
            )
        )

    def _local_path(self, key: str) -> Path:
        # Hash the complete scoped object key. Never interpret caller data as a path.
        root = self.settings.model_credential_key_file.parent.parent / "skill-packages"
        return root / hashlib.sha256(key.encode()).hexdigest()

    async def put(self, key, content, content_type: str = "application/octet-stream"):
        if self._local:
            await asyncio.to_thread(_store_local_package, self._local_path(key), content)
            return {"bucket": _LOCAL_BUCKET, "key": key}
        bucket = self._resolve()[1]

        def upload():
            client = self._client()
            try:
                client.put_object(
                    Bucket=bucket,
                    Key=key,
                    Body=content,
                    ContentType=content_type,
                )
            finally:
                client.close()

        await asyncio.to_thread(upload)
        return {"bucket": bucket, "key": key}

    async def get(
        self, key: str, *, max_bytes: int | None = None, expected_bucket: str | None = None
    ) -> bytes:
        bucket = _LOCAL_BUCKET if self._local else self._resolve()[1]

        if expected_bucket is not None and expected_bucket != bucket:
            raise DomainError("skill_package_bucket_mismatch", 409)

        def download() -> bytes:
            if self._local:
                try:
                    with self._local_path(key).open("rb") as source:
                        data = source.read() if max_bytes is None else source.read(max_bytes + 1)
                except FileNotFoundError:
                    raise DomainError("skill_package_missing", 404) from None
                if max_bytes is not None and len(data) > max_bytes:
                    raise DomainError("skill_package_too_large", 413)
                return data
            client = self._client()
            try:
                response = client.get_object(Bucket=bucket, Key=key)
                try:
                    if max_bytes is None:
                        return response["Body"].read()
                    data = response["Body"].read(max_bytes + 1)
                    if len(data) > max_bytes:
                        raise DomainError("skill_package_too_large", 413)
                    return data
                finally:
                    response["Body"].close()
            finally:
                client.close()

        try:
            return await asyncio.to_thread(download)
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in ("NoSuchKey", "404", "NotFound"):
                raise DomainError("skill_package_missing", 404) from None
            raise DomainError("s3_unavailable", 503) from None
        except BotoCoreError:
            raise DomainError("s3_unavailable", 503) from None

    async def delete(self, key, *, strict: bool = False) -> None:
        if self._local:
            await asyncio.to_thread(self._local_path(key).unlink, missing_ok=True)
            return
        bucket = self._resolve()[1]

        def remove():
            client = self._client()
            try:
                client.delete_object(Bucket=bucket, Key=key)
            finally:
                client.close()

        try:
            await asyncio.to_thread(remove)
        except (ClientError, BotoCoreError):
            if strict:
                raise
            # Deletion of an immutable, digest-addressed object is best effort:
            # a leftover blob is garbage, never a correctness problem.
            return

    def configured(self) -> bool:
        if self._local:
            return True
        try:
            self._resolve()
        except DomainError:
            return False
        return True

    def _resolve(self):
        s = self.settings
        if self.profile == "skill":
            endpoint = s.skill_s3_endpoint or s.knowledge_s3_endpoint
            bucket = s.skill_s3_bucket or s.knowledge_s3_bucket
            access = s.skill_s3_access_key or s.knowledge_s3_access_key
            secret = s.skill_s3_secret_key or s.knowledge_s3_secret_key
        else:
            endpoint = s.knowledge_s3_endpoint
            bucket = s.knowledge_s3_bucket
            access = s.knowledge_s3_access_key
            secret = s.knowledge_s3_secret_key
        if not bucket or not access or not secret:
            raise DomainError("s3_not_configured", 503)
        return endpoint, bucket, access, secret

    def _client(self):
        endpoint, _bucket, access, secret = self._resolve()
        # Local development storage must stay reachable when a system proxy is set.
        local = bool(endpoint and urlsplit(endpoint).hostname in {"localhost", "127.0.0.1", "::1"})
        return boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access.get_secret_value(),
            aws_secret_access_key=secret.get_secret_value(),
            region_name="us-east-1",
            config=Config(
                connect_timeout=5,
                read_timeout=30,
                retries={"max_attempts": 1},
                s3={"addressing_style": "path"},
                **({"proxies": {}} if local else {}),
            ),
        )
