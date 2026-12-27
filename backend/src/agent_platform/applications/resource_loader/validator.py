"""Offline validation for the v3.3 merged resource bundle (no DB writes).

The bundle includes default departments, official skills (upstream catalog + SHA-256),
official employees/teams, ten knowledge libraries with structured
evaluations, and the six ReAct example cases.  Finally the bundle manifest
counts and the package-wide SHA256SUMS are verified.
"""
import hashlib
import re

from .catalog import ROOT, load, read
from .knowledge_loader import BEHAVIORS, inventory

_FRONTMATTER = re.compile(r"^---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)
_NAME = re.compile(r"^name:\s*['\"]?([^'\"\r\n]+?)['\"]?\s*$", re.MULTILINE)
_DESCRIPTION = re.compile(r"^description:\s*\S", re.MULTILINE)
NESTED_ARCHIVE = {".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".whl"}
AVATAR_SUFFIXES = {".svg", ".png", ".webp"}
AVATAR_MAX_BYTES = 64 * 1024


def _check_avatar(path, label):
    """Bundled employee avatars and team icons are small, static images."""
    assert path.is_file(), f"Missing avatar asset: {label}"
    assert path.suffix.lower() in AVATAR_SUFFIXES, f"Unsupported avatar type: {label}"
    raw = path.read_bytes()
    assert 0 < len(raw) <= AVATAR_MAX_BYTES, f"Avatar too large: {label}"
    if path.suffix.lower() == ".svg":
        text = raw.decode("utf-8").lower()
        assert not re.search(r"<script\b|<foreignobject\b|javascript:|\son[a-z]+\s*=", text), (
            f"Unsafe SVG avatar: {label}"
        )


def _check_skill(skill_dir, entry):
    doc = skill_dir / entry["content_file"]
    assert doc.is_file(), f"Missing skill document: {doc}"
    match = _FRONTMATTER.match(doc.read_text(encoding="utf-8"))
    assert match, f"Missing SKILL.md frontmatter: {doc}"
    names = _NAME.findall(match.group(1))
    assert names and names[0] == entry["key"], f"Skill name mismatch: {doc}"
    assert _DESCRIPTION.search(match.group(1)), f"Missing description: {doc}"
    files = [p for p in skill_dir.rglob("*") if p.is_file()]
    assert len(files) == entry["files"], f"File count mismatch: {entry['key']}"
    assert sum(p.stat().st_size for p in files) == entry["bytes"], f"File size mismatch: {entry['key']}"


def _check_skill_checksums(skills_dir, entries):
    listed = {}
    for line in (skills_dir / "checksums.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, rel = line.split("  ", 1)
            listed[rel] = digest
    actual = {}
    for entry in entries:
        for path in (skills_dir / entry["key"]).rglob("*"):
            if path.is_file():
                actual[path.relative_to(skills_dir).as_posix()] = path
    assert set(listed) == set(actual), "checksums.sha256 does not match skill files"
    for rel, path in actual.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == listed[rel], f"Checksum mismatch: {rel}"


def _validate_examples(root, official_keys):
    case_files = sorted((root / "examples").glob("*/manifest.json"))
    if len(case_files) != 6:
        raise ValueError(f"Expected 6 example cases, found {len(case_files)}")
    case_keys, questions = set(), set()
    evaluations = documents = 0
    for manifest_path in case_files:
        case_dir = manifest_path.parent
        m = read(manifest_path)
        for field in (
            "schema_version", "resource_key", "key", "name", "description",
            "category", "source", "version", "engine", "install_mode",
            "status", "employee_policy", "employee_ref", "knowledge",
            "connector", "service_application", "evaluation", "files",
        ):
            if field not in m:
                raise ValueError(f"{manifest_path}: missing field {field}")
        if m["source"] != "examples":
            raise ValueError(f"{manifest_path}: source must be examples")
        if m["resource_key"] in case_keys:
            raise ValueError(f"{manifest_path}: duplicate resource_key")
        case_keys.add(m["resource_key"])
        if m["employee_ref"] not in official_keys:
            raise ValueError(f"{manifest_path}: unknown employee_ref")
        if m["employee_policy"] != "reuse_official" or m["engine"] != "react":
            raise ValueError(f"{manifest_path}: case must reuse an official react employee")
        if (case_dir / "employee.json").exists():
            raise ValueError(f"{case_dir}: reuse_official cases must not define employee.json")

        knowledge_entries = m["knowledge"]
        if len(knowledge_entries) < 3:
            raise ValueError(f"{manifest_path}: at least 3 knowledge documents required")
        knowledge_paths = set()
        for entry in knowledge_entries:
            rel, title = entry.get("path"), entry.get("title")
            if not rel or not title or rel in knowledge_paths:
                raise ValueError(f"{manifest_path}: invalid knowledge entry {rel}")
            knowledge_paths.add(rel)
            doc = case_dir / rel
            if not doc.is_file():
                raise ValueError(f"{manifest_path}: missing knowledge document {rel}")
            body = doc.read_text(encoding="utf-8")
            if len(body) < 300 or not body.startswith("# "):
                raise ValueError(f"{manifest_path}: knowledge document looks like a stub: {rel}")
            documents += 1

        expected = knowledge_paths | {m["connector"], m["service_application"], m["evaluation"]}
        if set(m["files"]) != expected:
            raise ValueError(f"{manifest_path}: files list does not match declared resources")
        for rel in expected:
            if not (case_dir / rel).is_file():
                raise ValueError(f"{manifest_path}: missing file {rel}")

        connector = read(case_dir / m["connector"])
        if connector.get("enabled") is not False or connector.get("base_url") is not None:
            raise ValueError(f"{manifest_path}: connector template must be disabled with empty base_url")
        if (connector.get("auth") or {}).get("credential_ref") is not None:
            raise ValueError(f"{manifest_path}: connector must not embed credentials")
        operations = connector.get("operations") or []
        names = [op.get("name") for op in operations]
        if len(operations) < 2 or len(names) != len(set(names)):
            raise ValueError(f"{manifest_path}: connector needs at least two uniquely named operations")
        for op in operations:
            for field in ("name", "description", "method", "path", "read_only", "requires_approval", "tool_schema"):
                if field not in op:
                    raise ValueError(f"{manifest_path}: operation missing {field}")
            if not op["read_only"] and not op["requires_approval"]:
                raise ValueError(f"{manifest_path}: write operation must require approval")
        if not any(op["read_only"] for op in operations) or not any(not op["read_only"] for op in operations):
            raise ValueError(f"{manifest_path}: connector needs read and approval-gated write operations")

        app = read(case_dir / m["service_application"])
        if app.get("employee_ref") != m["employee_ref"]:
            raise ValueError(f"{manifest_path}: service application employee_ref mismatch")
        if set(app.get("knowledge_refs") or []) != knowledge_paths:
            raise ValueError(f"{manifest_path}: service application knowledge_refs mismatch")
        if app.get("status") != "draft" or app.get("publish") is not False:
            raise ValueError(f"{manifest_path}: service application must stay draft and unpublished")

        case_evals = read(case_dir / m["evaluation"])
        if len(case_evals) < 6:
            raise ValueError(f"{manifest_path}: at least 6 evaluation cases required")
        behaviors = set()
        for item in case_evals:
            for field in ("id", "question", "expected", "sources", "expected_behavior"):
                if field not in item:
                    raise ValueError(f"{manifest_path}: evaluation missing {field}")
            if item["expected_behavior"] not in BEHAVIORS:
                raise ValueError(f"{manifest_path}: unknown expected_behavior")
            if not set(item["sources"]) <= knowledge_paths:
                raise ValueError(f"{manifest_path}: evaluation sources reference unknown documents")
            if item["question"] in questions:
                raise ValueError(f"{manifest_path}: duplicated evaluation question")
            questions.add(item["question"])
            behaviors.add(item["expected_behavior"])
        if "answer_with_citation" not in behaviors or not behaviors & {"refuse", "request_approval"}:
            raise ValueError(f"{manifest_path}: evaluations must cover citation and refusal/approval")
        evaluations += len(case_evals)
    return {
        "example_cases": len(case_files),
        "example_knowledge_documents": documents,
        "example_evaluations": evaluations,
    }


def _check_bundle(root, counts):
    bundle = read(root / "manifest.json")
    assert bundle["schema"] == "nexusdesk-official-resources-bundle/v1"
    assert bundle["version"] == "3.3.0"
    for key, value in bundle["counts"].items():
        assert counts.get(key) == value, f"bundle count mismatch {key}: {counts.get(key)} != {value}"

    sums = root / "SHA256SUMS"
    assert sums.is_file(), "resource SHA256SUMS missing"
    listed = {}
    for line in sums.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, rel = line.split("  ", 1)
            listed[rel] = digest
    actual = set()
    for path in root.rglob("*"):
        if not path.is_file() or path.name == "SHA256SUMS":
            continue
        rel = path.relative_to(root).as_posix()
        if "__pycache__" in rel or rel.endswith(".pyc"):
            continue
        actual.add(rel)
    assert set(listed) == actual, "SHA256SUMS file list does not match resource contents"
    for rel, digest in listed.items():
        assert hashlib.sha256((root / rel).read_bytes()).hexdigest() == digest, f"Bundle checksum mismatch: {rel}"
    return bundle["version"]


def validate(root=ROOT):
    from .departments import department_names

    departments = department_names(root)
    people, teams = load(root)
    official = root / "official"
    skills_dir = official / "skills"
    catalog = read(skills_dir / "catalog.json")
    assert catalog["schema"] == "nexusdesk-official-skills-catalog/v1"
    source = catalog["source"]
    assert source["repository"] == "https://github.com/anthropics/skills"
    assert re.fullmatch(r"[0-9a-f]{40}", source["commit"])
    entries = catalog["skills"]
    skill_keys = [e["key"] for e in entries]
    assert len(entries) == len(set(skill_keys)) == 18
    assert {p.name for p in skills_dir.iterdir() if p.is_dir()} == set(skill_keys)
    for entry in entries:
        _check_skill(skills_dir / entry["key"], entry)
    _check_skill_checksums(skills_dir, entries)

    employee_keys = {p["key"] for p in people}
    assert len(people) == len(employee_keys) == 26
    assistants = [p for p in people if p.get("system_assistant")]
    assert len(assistants) <= 1
    assert all(p.get("resource_mode") == "global" for p in assistants)
    assert len(teams) == len({t["key"] for t in teams}) == 10
    for p in people:
        assert set(p["skill_keys"]) <= set(skill_keys)
        assert len(p["examples"]) >= 3
        _check_avatar(official / p["avatar"], p["key"])
    for t in teams:
        members = [m["key"] for m in t["members"]]
        assert t["leader"] in members and set(members) <= employee_keys
        assert len(members) == len(set(members))
        _check_avatar(official / t["icon"], t["key"])

    libraries = inventory(root)
    counts = {
        "knowledge_libraries": len(libraries),
        "knowledge_documents": sum(x["documents"] for x in libraries),
        "knowledge_evaluations": sum(x["evaluations"] for x in libraries),
        "departments": len(departments),
        "employees": len(people),
        "teams": len(teams),
        "skills": len(entries),
        **_validate_examples(root, employee_keys),
    }
    assert read(official / "manifest.json")["departments"] == len(departments)
    assert read(official / "manifest.json")["skills"] == len(entries)
    counts["bundle_version"] = _check_bundle(root, counts)
    return counts
