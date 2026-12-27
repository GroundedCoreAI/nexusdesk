"""Authenticated encryption with an installation key, never a database-stored master key."""

import json
import os
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from agent_platform.core_platform.platform_services.persistence.store import DomainError


class CredentialVault:
    def __init__(self, path: Path):
        self.path = path

    def _publish_key(self):
        """Create the installation key atomically, without replacing a concurrent key."""
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, temporary = tempfile.mkstemp(dir=self.path.parent, prefix=".key-")
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(Fernet.generate_key())
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary, self.path)
            except FileExistsError:
                pass
        finally:
            os.unlink(temporary)

    def cipher(self, create=False):
        if create and not self.path.exists():
            try:
                self._publish_key()
            except OSError:
                raise DomainError("model_credential_key_unavailable", 503) from None
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            # No file at all. Either a first deployment that has not stored a
            # credential yet, or a key that was lost and has to be restored --
            # the operator decides which, so name the absence instead of
            # lumping it in with a corrupt or unreadable file.
            raise DomainError("model_credential_key_missing", 503) from None
        except OSError:
            # Present but unreadable: permissions, or the path is a directory.
            raise DomainError("model_credential_key_unavailable", 503) from None
        try:
            return Fernet(raw)
        except ValueError:
            # The file exists but is not a valid Fernet key: truncated, empty,
            # or overwritten by something else. Stored secrets stay unreadable
            # until the correct key is restored, so this must not be confused
            # with a missing file.
            raise DomainError("model_credential_key_invalid", 503) from None

    def encrypt(self, secret, tenant, identifier, spec, create=False):
        value = {
            "secret": secret,
            "tenant": tenant,
            "connection": str(identifier),
            "address": spec["base_url"],
            "protocol": spec["protocol"],
        }
        return self.cipher(create).encrypt(json.dumps(value).encode()).decode()

    def decrypt(self, encrypted, tenant, identifier, spec):
        try:
            value = json.loads(self.cipher().decrypt(encrypted.encode()))
        except (InvalidToken, ValueError, KeyError):
            raise DomainError("model_credential_decryption_failed", 503) from None
        if (
            value.get("tenant"),
            value.get("connection"),
            value.get("address"),
            value.get("protocol"),
        ) != (tenant, str(identifier), spec["base_url"], spec["protocol"]):
            raise DomainError("model_credential_binding_mismatch", 409)
        return value["secret"]
