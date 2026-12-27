"""Deployment initialization of the execution credential key (02 FR-1/FR-11).

The runtime vault refuses to create this key on purpose, so a fresh deployment
has no way to store its first execution credential unless initialization mints
one. These tests pin both halves: create when absent, and never replace a key
that stored ciphertext already depends on.
"""

import importlib.util
import inspect
import os
import stat
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _bootstrap():
    spec = importlib.util.spec_from_file_location(
        "nexusdesk_deploy_bootstrap", ROOT / "deploy/container/bootstrap.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bootstrap = _bootstrap()


def test_missing_key_is_created_with_full_entropy(tmp_path):
    key_file = tmp_path / "credentials" / "execution.key"
    assert bootstrap.ensure_execution_credential_key(0, key_file) is True
    created = key_file.read_bytes()
    assert len(created) == bootstrap.EXECUTION_KEY_BYTES
    # 32 bytes of urandom, not a Fernet token: the vault feeds this to HKDF and
    # uses the result as a Fernet key, so the file itself must stay raw.
    assert not created.startswith(b"gAAAAA")
    if os.name == "posix":
        assert stat.S_IMODE(key_file.stat().st_mode) == 0o600
        assert stat.S_IMODE(key_file.parent.stat().st_mode) == 0o700


def test_initialization_is_idempotent_and_never_rotates(tmp_path):
    key_file = tmp_path / "execution.key"
    assert bootstrap.ensure_execution_credential_key(0, key_file) is True
    first = key_file.read_bytes()
    assert bootstrap.ensure_execution_credential_key(0, key_file) is False
    assert key_file.read_bytes() == first
    # Even with credentials present, an existing key is left alone: rotating it
    # would strand every stored ciphertext.
    assert bootstrap.ensure_execution_credential_key(3, key_file) is False
    assert key_file.read_bytes() == first


def test_empty_key_file_is_treated_as_absent_when_nothing_is_encrypted(tmp_path):
    key_file = tmp_path / "execution.key"
    key_file.write_bytes(b"")
    assert bootstrap.ensure_execution_credential_key(0, key_file) is True
    assert len(key_file.read_bytes()) == bootstrap.EXECUTION_KEY_BYTES


def test_missing_key_with_stored_credentials_fails_closed(tmp_path):
    key_file = tmp_path / "execution.key"
    with pytest.raises(RuntimeError) as excinfo:
        bootstrap.ensure_execution_credential_key(2, key_file)
    assert "restore it before deployment" in str(excinfo.value)
    # Nothing is written: an invented key would silently make the stored
    # credentials undecryptable instead of reporting the loss.
    assert not key_file.exists()


def test_unreadable_key_path_is_reported_instead_of_overwritten(tmp_path):
    key_file = tmp_path / "execution.key"
    key_file.mkdir()
    with pytest.raises(RuntimeError) as excinfo:
        bootstrap.ensure_execution_credential_key(0, key_file)
    assert "unreadable" in str(excinfo.value)
    assert key_file.is_dir()


def test_initialization_runs_for_every_deployment_mode():
    """initialize_key is the shared step both modes execute after migrations."""
    source = inspect.getsource(bootstrap.initialize_key)
    assert "SELECT count(*) FROM execution_credentials" in source
    assert "ensure_execution_credential_key(" in source
    base_source = inspect.getsource(bootstrap.initialize_base)
    assert "await initialize_key(settings)" in base_source
    main_source = inspect.getsource(bootstrap.main)
    assert "asyncio.run(initialize_base(settings, mode))" in main_source
