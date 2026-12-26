from uuid import uuid4

import pytest

from agent_platform.core_platform.agent_execution.events.replay import (
    MAX_CURSOR,
    resolve_cursor,
    retention_gap,
    sse_payload,
)

# ---------------------------------------------------------------------------
# Pure helpers: cursor merge, gap classification, payload reservation
# ---------------------------------------------------------------------------


def test_cursor_merge_uses_strict_maximum_of_query_and_header():
    assert resolve_cursor(0, None) == 0
    assert resolve_cursor(5, None) == 5
    assert resolve_cursor(5, "9") == 9
    assert resolve_cursor(9, "5") == 9
    assert resolve_cursor(0, "0") == 0


@pytest.mark.parametrize(
    ("after", "last_event_id"),
    [
        (-1, None),
        (MAX_CURSOR + 1, None),
        (True, None),
        (0, ""),
        (0, "abc"),
        (0, "-1"),
        (0, str(MAX_CURSOR + 1)),
        (0, "1.5"),
    ],
)
def test_invalid_cursors_are_rejected(after, last_event_id):
    with pytest.raises(ValueError):
        resolve_cursor(after, last_event_id)


def test_retention_gap_is_only_below_a_positive_floor():
    assert retention_gap(10, 0) is False
    assert retention_gap(5, 5) is False
    assert retention_gap(6, 5) is False
    assert retention_gap(4, 5) is True
    assert retention_gap(0, 5) is True


def test_sse_payload_preserves_every_existing_key_and_adds_only_reserved_metadata():
    row = {
        "seq": 7,
        "type": "extension.note",
        "data": {"note": "hello", "count": 2},
        "event_id": uuid4(),
        "schema_version": "v1",
        "source": "engine_native",
        "trace_id": "trace-1",
    }
    payload = sse_payload(row)

    assert payload["note"] == "hello"
    assert payload["count"] == 2
    assert payload["_execution"] == {
        "event_id": str(row["event_id"]),
        "schema_version": "v1",
        "source": "engine_native",
        "trace_id": "trace-1",
    }
    # No existing key is moved, renamed, or dropped.
    assert set(payload) == {"note", "count", "_execution"}


def test_reserved_execution_key_overrides_untrusted_payload_content():
    row = {
        "data": {"_execution": {"event_id": "client-forged"}, "note": "x"},
        "event_id": uuid4(),
        "schema_version": "v1",
        "source": "platform",
        "trace_id": None,
    }
    payload = sse_payload(row)
    assert payload["_execution"]["event_id"] == str(row["event_id"])
    assert payload["note"] == "x"


def test_platform_event_metadata_defaults_are_stable():
    row = {"data": {"output": "ok"}, "event_id": uuid4()}
    payload = sse_payload(row)
    assert payload == {
        "output": "ok",
        "_execution": {
            "event_id": str(row["event_id"]),
            "schema_version": "v1",
            "source": "platform",
            "trace_id": None,
        },
    }
