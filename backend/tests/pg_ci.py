"""Build one PostgreSQL plan shared by every shard. Unmarked tests are always core."""

import json
import sys
from pathlib import Path

# Only these leaf changes are eligible for narrower PR runs.
AREAS = {
    "attachments": {"knowledge"},
    "knowledge": {"knowledge", "skills", "memory"},
    "memory": {"memory"},
    "skill_library": {"skills", "knowledge"},
    "agent_config": {"analytics", "skills", "memory", "knowledge"},
    "evaluation": {"analytics"},
}
MARKERS = {"analytics", "knowledge", "memory", "skills"}
ROOT = "backend/src/agent_platform/business_capabilities/"


def selection(paths: list[str]) -> str:
    selected = set()
    for path in paths:
        if path.startswith(("docs/", "frontend/", "frontend-workspace/")):
            continue
        if not path.startswith(ROOT):
            return "postgres"
        area = path.removeprefix(ROOT).split("/", 1)[0]
        if area not in AREAS:
            return "postgres"
        selected.update(AREAS[area])
    excluded = sorted(MARKERS - selected)
    if not selected or not excluded:
        return "postgres"
    return "postgres and not (" + " or ".join("pg_" + area for area in excluded) + ")"


def history(directory: Path) -> dict[str, float]:
    """Use only complete, disjoint timing reports from one successful push."""
    merged = {}
    for group in range(1, 5):
        try:
            path = directory / f"pg-times-{group}" / "times.json"
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict) or not data:
            return {}
        for node, seconds in data.items():
            if (
                node in merged
                or not node.startswith("tests/")
                or type(seconds) not in (float, int)
                or not 0 <= seconds <= 3600
            ):
                return {}
            merged[node] = max(0.001, seconds)
    return merged


if __name__ == "__main__":
    root = Path(sys.argv[1])
    diff = root / "paths"
    paths = diff.read_text(encoding="utf-8", errors="replace").split("\0") if diff.exists() else []
    marker = selection([path for path in paths if path])
    times = history(root / "history")
    plan = root / "pg-plan"
    plan.mkdir()
    (plan / "marker.txt").write_text(marker, encoding="utf-8")
    (plan / "times.json").write_text(json.dumps(times), encoding="utf-8")
    print(f"Postgres filter: {marker}. Historical timings: {len(times)}")
