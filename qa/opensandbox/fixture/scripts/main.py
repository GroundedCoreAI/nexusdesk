"""Reviewed offline calculation. Reads only the staged synthetic fixture."""

import json
from pathlib import Path

items = json.loads(Path("input.json").read_text())["items"]
assert len(items) == 2 and all(type(x) is int and x == 1250 for x in items)
print(json.dumps({"total_cents": sum(items)}))
