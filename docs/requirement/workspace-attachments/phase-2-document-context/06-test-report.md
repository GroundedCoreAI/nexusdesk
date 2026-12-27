# M2 test report

Local Windows workspace, 2026-12-23, feat/conversation-culture based on 93175d4.

- Backend regression across 11 test modules including document context, gateway, tools, authorization, delegation and runtime instructions. 107 passed, 44 skipped. Final targeted reruns yielded 62 passed with 43 skipped and 45 passed with 1 skipped. These are the same tests, not additional counts.
- Workspace type check and production build passed. Playwright passed all 36 mocked-browser scenarios including live events and historical steps.
- Ruff check and format passed for 25 changed Python files. Git diff whitespace check passed. No full repository lint claim.
- A scripted model requested 8 chunks per batch. The native runtime fitted the batches to the smaller 16,000-character route and recovered 50,000 Chinese characters across 21 chunks in source order. Simulated model, ten-round ceiling, mocked storage. This tests delivery and budget handling, not model comprehension.
- The search query was exercised on SQLite with a compatible strpos function. PostgreSQL was unavailable during the original run. See the follow-up below.

## PostgreSQL follow-up, 2026-12-23

Codex ran Python 3.13 on Windows against a dedicated Docker PostgreSQL 17 instance. Alembic upgraded an empty database to `0114_workspace_attachments`. The API ran in process with demo or mocked providers. The database and worker paths used real connections.

| Check | Evidence | Result |
|---|---|---|
| Migration and storage | `test_workspace_attachments_postgres.py::test_attachment_upgrade_lifecycle_and_rollback` | Upgrade from 0113, downgrade, re-upgrade, concurrent worker exclusion, owner checks, Unicode boundary search and deletion passed. |
| Private delegation | `test_pa_delegation.py::test_private_reference_delegation` | Upload, parsing, owner download, foreign 404, history, invalid ID rejection, delegated search and loss of read access after deletion passed. |
| Regression | PostgreSQL selection across the two modules above plus `test_model_gateway.py`, `test_quickstart_assistants.py` and `test_knowledge_runtime_authorization.py` | 50 passed in 237.31 seconds with 46 warnings, including the 44 previously skipped cases. One non-PostgreSQL test was deselected. |
| Local unit checks | `test_document_context.py` and `test_workspace_attachments.py` | 27 passed. Counts overlap the original report. |

### Defects and retest

- D1. The first database run had 49 passes and one failure. Creating a second user during the active run produced `delegation_denied` even for a valid reference. The test now prepares both users before claiming the run and checks specifically for `attachment_denied` on an unrelated ID. Production authorization was unchanged.
- D2. Fixture teardown removed run bindings but left three attachment records. Cleanup now deletes attachments for the test tenant after its runs. The fresh database retest left zero attachments, chunks and bindings.
- The architecture gate, Git whitespace check and Ruff lint on both edited tests passed. Formatting passed for the delegation module and the edited fixture range. The shared fixture module has pre-existing formatting differences elsewhere.
- No live provider was called. Citation accuracy and partial-coverage wording with a configured model remain unverified.
