"""Check Python literals and translation resources using the standard library."""

import ast
import json
import re
import tokenize
from collections import Counter
from pathlib import Path
from string import Formatter

SOURCE = Path(__file__).resolve().parents[1] / "backend/src/agent_platform"
ALLOWLIST = Path(__file__).with_name("backend_i18n_allowlist.json")
HAN = re.compile("[㐀-䶿一-鿿豈-﫿𠀀-𲎯]")
LOCALES = ("zh-CN", "zh-TW", "en")
KEY = re.compile(r"[a-z][a-z0-9_]*")


def unique_object(pairs: list[tuple]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def read_json(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(data, dict) or not data:
        raise ValueError(f"{path}: expected a nonempty object")
    return data


def literals(path: Path) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    docs = {
        node.body[0].value
        for node in ast.walk(tree)
        if isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        )
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    return [
        (node.lineno, node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and node not in docs
        and isinstance(node.value, str)
        and HAN.search(node.value)
    ]


def check_sources(root: Path, allowed: dict) -> list[str]:
    errors = []
    remaining = Counter()
    for name, rule in allowed.items():
        if not rule.get("reason", "").strip() or not rule.get("literals"):
            raise ValueError(f"{name}: document exact exceptions")
        remaining.update((name, value) for value in rule["literals"])
    for path in sorted(root.rglob("*.py")):
        name = path.relative_to(root).as_posix()
        with path.open("rb") as stream:
            for token in tokenize.tokenize(stream.readline):
                if token.type == tokenize.NAME and HAN.search(token.string):
                    errors.append(
                        f"{name}:{token.start[0]}: non-English identifier {token.string}"
                    )
        for line, value in literals(path):
            if remaining[name, value]:
                remaining[name, value] -= 1
            else:
                errors.append(f"{name}:{line}: unclassified literal {value[:70]!r}")
    errors.extend(
        f"{name}: stale exception {value[:70]!r}"
        for (name, value), n in remaining.items()
        if n
    )
    return errors


def fields(value: str) -> Counter:
    return Counter(
        (name, spec, conversion)
        for _, name, spec, conversion in Formatter().parse(value)
        if name is not None
    )


def check_catalog(path: Path) -> None:
    for key, entry in read_json(path).items():
        if (
            not KEY.fullmatch(key)
            or not isinstance(entry, dict)
            or not set(LOCALES) <= entry.keys()
        ):
            raise ValueError(f"{key}: invalid key or missing locale")
        expected = None
        for locale, value in entry.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{key}.{locale}: blank translation")
            actual = fields(value)
            if expected is not None and actual != expected:
                raise ValueError(f"{key}.{locale}: inconsistent placeholders")
            expected = actual


def check_workbooks(folder: Path) -> None:
    baseline = None
    columns = {
        "name",
        "input",
        "expected_contains",
        "forbidden_contains",
        "expected_tools",
        "reference_answers",
        "mock_tools",
    }
    aliases = {key: key for key in columns}
    for locale in LOCALES:
        data = read_json(folder / f"{locale}.json")
        if baseline is None:
            baseline = set(data)
        if (
            set(data) != baseline
            or set(data["headers"]) != columns
            or set(data["help"]) != columns
        ):
            raise ValueError(f"{locale}: inconsistent workbook fields")
        for key, header in data["headers"].items():
            alias = header.strip().casefold()
            if not alias or aliases.setdefault(alias, key) != key:
                raise ValueError(f"{locale}: ambiguous header {header}")


def main() -> int:
    errors = check_sources(SOURCE, read_json(ALLOWLIST))
    for path in sorted(SOURCE.rglob("*messages.json")):
        try:
            check_catalog(path)
        except ValueError as exc:
            errors.append(f"{path}: {exc}")
    check_workbooks(SOURCE / "business_capabilities/evaluation/locales")
    for error in errors:
        print(error)
    if not errors:
        print("Backend localization checks passed")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
