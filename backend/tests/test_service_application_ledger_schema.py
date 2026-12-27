import importlib.util
import inspect
from pathlib import Path

MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "migrations"
    / "versions"
    / "0059_service_application_conversation_ledger.py"
)


def _migration_module():
    spec = importlib.util.spec_from_file_location(
        "service_application_conversation_ledger",
        MIGRATION_PATH,
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_0059_declares_shared_ledger_tables_and_short_revision():
    module = _migration_module()
    assert module.revision == "0059_service_app_conversation"
    assert len(module.revision) <= 32
    assert module.down_revision == "0058_service_application_v2"

    upgrade = inspect.getsource(module.upgrade).lower()
    for table in (
        "service_application_conversations",
        "service_application_messages",
        "service_application_turns",
    ):
        assert f"create table {table}" in upgrade
    assert "kind in ('customer', 'debug')" in upgrade
    assert "runtime_run_id uuid null unique" in upgrade
    assert "idempotency_key" in upgrade
    assert "r.source='business'" in upgrade
