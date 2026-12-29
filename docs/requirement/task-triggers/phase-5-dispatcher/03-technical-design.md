# Phase 5 · Design

> Created 2026-12-29 · Based on FR-1–4.

The scheduler materializes due slots and asks the dispatcher to drain a bounded batch. The dispatcher owns the transaction, taking the shared admission advisory lock, scoped team, plan and pending occurrence in order. Rebuild identity under bound scope. Check eligibility before building an immutable delivery request. Only the team adapter invokes team submission. Validate the returned task, run and conversation before recording admission. Admission ends at runtime enqueue.

Keep the savepoint for partial inserts and the outer transaction for retry, pause and cancellation. Preserve expiry and capacity delays. Never log prompts or accepted output. No schema, HTTP, settings or deployment changes. Roll back API and worker together to phase 4.
