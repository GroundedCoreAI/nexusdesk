"""Local file extraction. OCR and legacy conversion remain external adapters."""

import asyncio
import csv
import io
import json
import zipfile
from pathlib import PurePath

from agent_platform.core_platform.platform_services.persistence.store import DomainError

LOCAL_FORMATS = {".txt", ".md", ".pdf", ".docx", ".pptx", ".xlsx", ".csv"}


def parse_file(filename: str, content: bytes, max_chars: int = 2_000_000) -> list[dict]:
    extension = PurePath(filename).suffix.lower()
    if extension not in LOCAL_FORMATS:
        raise DomainError("external_parser_required", 422)
    source = io.BytesIO(content)
    if extension in {".docx", ".pptx", ".xlsx"}:
        with zipfile.ZipFile(source) as archive:
            if sum(item.file_size for item in archive.infolist()) > 100_000_000:
                raise DomainError("expanded_document_too_large", 413)
        source.seek(0)
    pages = []

    def page(text, elements=None):
        number = len(pages) + 1
        location = {"page_num": number} if extension in {".pdf", ".pptx"} else {"block_num": number}
        pages.append(
            {"page_num": number, "source": location, "text": text, "elements": elements or []}
        )

    def table(rows, sheet):
        matrix, total = [], 0
        for index, row in enumerate(rows):
            converted = [str(v) if v is not None else "" for v in row]
            total += sum(len(v) for v in converted)
            if total > max_chars or index >= 10000:
                raise DomainError("extracted_table_too_large", 413)
            matrix.append(converted)
        rows = matrix
        if rows and any(any(row) for row in rows):
            page(
                "\n".join(" | ".join(row) for row in rows),
                [{"type": "table", "sheet": sheet, "header": rows[0], "rows": rows[1:]}],
            )

    if extension in {".txt", ".md"}:
        page(content.decode("utf-8-sig"))
    elif extension == ".csv":
        table(csv.reader(io.StringIO(content.decode("utf-8-sig"))), filename)
    elif extension == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(source)
        if reader.is_encrypted:
            raise DomainError("encrypted_document", 422)
        for item in reader.pages:
            text = item.extract_text() or ""
            if not text.strip():
                raise DomainError("ocr_required", 422)
            page(text)
    elif extension == ".docx":
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph

        doc = Document(source)
        paragraphs = []
        for item in doc.iter_inner_content():
            if isinstance(item, Paragraph) and item.text.strip():
                style = item.style.name if item.style else ""
                prefix = ""
                if style.startswith("Heading ") and style[-1:].isdigit():
                    prefix = "#" * min(6, int(style[-1])) + " "
                if prefix and paragraphs:
                    page("\n\n".join(paragraphs), [{"type": "paragraph"}])
                    paragraphs = []
                paragraphs.append(prefix + item.text)
            elif isinstance(item, Table):
                if paragraphs:
                    page("\n\n".join(paragraphs), [{"type": "paragraph"}])
                    paragraphs = []
                table([[cell.text for cell in row.cells] for row in item.rows], "")
        if paragraphs:
            page("\n\n".join(paragraphs), [{"type": "paragraph"}])
    elif extension == ".pptx":
        from pptx import Presentation

        for slide in Presentation(source).slides:
            text = []
            elements = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    text.append(shape.text)
                if shape.has_table:
                    rows = [[cell.text for cell in row.cells] for row in shape.table.rows]
                    text.extend(" | ".join(row) for row in rows)
                    elements.append({"type": "table", "header": rows[0], "rows": rows[1:]})
            page("\n\n".join(text), elements)
    elif extension == ".xlsx":
        from openpyxl import load_workbook

        book = load_workbook(source, read_only=True, data_only=True)
        try:
            for sheet in book:
                table(sheet.iter_rows(values_only=True), sheet.title)
        finally:
            book.close()
    if not pages or not any(p["text"].strip() for p in pages):
        raise DomainError("document_has_no_text", 422)
    if sum(len(p["text"]) for p in pages) > max_chars:
        raise DomainError("extracted_text_too_large", 413)
    return pages


LEGACY_EXTERNAL_FORMATS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".doc",
    ".ppt",
    ".xls",
    ".rtf",
    ".odt",
    ".ofd",
    ".caj",
    ".xps",
}


def allowed_formats(settings) -> set[str]:
    if settings.knowledge_parser_mode == "external":
        return set(settings.knowledge_external_parser_formats)
    internal = set(settings.knowledge_internal_parser_formats)
    if settings.knowledge_parser_mode is None and settings.knowledge_parser_url:
        return internal | LEGACY_EXTERNAL_FORMATS
    return internal


def validate_file_format(settings, filename: str) -> None:
    if PurePath(filename).suffix.lower() not in allowed_formats(settings):
        raise DomainError("unsupported_document_format", 415)


