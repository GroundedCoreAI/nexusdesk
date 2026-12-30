"""Excel round-trip for evaluation cases.

Two pure functions keep the spreadsheet contract in one place:

* :func:`build_workbook` renders the downloadable template. When the agent already has
  cases the sheet is pre-filled with them, so "download, edit, import" edits the live
  set instead of starting from an empty grid.
* :func:`parse_workbook` turns an uploaded sheet back into validated payloads plus
  per-row errors. Row numbers are 1-based Excel rows so the message points at what the
  user sees.

The workbook holds data only. All limits stay enforced by
:class:`agent_platform.business_capabilities.evaluation.service.EvaluationCase`; this module never
decides whether a case is acceptable, it only reports what the model says.
"""

import json
import re
import zipfile
from io import BytesIO
from pathlib import Path
from typing import get_args

from openpyxl import Workbook, load_workbook
from openpyxl.cell import Cell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pydantic import ValidationError

from agent_platform.core_platform.platform_services.i18n import Locale
from agent_platform.core_platform.platform_services.persistence.store import DomainError

from .contracts import EvaluationCase

KEYS = (
    "name",
    "input",
    "expected_contains",
    "forbidden_contains",
    "expected_tools",
    "reference_answers",
    "mock_tools",
)
REQUIRED = {"name", "input"}
TEMPLATES = {
    locale: json.loads(
        (Path(__file__).parent / "locales" / f"{locale}.json").read_text(encoding="utf8")
    )
    for locale in get_args(Locale)
}
ALIASES = {
    header.casefold(): key
    for template in TEMPLATES.values()
    for key, header in template["headers"].items()
}
ALIASES.update({key: key for key in KEYS})
SEPARATOR = re.compile(r"[\n\r|｜;；、]+")

HEADER_FILL = PatternFill("solid", fgColor="E8EEF7")
TITLE_FONT = Font(bold=True, size=13)
HEADER_FONT = Font(bold=True)
WRAP = Alignment(vertical="top", wrap_text=True)


def _cell_value(spec, key):
    value = spec.get(key)
    if key == "mock_tools":
        return "" if not value else json.dumps(value, ensure_ascii=False, indent=2)
    if isinstance(value, (list, tuple)):
        return "\n".join(str(item) for item in value)
    return "" if value is None else str(value)


