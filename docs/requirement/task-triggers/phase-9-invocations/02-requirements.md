# Phase 9 · Requirements

> Created 2026-12-29 · Based on G1–3.

US-1 An owner checks a specific trigger and its outcome. US-2 An operator distinguishes an occupied queue, live approval and failed delivery.

| Requirement | Acceptance |
|---|---|
| FR-1 / US-1 Add invocation_status to existing history | AC-1 Retain status, execution_status and delivery with new states |
| FR-2 / US-1 Add owner-scoped detail by occurrence ID | AC-2 Expose final results only on authorized detail reads |
| FR-3 / US-2 Include team steps, failures, timeouts and cancellation | AC-3 Track progress before synthesis and preserve unavailable evidence |
| FR-4 / US-2 Identify actionable live runtime controls | AC-4 Distinguish input and approval, exclude expired and stale controls |
