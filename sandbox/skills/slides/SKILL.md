---
name: slides
description: Create an editable PPTX deck and verify every rendered slide.
metadata:
  version: "1.0.0"
---

Required tools — `python-pptx`, `libreoffice`, `cjk`, `pdftoppm`, `pdftotext`.

Use only granted inputs in /workspace/input. Work in /workspace/project and /workspace/tmp. If a required tool is unavailable, report the gap without installing packages.

1. Outline one claim per slide. Use python-pptx layouts with editable titles, body text and charts. Set the deck aspect ratio before positioning shapes. Allow space for CJK line wrapping and cite data sources.
2. Reopen the PPTX and compare slide count, order and titles. Export to an empty preview directory with soffice --headless --convert-to pdf --outdir preview deck.pptx using a private profile.
3. Compare extracted titles from pdftotext with the outline. Render every page with pdftoppm -png. Check for overlap, tiny text, missing glyphs and cropped chart labels. Correct the PPTX and repeat the checks before delivery.

Move only verified regular files into /workspace/output. Record names, sizes and SHA-256 digests. Keep drafts private.
