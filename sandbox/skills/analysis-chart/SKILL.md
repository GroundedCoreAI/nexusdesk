---
name: analysis-chart
description: Analyze selected tabular data and produce a reproducible chart.
metadata:
  version: "1.0.0"
---

Required tools — `pandas`, `duckdb`, `matplotlib`, `cjk`.

Use only granted inputs in /workspace/input. Work in /workspace/project and /workspace/tmp. If a required tool is unavailable, report the gap without installing packages.

1. Load only selected local files with pandas. Declare ID and date types. Record input row count, units, duplicate keys and null treatment. Reject ambiguous joins before aggregation.
2. Register the frame with an in-memory DuckDB connection and aggregate with explicit grouping and ordering. Disable external access and extension auto-install. Reconcile the sum of groups with the independent pandas total, including null groups as appropriate.
3. Use matplotlib with the Agg backend. Label axes, units, period and data source. Use a Noto CJK font for Chinese. Reopen the PNG, inspect labels and compare plotted values with the summary table. Include assumptions and any excluded rows in the report.

Move only verified regular files into /workspace/output. Record names, sizes and SHA-256 digests. Keep drafts private.
