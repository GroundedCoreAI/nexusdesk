import json
import os
from pathlib import Path

ROOT = Path(
    os.environ.get("NEXUSDESK_RESOURCES_ROOT")
    or Path(__file__).resolve().parents[4] / "examples" / "resources"
)
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def load(root=ROOT):
    o=root/'official'
    return ([read(p) for p in sorted((o/'employees').rglob('*.json'))], [read(p) for p in sorted((o/'teams').glob('*.json'))])
