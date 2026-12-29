# Phase 7 · Requirements

> Created 2026-12-29 · Based on G1–3.

US-1 An owner chooses the conversation for repeated employee work. US-2 An operator can distinguish busy and inaccessible destinations.

| Requirement | Acceptance |
|---|---|
| FR-1 / US-1 Default new_session, teams remain fresh | AC-1 Legacy requests work, invalid combinations fail validation |
| FR-2 / US-1 existing_session takes a Workspace conversation UUID | AC-2 Only a matching live owner, scope and employee may continue it |
| FR-3 / US-1 dedicated_session allocates lazily | AC-3 Reuse on subsequent runs, no binding on rollback or sharing with another plan |
| FR-4 / US-2 Retain policy history and guard destination | AC-4 Busy work backs off, invalid targets block and pause without fallback |
