"""Soft quality audit: reports follow-ups without failing ``validate``.

These checks cover risks that are real but legitimate to ship as templates:
nested archives inside upstream skills, executable scripts, incomplete license
metadata, unreferenced skills, and knowledge documents awaiting owner review.
"""
import re

from .catalog import ROOT, load, read

_FRONTMATTER = re.compile(r"^---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)
NESTED_ARCHIVE = {".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".whl"}
SCRIPT_SUFFIXES = {".py", ".sh", ".bash", ".zsh", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".lua"}
LICENSE_SUFFIXES = {".txt", ".md", ""}


def audit(root=ROOT):
    people, _ = load(root)
    official = root / "official"
    skills_dir = official / "skills"
    catalog = read(skills_dir / "catalog.json")
    entries = catalog["skills"]
    warnings = []
    scripts = []
    nested = []
    for entry in entries:
        skill_dir = skills_dir / entry["key"]
        if entry.get("license") != "Apache-2.0":
            warnings.append(f"skill {entry['key']}: license not recorded as Apache-2.0")
        doc = (skill_dir / entry["content_file"]).read_text(encoding="utf-8")
        match = _FRONTMATTER.match(doc)
        if match and not re.search(r"^license:\s*\S", match.group(1), re.MULTILINE):
            warnings.append(f"skill {entry['key']}: SKILL.md frontmatter has no license field")
        for path in skill_dir.rglob("*"):
            if not path.is_file():
                continue
            suffix = path.suffix.lower()
            if suffix in NESTED_ARCHIVE:
                nested.append(path.relative_to(skills_dir).as_posix())
            if suffix in SCRIPT_SUFFIXES:
                scripts.append(path.relative_to(skills_dir).as_posix())
            if "license" in path.name.lower() and suffix not in LICENSE_SUFFIXES:
                warnings.append(f"skill {entry['key']}: unusual license file {path.name}")
    if nested:
        warnings.append("nested archives inside skills will be rejected by skill_library.importing: " + ", ".join(nested))

    used = set()
    empty_employees = []
    for person in people:
        keys = person.get("skill_keys") or []
        used.update(keys)
        if not keys:
            empty_employees.append(person["key"])
    unused = sorted({e["key"] for e in entries} - used)
    if unused:
        warnings.append("official skills not referenced by any employee: " + ", ".join(unused))
    if empty_employees:
        warnings.append("employees with no skill mapping: " + ", ".join(empty_employees))

    draft = []
    for lib_dir in sorted(p for p in (official / "knowledge").iterdir() if p.is_dir()):
        manifest = read(lib_dir / "manifest.json")
        for doc in manifest["documents"]:
            if doc.get("review_status") != "approved" or not doc.get("effective_from"):
                draft.append(doc["path"])
    if draft:
        warnings.append(f"{len(draft)} knowledge documents are drafts without effective_from; owner review required")

    return {
        "warnings": warnings,
        "stats": {
            "skills": len(entries),
            "skill_files": sum(e["files"] for e in entries),
            "skill_bytes": sum(e["bytes"] for e in entries),
            "script_files": len(scripts),
            "nested_archives": nested,
            "unreferenced_skills": unused,
            "employees_without_skills": empty_employees,
            "draft_knowledge_documents": len(draft),
        },
    }
