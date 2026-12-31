"""Round-trip each reviewed document through the platform's ZIP inspector."""

import argparse
import io
import json
import zipfile
from pathlib import Path

from agent_platform.business_capabilities.skill_library.importing import inspect_package

parser = argparse.ArgumentParser()
parser.add_argument("--export", type=Path)
args = parser.parse_args()
if args.export:
    args.export.mkdir(parents=True)
index = {}
root = Path(__file__).resolve().parents[1]
for name in json.loads((root / "manifests/toolchain.json").read_text())["skills"]:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as bundle:
        bundle.writestr(
            zipfile.ZipInfo("SKILL.md"),
            (root / "skills" / name / "SKILL.md").read_bytes(),
        )
    package = inspect_package(data.getvalue())
    assert package.skill_name == name and package.skill_description
    assert package.frontmatter["metadata"]["version"] == "1.0.0"
    assert package.file_count == 1 and not package.has_scripts
    print(name, package.digest)
    index[name] = {
        "version": package.frontmatter["metadata"]["version"],
        "digest": package.digest,
    }
    if args.export:
        (args.export / f"{name}.zip").write_bytes(data.getvalue())
if args.export:
    (args.export / "index.json").write_text(
        json.dumps(index, indent=2, sort_keys=True) + "\n"
    )
