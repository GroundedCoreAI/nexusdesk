import json

import pytest
from pg_ci import ROOT, history, selection


@pytest.mark.parametrize(
    "paths",
    [
        [],
        ["backend/migrations/versions/change.py"],
        ["backend/tests/test_access_control.py"],
        [ROOT + "unknown/service.py"],
        [ROOT + "memory/foo.py", "backend/src/agent_platform/core_platform/shared.py"],
        [ROOT + "memory/foo.py", ROOT + "agent_config/service.py"],
    ],
)
def test_uncertain_or_shared_changes_run_everything(paths):
    assert selection(paths) == "postgres"


def test_leaf_changes_keep_core_and_combine_dependencies():
    paths = [ROOT + "memory/helper.py", ROOT + "attachments/service.py", "docs/notes.md"]
    assert selection(paths) == "postgres and not (pg_analytics or pg_skills)"
    assert selection([ROOT + "knowledge/search.py"]) == "postgres and not (pg_analytics)"


def test_timings_require_disjoint_complete_shards(tmp_path):
    expected = {}
    for group in range(1, 5):
        assert history(tmp_path) == {}
        path = tmp_path / f"pg-times-{group}" / "times.json"
        path.parent.mkdir()
        data = {f"tests/test_x.py::test_{group}": group}
        path.write_text(json.dumps(data))
        expected.update(data)
    assert history(tmp_path) == expected
    for invalid in ['{"tests/test_x.py::test_1": 1}', '{"tests/a": -1}', "oops", "null"]:
        path.write_text(invalid)
        assert history(tmp_path) == {}
