# Phase 12 · Technical Design

> 2026-12-30 · T10.2–T10.6 · Codex · Based on phase 11 and the scheduled development request.

Use the existing plan APIs, strict full replacements and revision checks. Preview only schedule data. Add an owner inbox and a workspace-scoped aggregate audit endpoint before UUID routes. Never expose prompts in monitoring. Keep both scheduler topologies and native tool review unchanged.

## Delivery contract

Workspace uses the shared client and its trusted workspace header. A saved draft pins the current versions. Strip version fields from team assignment inputs, preserve the assignment order and leave dedicated conversation binding to the service. Restrict event schedules to teams. Parallel occurrences require new sessions without a budget. The scheduler performs all final checks.

Registry options are loaded from the published catalog, team directory and personal conversation history. Schedule preview calls the backend before formatting results with the selected timezone. Empty resource allowlists deny a category, whereas absent lists inherit the agent policy.

## Review and observability

The approval inbox joins the current revision to eligible occurrences while filtering by tenant, business, workspace, owner and actor. Reviews use the existing locked write path. Display the deadline and disable expired decisions. A separate monitor uses audit.read and returns aggregates, scoped executor versions and a limited projection of audit events. It exposes no user instructions, delivery outputs, actors or cross-workspace agent IDs. The console fetches on tab activation and refreshes every 30 seconds. Configuration values describe topology, not liveness.
