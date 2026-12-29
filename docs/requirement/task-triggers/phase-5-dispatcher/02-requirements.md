# Phase 5 · Requirements

> Created 2026-12-29 · Based on G1–2.

US-1 As an owner I want every trigger to use my current rights. US-2 As an operator I need safe retries after interrupted delivery.

| Requirement | Acceptance |
|---|---|
| FR-1 / US-1 Route all eligible occurrences through one dispatcher | AC-1 Observe all three sources with stable occurrence and task IDs |
| FR-2 / US-1 Recheck owner, executor, allowed version, event source and limits | AC-2 Denied work creates no execution, overlap and quota skip |
| FR-3 / US-2 Commit queue insertion and decision together | AC-3 Invalid receipts or capacity failures leave no partial work, retries preserve identity |
| FR-4 / US-2 Preserve worker modes, disabled behavior and concurrency | AC-4 Concurrent scans admit once, disabled workers admit none |