def build_workbook(cases: list[dict], *, locale: Locale = "zh-CN") -> bytes:
    """Render ``cases`` (``{"name": str, "spec": dict}``) into an xlsx payload."""
    labels = TEMPLATES[locale]
    book = Workbook()

    guide = book.active
    guide.title = labels["guide"]
    row = 1
    guide.cell(row=row, column=1, value=labels["title"]).font = TITLE_FONT
    row += 2
    guide.cell(row=row, column=1, value=labels["columns"]).font = HEADER_FONT
    row += 1
    for column, header in enumerate(
        (labels["column"], labels["required_label"], labels["description"]), start=1
    ):
        guide.cell(row=row, column=column, value=header).font = HEADER_FONT
    row += 1
    for column, key in enumerate(KEYS, start=1):
        header = labels["headers"][key]
        guidance = labels["help"][key]
        guide.cell(row=row + column - 1, column=1, value=header)
        guide.cell(
            row=row + column - 1,
            column=2,
            value=labels["required" if key in REQUIRED else "optional"],
        )
        guide.cell(row=row + column - 1, column=3, value=guidance)
    row += len(KEYS) + 1
    guide.cell(row=row, column=1, value=labels["rules_title"]).font = HEADER_FONT
    row += 1
    for offset, rule in enumerate(labels["rules"]):
        guide.cell(row=row + offset, column=1, value=rule)
    for column, width in ((1, 32), (2, 14), (3, 90), (4, 40)):
        guide.column_dimensions[get_column_letter(column)].width = width
    for line in guide.iter_rows(
        min_row=1, max_row=row + len(labels["rules"]), min_col=1, max_col=3
    ):
        for cell in line:
            cell.alignment = WRAP

    sheet = book.create_sheet(labels["cases"])
    sheet.append([labels["headers"][key] for key in KEYS])
    for cell in sheet[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = WRAP
    rows = cases or labels["samples"]
    for case in rows:
        spec = case.get("spec") or {}
        # Case text beginning with "=" must survive a data-only round trip.
        values = [case.get("name", "")] + [_cell_value(spec, key) for key in KEYS[1:]]
        cells = [Cell(sheet, value=value) for value in values]
        for cell in cells:
            cell.data_type = "s"
        sheet.append(cells)
    for column, width in ((1, 24), (2, 46), (3, 28), (4, 24), (5, 22), (6, 40), (7, 46)):
        sheet.column_dimensions[get_column_letter(column)].width = width
    for row in sheet.iter_rows(min_row=2, max_row=max(sheet.max_row, 2), max_col=len(KEYS)):
        for cell in row:
            cell.alignment = WRAP
    sheet.freeze_panes = "A2"

    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _items(value):
    if value is None:
        return []
    items, seen = [], set()
    for item in SEPARATOR.split(str(value)):
        text = item.strip()
        if text and text not in seen:
            seen.add(text)
            items.append(text)
    return items


def _case_rows(book: Workbook) -> tuple[dict[str, int], list[tuple], dict]:
    """Identify a single data sheet by its fields, regardless of name or position."""
    candidates = []
    nonempty = False
    for sheet in book.worksheets:
        first = next(sheet.iter_rows(max_row=1, values_only=True), ())
        nonempty |= bool(first)
        names = [str(cell).strip().casefold() if cell is not None else "" for cell in first]
        keys = [ALIASES.get(name) for name in names]
        if REQUIRED.issubset(keys):
            candidates.append((sheet, names, keys))
    if not candidates:
        raise DomainError("invalid_template_headers" if nonempty else "empty_workbook", 422)
    if len(candidates) > 1:
        raise DomainError("ambiguous_case_sheets", 422)
    sheet, names, keys = candidates[0]
    headers = {}
    for index, key in enumerate(keys):
        if key is None:
            if names[index]:
                raise DomainError("unknown_template_column", 422)
            continue
        if key in headers:
            raise DomainError("duplicate_template_column", 422)
        headers[key] = index
    rows = list(sheet.iter_rows(min_row=2, values_only=True))
    mapped = set(headers.values())
    if any(
        i not in mapped and cell is not None and str(cell).strip()
        for row in rows
        for i, cell in enumerate(row)
    ):
        raise DomainError("unknown_template_column", 422)
    labels = next(
        (
            template
            for template in TEMPLATES.values()
            if template["headers"]["name"].casefold() == names[headers["name"]]
        ),
        TEMPLATES["en"],
    )
    return headers, rows, labels


def _reason(exc, labels):
    if isinstance(exc, json.JSONDecodeError):
        return labels["invalid_json"]
    if isinstance(exc, ValidationError):
        first = exc.errors()[0]
        return str(first.get("msg", "")).removeprefix("Value error, ") or "invalid_case"
    return str(exc) or "invalid_case"


def parse_workbook(content: bytes) -> list[dict]:
    """Return ``[{"row", "name", "spec", "error"}]`` for data rows of the case sheet."""
    source = BytesIO(content)
    try:
        with zipfile.ZipFile(source) as archive:
            if sum(item.file_size for item in archive.infolist()) > 100_000_000:
                raise DomainError("expanded_document_too_large", 413)
        source.seek(0)
        book = load_workbook(source, read_only=True, data_only=True)
    except DomainError:
        raise
    except Exception as exc:
        raise DomainError("invalid_workbook", 422) from exc

    try:
        headers, rows, labels = _case_rows(book)
    finally:
        book.close()

    def value(row, key):
        index = headers.get(key)
        if index is None or index >= len(row):
            return None
        return row[index]

    parsed = []
    for offset, row in enumerate(rows, start=2):
        name = str(value(row, "name") or "").strip()
        raw_input = str(value(row, "input") or "").strip()
        if (
            not name
            and not raw_input
            and not any(str(cell).strip() for cell in row if cell is not None)
        ):
            continue
        entry = {"row": offset, "name": name, "spec": None, "error": None}
        try:
            mock_raw = value(row, "mock_tools")
            # Excel may keep an array-constant style leading "=" when a JSON cell is typed by hand.
            mock_text = str(mock_raw).strip().removeprefix("=").strip() if mock_raw else ""
            mock_tools = json.loads(mock_text) if mock_text else {}
            if not isinstance(mock_tools, dict):
                raise TypeError(labels["invalid_object"])
            body = EvaluationCase(
                name=name,
                input=raw_input,
                expected_contains=_items(value(row, "expected_contains")),
                forbidden_contains=_items(value(row, "forbidden_contains")),
                expected_tools=_items(value(row, "expected_tools")) or None,
                reference_answers=_items(value(row, "reference_answers")),
                mock_tools=mock_tools,
            )
            entry["name"] = body.name
            entry["spec"] = body
        except (ValidationError, TypeError, ValueError) as exc:
            entry["error"] = _reason(exc, labels)
        parsed.append(entry)
    if not parsed:
        raise DomainError("empty_workbook", 422)
    return parsed
