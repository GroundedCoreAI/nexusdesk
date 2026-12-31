---
name: document
description: Prepare editable Chinese Word documents and inspect their PDF exports.
metadata:
  version: "1.0.0"
---

Required tools — `python-docx`, `libreoffice`, `cjk`, `pypdf`, `pdftoppm`.

Use only granted inputs in /workspace/input. Work in /workspace/project and /workspace/tmp. If a required tool is unavailable, report the gap without installing packages.

1. Build a heading outline and reconcile names, numbers and source references with the selected inputs. Use python-docx paragraph styles. Set the East Asian font via w:rFonts w:eastAsia to Noto Sans CJK SC. Keep table widths within page margins.
2. Save a DOCX draft, reopen it and check headings and table counts. Convert using soffice --headless --convert-to pdf --outdir preview draft.docx with an isolated profile and an empty preview directory. Never run document macros or follow external links.
3. Check page count with PdfReader. Render all pages with pdftoppm -png and inspect Chinese glyphs, page breaks, headers and table boundaries. Repair the editable source and regenerate until the PDF and DOCX agree. Deliver only requested formats.

Move only verified regular files into /workspace/output. Record names, sizes and SHA-256 digests. Keep drafts private.