async def extract_pages(settings, client, filename: str, content: bytes) -> list[dict]:
    validate_file_format(settings, filename)
    mode = settings.knowledge_parser_mode
    if mode != "external" and PurePath(filename).suffix.lower() in LOCAL_FORMATS:
        try:
            return await asyncio.to_thread(
                parse_file, filename, content, max_chars=settings.knowledge_extracted_chars
            )
        except DomainError as exc:
            if mode is not None or exc.code != "ocr_required" or not settings.knowledge_parser_url:
                raise
    if mode == "external" and settings.knowledge_mineru_api_token:
        return await extract_mineru_cloud(settings, client, filename, content)
    base = settings.knowledge_parser_url
    if not base:
        raise DomainError("parser_not_configured", 503)
    mineru = mode == "external"
    async with client.stream(
        "POST",
        base.rstrip("/") + ("/v1/file_parse" if mineru else "/parse"),
        files={"file": (filename, content)},
        data={"wait_timeout": "55"} if mineru else None,
        timeout=65,
    ) as response:
        response.raise_for_status()
        if response.status_code == 202:
            raise DomainError("parser_timeout", 504)
        body = bytearray()
        async for block in response.aiter_bytes():
            body.extend(block)
            if len(body) > settings.knowledge_upload_bytes:
                raise DomainError("parser_output_too_large", 413)
    if not mineru:
        return json.loads(body)["pages"]
    return await asyncio.to_thread(mineru_pages, body, settings.knowledge_extracted_chars)


def mineru_pages(body: bytes | bytearray, max_chars: int) -> list[dict]:
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            entries = [
                entry
                for entry in archive.infolist()
                if PurePath(entry.filename).name in {"markdown.md", "full.md"}
            ]
            if len(entries) != 1:
                raise DomainError("invalid_parser_output", 502)
            with archive.open(entries[0]) as markdown:
                raw = markdown.read(max_chars * 4 + 1)
            if len(raw) > max_chars * 4:
                raise DomainError("extracted_text_too_large", 413)
            text = raw.decode("utf-8")
    except (zipfile.BadZipFile, UnicodeDecodeError) as exc:
        raise DomainError("invalid_parser_output", 502) from exc
    if not text.strip():
        raise DomainError("document_has_no_text", 422)
    if len(text) > max_chars:
        raise DomainError("extracted_text_too_large", 413)
    # The wrapper returns whole-document Markdown. Split it to fit the page payload limit.
    return [
        {"page_num": number, "text": text[start : start + 200_000], "elements": []}
        for number, start in enumerate(range(0, len(text), 200_000), 1)
    ]


MINERU_CLOUD_API = "https://mineru.net/api/v4"
MINERU_HTML_FORMATS = {".html", ".htm", ".shtml", ".mhtml", ".mht"}


def mineru_response_data(response) -> dict:
    if response.status_code >= 400:
        raise DomainError(f"mineru_http_{response.status_code}", 502)
    payload = response.json()
    code = payload.get("code")
    if code != 0:
        suffix = str(code) if isinstance(code, int) else "invalid_response"
        raise DomainError(f"mineru_api_{suffix}", 502)
    return payload["data"]


def mineru_transfer_url(value: str) -> str:
    from urllib.parse import urlsplit

    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise DomainError("invalid_parser_output", 502)
    return value


async def extract_mineru_cloud(settings, client, filename: str, content: bytes) -> list[dict]:
    from uuid import uuid4

    headers = {"Authorization": "Bearer " + settings.knowledge_mineru_api_token.get_secret_value()}
    data_id = uuid4().hex
    model = "MinerU-HTML" if PurePath(filename).suffix.lower() in MINERU_HTML_FORMATS else "vlm"
    response = await client.post(
        MINERU_CLOUD_API + "/file-urls/batch",
        headers=headers,
        json={"files": [{"name": filename, "data_id": data_id}], "model_version": model},
        timeout=15,
        follow_redirects=False,
    )
    data = mineru_response_data(response)
    from uuid import UUID

    try:
        batch_id = str(UUID(data["batch_id"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise DomainError("invalid_parser_output", 502) from exc
    upload = await client.put(
        mineru_transfer_url(data["file_urls"][0]),
        content=content,
        timeout=30,
        follow_redirects=False,
    )
    if not upload.is_success:
        raise DomainError("mineru_upload_failed", 502)

    for _ in range(25):
        response = await client.get(
            f"{MINERU_CLOUD_API}/extract-results/batch/{batch_id}",
            headers=headers,
            timeout=12,
            follow_redirects=False,
        )
        results = mineru_response_data(response)["extract_result"]
        result = next((item for item in results if item.get("data_id") == data_id), None)
        if result and result["state"] == "failed":
            raise DomainError("mineru_parse_failed", 502)
        if result and result["state"] == "done":
            async with client.stream(
                "GET",
                mineru_transfer_url(result["full_zip_url"]),
                timeout=25,
                follow_redirects=False,
            ) as download:
                if not download.is_success:
                    raise DomainError("mineru_download_failed", 502)
                body = bytearray()
                async for block in download.aiter_bytes():
                    body.extend(block)
                    if len(body) > settings.knowledge_upload_bytes:
                        raise DomainError("parser_output_too_large", 413)
            return await asyncio.to_thread(mineru_pages, body, settings.knowledge_extracted_chars)
        await asyncio.sleep(3)
    raise DomainError("parser_timeout", 504)
