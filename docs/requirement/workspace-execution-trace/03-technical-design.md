# M6 · technical design

GET /api/v1/runs/{run_id}/trace uses the existing runtime read guard and owner verification. A read-only repeatable-read transaction joins direct children by lineage and scopes them to the same tenant, business, workspace and principal. The current delegation engine supports one child level plus team grouping. No migration is needed.

The open drawer polls every two seconds until all nodes terminate. The original SSE stream drives the events tab. Closing aborts reads. Reopening reconstructs history. A failed request falls back to the previous execution view or marks the snapshot stale.

Only explicit event fields are projected. The system prompt is used internally to distinguish injected instructions from configured Skills. The API omits prompts, reasoning, raw tool arguments, credentials and knowledge excerpts. Previews cap free text at 16,000 characters and mask known credential patterns. They remain owner data. Live ACL-enrolled libraries are omitted conservatively.

A terminal reply is evidence of text only. Browser export does not create a server file receipt. A 30-second event gap is a diagnostic hint. Active worker countdowns use the current effective timeout, excluding queued and waiting parents.
