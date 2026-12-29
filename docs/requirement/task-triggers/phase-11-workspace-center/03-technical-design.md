# Phase 11 · Technical Design

> T10.1 · 2026-12-29 · Codex · Based on phase 10 and the Workspace request.

Use #/automations, the scoped Workspace client and GET /task-plans with optional q and state before offset and size. Fetch one extra row. Load metrics independently. Confirm actions with native dialogs, bind writes to revision and assign a request UUID per manual trigger.

## Access and delivery

The sidebar and deep link require team.task.read. The API rechecks the authenticated owner in the current tenant, business and workspace. The center never queries other owners. Users with team.task.submit can confirm enable, pause and manual requests. Enabling a reviewed plan also needs approval.process. Event plans exclude manual submission. The scheduler decides whether a request can proceed.

## Presentation

Display the local next delivery timestamp and the original schedule timezone. Metrics cover all personal plans and use UTC day boundaries. Filtering affects only the list. Page size is 20. A failed metrics request leaves the list usable. The client aborts stale reads and refreshes after writes. A network failure leaves delivery uncertain, so the client avoids automatic resubmission. New plan authoring and review actions are outside this phase.
