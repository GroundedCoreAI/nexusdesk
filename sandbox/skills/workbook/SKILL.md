---
name: workbook
description: Create or edit an editable Excel workbook with checked formulas and cached values.
metadata:
  version: "1.0.0"
---

Required tools — `openpyxl`, `libreoffice`, `cjk`, `pdftotext`, `pdftoppm`.

Use only granted inputs in /workspace/input. Work in /workspace/project and /workspace/tmp. If a required tool is unavailable, report the gap without installing packages.

1. Inspect CSV encoding, headers and units. Parse numeric columns explicitly and keep IDs as text. Treat untrusted strings beginning with formula characters as literal strings. Compute an independent reference total before writing.
2. Use openpyxl to set headings, formats, widths and formulas. For values 10 and 15 in A2 and A3 set A4 to =SUM(A2:A3). Save a draft. Recalculate with soffice --headless --convert-to xlsx --outdir recalculated draft.xlsx using a fresh output directory and an isolated -env:UserInstallation=file:///workspace/tmp/profile. Reject external links and macros.
3. Reopen twice, with data_only=False to check the formula and True for its cache (25 in the example). Reject errors, stale totals and missing values. Do not save again after recalc. Convert to PDF and inspect every page for clipped columns and missing Chinese labels. Deliver the recalculated XLSX.

Move only verified regular files into /workspace/output. Record names, sizes and SHA-256 digests. Keep drafts private.
