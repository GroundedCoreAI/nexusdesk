"""Local quality check for a flat directory of generated office drafts.

The receiving platform must independently verify all bytes and permissions.
"""

import argparse
import hashlib
import json
import os
import stat
import zipfile
from pathlib import Path


def inspect_file(folder, name, limit):
    if not name or name in {".", ".."} or Path(name).name != name or "\\" in name:
        raise ValueError("invalid output name")
    path = folder / name
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as stream:
        info = os.fstat(stream.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or not 0 < info.st_size <= limit
        ):
            raise ValueError("invalid output size or type")
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        stream.seek(0)
        if path.suffix == ".pdf":
            from pypdf import PdfReader

            if not PdfReader(stream, strict=True).pages:
                raise ValueError("empty PDF")
        else:
            member = {
                ".docx": "word/document.xml",
                ".xlsx": "xl/workbook.xml",
                ".pptx": "ppt/presentation.xml",
            }.get(path.suffix)
            if not member:
                raise ValueError("unsupported output format")
            from lxml import etree

            with zipfile.ZipFile(stream) as archive:
                if (
                    member not in archive.namelist()
                    or "[Content_Types].xml" not in archive.namelist()
                    or sum(item.file_size for item in archive.infolist())
                    > 100 * 1024**2
                    or archive.testzip() is not None
                ):
                    raise ValueError("invalid Office archive")
                expected = {
                    ".docx": "document",
                    ".xlsx": "workbook",
                    ".pptx": "presentation",
                }
                parser = etree.XMLParser(resolve_entities=False, no_network=True)
                for entry, local_name in (
                    (member, expected[path.suffix]),
                    ("[Content_Types].xml", "Types"),
                ):
                    root = etree.fromstring(archive.read(entry), parser)
                    if (
                        etree.QName(root).localname != local_name
                        or root.getroottree().docinfo.doctype
                    ):
                        raise ValueError("invalid Office XML")
    return {"name": name, "bytes": info.st_size, "sha256": digest}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("--limit", type=int, required=True)
    options = parser.parse_args()
    print(
        json.dumps(inspect_file(Path("/workspace/output"), options.name, options.limit))
    )
