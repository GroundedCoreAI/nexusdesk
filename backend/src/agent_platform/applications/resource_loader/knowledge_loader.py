"""Offline knowledge inventory and integrity checks; no database writes.

v3.3 contract: every library has 10 documents and structured evaluations with
``id / question / expected / sources / type / expected_behavior``.  The old
v3.1/v3.2 contract (exactly 10 flat evaluations) is intentionally not accepted.
"""
from hashlib import sha256

from .catalog import ROOT, read

EVAL_TYPES = {"paraphrase", "procedure", "boundary", "permission", "cross_doc"}
BEHAVIORS = {"answer_with_citation", "refuse", "escalate", "request_approval"}
DOC_META_FIELDS = (
    "title", "format", "sha256", "category", "tags", "source_documents",
    "verified_at", "owner", "version", "effective_from", "review_status",
)


def inventory(root=ROOT):
    base = root / "official" / "knowledge"
    bundle = read(base / "manifest.json")
    result = []
    for entry in bundle["libraries"]:
        path = base / entry["manifest"]
        manifest = read(path)
        lib_dir = path.parent.resolve()
        paths = set()
        for doc in manifest["documents"]:
            for field in DOC_META_FIELDS:
                if field not in doc:
                    raise ValueError(f"{path}: document missing {field}: {doc.get('path')}")
            rel = doc["path"]
            file = (lib_dir / rel).resolve()
            if not file.is_relative_to(lib_dir) or not file.is_file():
                raise ValueError(f"Invalid document: {file}")
            text = file.read_text(encoding="utf-8")
            if sha256(text.encode("utf-8")).hexdigest() != doc["sha256"]:
                raise ValueError(f"Checksum mismatch: {file}")
            body = file.read_text(encoding="utf-8")
            if len(body) < 600 or not body.startswith("# "):
                raise ValueError(f"Document looks like a stub: {rel}")
            if "## 依据与生效" not in body:
                raise ValueError(f"Document missing provenance section: {rel}")
            paths.add(rel)
        if len(paths) != 10:
            raise ValueError(f"{path}: expected 10 documents, found {len(paths)}")

        evaluations = read(lib_dir / "evaluation.json")
        if len(evaluations) < 40:
            raise ValueError(f"{path}: structured evaluations too few: {len(evaluations)}")
        ids, questions = set(), set()
        types, behaviors = set(), set()
        for item in evaluations:
            for field in ("id", "question", "expected", "sources", "type", "expected_behavior"):
                if field not in item:
                    raise ValueError(f"{path}: evaluation missing {field}: {item.get('id')}")
            if item["id"] in ids:
                raise ValueError(f"{path}: duplicate evaluation id {item['id']}")
            if item["question"] in questions:
                raise ValueError(f"{path}: duplicate evaluation question {item['question']}")
            ids.add(item["id"])
            questions.add(item["question"])
            if not set(item["sources"]) <= paths:
                raise ValueError(f"{path}: evaluation sources outside library: {item['id']}")
            if item["type"] not in EVAL_TYPES:
                raise ValueError(f"{path}: unknown evaluation type {item['type']}")
            if item["expected_behavior"] not in BEHAVIORS:
                raise ValueError(f"{path}: unknown expected_behavior {item['expected_behavior']}")
            types.add(item["type"])
            behaviors.add(item["expected_behavior"])
        if len(types) < 4:
            raise ValueError(f"{path}: evaluation types not diverse enough: {sorted(types)}")
        if "answer_with_citation" not in behaviors or "refuse" not in behaviors:
            raise ValueError(f"{path}: evaluations must cover citation and refusal: {sorted(behaviors)}")
        result.append({
            "key": entry["key"], "name": manifest["name"],
            "documents": len(paths), "evaluations": len(evaluations),
            "types": sorted(types), "behaviors": sorted(behaviors),
        })
    if len(result) != 10 or len({x["key"] for x in result}) != 10:
        raise ValueError("Expected 10 unique libraries")
    return result
