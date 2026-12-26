# Knowledge content entry-point inventory

> Development inventory, 2026-12-05. Route registration checked. The verified guard subset is recorded below.

Paths are within `backend/src/agent_platform`. Expand any unresolved
entry before freeze. A route is complete only with exact symbol, caller,
guard or disablement, reviewer and behavioral evidence.

| Boundary | Code seam | Caller | Proposed ACL hook/disposition | Evidence | Reviewer |
|---|---|---|---|---|---|
| Source and download | business_capabilities/knowledge/routes.py::source, download | Authenticated Reader | READ before bytes/metadata | P2-IT-02 | JackChow (proposed reviewer) |
| Draft/admin preview | business_capabilities/knowledge/routes.py::preview, preview_task_result | Existing route principal | READ before emitting preview | P2-IT-02 | JackChow (proposed reviewer) |
| Search/rerank | business_capabilities/knowledge/retrieval.py::Retrieval._search | Verified scoped caller | SEARCH prefilter and recheck before hydrate | P2-IT-03 | JackChow (proposed reviewer) |
| Knowledge application test | business_capabilities/knowledge/center.py::KnowledgeCenter.test | Existing management caller | Route through same protected retrieval | P2-IT-03 | JackChow (proposed reviewer) |
| Runtime Tool | business_capabilities/knowledge/tools.py::KnowledgeToolContribution._search | Trusted bound Run | Disabled until L0–L3 and ACL verified | P2-IT-05 | JackChow (proposed reviewer) |
| Replay/history and summaries | core_platform/agent_runtime/engine.py::RuntimeEngine.run | Trusted restored Run | Revalidate on message rebuild | P2-IT-04 | JackChow (proposed reviewer) |
| Service Application release | business_capabilities/customer_service/service_apps/runtime.py::ApplicationRuntimeResolver.resolve | Published application binding; downstream caller binding must be proved | Resolver checks the release scope and loads Agent/Skill snapshots. It passes no authenticated Knowledge user. Keep protected use unavailable until the downstream runtime binding and retrieval checks are verified. | P2-CM-03 | JackChow (proposed reviewer) |
| Markdown/source export | business_capabilities/knowledge/routes.py::library_document_markdown, download | Authenticated Reader | Check READ and library/document relation before export | P2-IT-02 | JackChow (proposed reviewer) |
| Evaluation | applications/customer_service/platform_routes.py::evaluate, run_case; business_capabilities/evaluation/service.py::EvaluationService.run, run_case | Admin route and evaluation context | Keep protected data unavailable until provenance and scoped principal are verified | P2-CM-03 | JackChow (proposed reviewer) |

The route registration check enumerates the four owning routers and matches
their methods, relative paths and endpoint names to the manifest below. A
synthetic additional export is detected without dispatching the endpoint.
Consumer bindings and proposed dispositions still require behavior tests
before enrollment.

## Additional consumer boundaries

- `business_capabilities/skill_library/testing.py::SkillTestExecutor._knowledge`
  invokes `Retrieval.search`. Keep the protected lane closed until caller
  identity and scope reach retrieval.
- `business_capabilities/open_platform/knowledge.py::KnowledgeSync.authorize`
  accepts application credentials and grants access by application KB
  allowlist. Apply a protected-library exclusion before listing or syncing.
- `applications/customer_service/platform_routes.py::search, vector_search,
  knowledge_pages` dispatch directly into separate providers. A guard on the
  Knowledge Workspace search route alone cannot cover these paths.
- `business_capabilities/knowledge/workspace.py::library, list_documents,
  library_chunks` and `knowledge/center.py::KnowledgeCenter.diff` can return
  metadata or content outside the source/download handlers.

## 2A remediation evidence

`test_acl_http_path_precedence_revoke_and_metadata_only_ledger` exercises
direct source, download, preview and Markdown paths. It verifies path-local
and document-wide denial, no content after revoke, and ledger-fault denial.
The same test exercises catalogue, library, chunks, legacy document listing,
keyword, vector and combined search with synthetic enrollment.

`AclReads.require_preview_result` resolves the stored preview-task document
before reading results. The HTTP case verifies authorized preview results
and denial through another path and after revocation. It also checks that
the legacy routes for copies, versions, audit, delete checks, draft and
chunk edits, reprocess, tasks, review diff and ingestion pages withhold
enrolled content. The Open Platform selector fixture verifies both
management and application-facing listings, sync denial and the Skill
executor's inherited retrieval guard. See [the second remediation test
record](06-test-report.md#10-second-review-remediation-2026-12-05).

There are 70 registered routes. This evidence covers the DTR-13 and DTR-15
entry points. Live runtime identity binding, protected retrieval, and
approved enrollment remain open.

### Selector, aggregate and disclosure re-verification (2026-12-06)

`platform_routes.bases` delegates to the filtered `KnowledgeService.bases`
query. App list/detail and analytics exclude protected libraries and
related legacy data. The PostgreSQL HTTP fixture seeds a protected and
legacy app and search event. It verifies that the legacy rows and counts
remain visible, the protected rows and counts are omitted, and a
protected analytics target returns 404.

For direct content, the HTTP fixture revokes after the decision ledger
commits and before each of source, detail, download, synchronous
preview, Markdown and asynchronous preview result fetches content.
Each request returns 404. Review diff keeps the protection predicate in
the same statement that selects content. ACL mutation routes require
the Admin dependency before reaching the repository's live role check.

Evidence and the candidate fingerprint are recorded in
[the third remediation test record](06-test-report.md#13-third-review-remediation-2026-12-06).

## Registered route manifest

| Registered endpoint | Proposed disposition |
|---|---|

| `workspace DELETE /knowledge-workspace/applications/{app_id} delete_application` | Review selectors or aggregates for protected IDs and metadata. |
| `workspace DELETE /knowledge-workspace/acl/bindings/{binding_id} revoke_acl_binding` | Trusted live admin; scoped mutation and audit. |
| `workspace POST /knowledge-workspace/acl/bindings create_acl_binding` | Trusted live admin; scoped idempotent mutation and audit. |
| `workspace DELETE /knowledge-workspace/documents/{did} delete` | Retain existing authorization and verify protected targets and response fields. |
| `workspace DELETE /knowledge-workspace/folders/{fid} delete_folder` | Retain baseline permissions for input-only or non-Document operations. |
| `workspace DELETE /knowledge-workspace/libraries/{kid} delete_library` | Retain existing authorization and verify protected targets and response fields. |
| `workspace DELETE /knowledge-workspace/libraries/{kid}/documents/{did} unlink` | Retain existing authorization and verify protected targets and response fields. |
| `workspace GET /knowledge-workspace/analytics/overview analytics_overview` | Exclude protected resources from inventory, tasks and search statistics. |
| `workspace GET /knowledge-workspace/applications list_applications` | Omit applications referencing protected libraries. |
| `workspace GET /knowledge-workspace/applications/{app_id} get_application` | Withhold applications referencing protected libraries. |
| `workspace GET /knowledge-workspace/capabilities capabilities` | Retain baseline permissions for input-only or non-Document operations. |
| `workspace GET /knowledge-workspace/documents documents` | Filter persisted document content and metadata on the authorized path. |
| `workspace GET /knowledge-workspace/documents/{did} detail` | Require exact scoped READ before reading or returning content. |
| `workspace GET /knowledge-workspace/documents/{did}/download download` | Require exact scoped READ before reading or returning content. |
| `workspace GET /knowledge-workspace/documents/{did}/source source` | Require exact scoped READ before reading or returning content. |
| `workspace GET /knowledge-workspace/documents/{did}/tasks document_tasks` | Filter persisted document content and metadata on the authorized path. |
| `workspace GET /knowledge-workspace/folders folders` | Retain baseline permissions for input-only or non-Document operations. |
| `workspace GET /knowledge-workspace/libraries/{kid} library` | Filter persisted document content and metadata on the authorized path. |
| `workspace GET /knowledge-workspace/libraries/{kid}/audit library_audit` | Filter persisted document content and metadata on the authorized path. |
| `workspace GET /knowledge-workspace/libraries/{kid}/chunks library_chunks` | Filter persisted document content and metadata on the authorized path. |
| `workspace GET /knowledge-workspace/libraries/{kid}/delete-check library_delete_checks` | Filter persisted document content and metadata on the authorized path. |
| `workspace GET /knowledge-workspace/libraries/{kid}/documents/{did}/markdown library_document_markdown` | Require exact scoped READ before reading or returning content. |
| `workspace GET /knowledge-workspace/libraries/{kid}/versions library_versions` | Filter persisted document content and metadata on the authorized path. |
| `workspace GET /knowledge-workspace/reviews list_reviews` | Filter persisted document content and metadata on the authorized path. |
| `workspace GET /knowledge-workspace/reviews/{review_id}/diff review_diff` | Filter persisted document content and metadata on the authorized path. |
| `workspace GET /knowledge-workspace/search-library-choices search_library_choices` | Return IDs and names of enabled libraries in the active scope. Require SEARCH for protected selections and omit content. |
| `workspace GET /knowledge-workspace/tasks tasks` | Resolve the stored target and guard content and task metadata. |
| `workspace GET /knowledge-workspace/tasks/{tid}/result preview_task_result` | Resolve the stored target and guard content and task metadata. |
| `workspace PATCH /knowledge-workspace/documents/{did} move` | Retain existing authorization and verify protected targets and response fields. |
| `workspace PATCH /knowledge-workspace/folders/{fid} rename_folder` | Retain baseline permissions for input-only or non-Document operations. |
| `workspace PATCH /knowledge-workspace/libraries/{kid}/chunks/{chunk_id} edit_library_chunk` | Require exact scoped READ before reading or returning content. |
| `workspace POST /knowledge-workspace/applications create_application` | Review selectors or aggregates for protected IDs and metadata. |
| `workspace POST /knowledge-workspace/applications/{app_id}/test test_application` | Withhold protected retrieval until the 2B checks are available. |
| `workspace POST /knowledge-workspace/documents/{did}/preview preview` | Require exact scoped READ before reading or returning content. |
| `workspace POST /knowledge-workspace/documents/{did}/preview-tasks start_preview_task` | Resolve the stored target and guard content and task metadata. |
| `workspace POST /knowledge-workspace/documents/{did}/replace replace_file` | Retain existing authorization and verify protected targets and response fields. |
| `workspace POST /knowledge-workspace/folders create_folder` | Retain baseline permissions for input-only or non-Document operations. |
| `workspace POST /knowledge-workspace/libraries/{kid}/copy copy_library` | Retain existing authorization and verify protected targets and response fields. |
| `workspace POST /knowledge-workspace/libraries/{kid}/documents link` | Retain existing authorization and verify protected targets and response fields. |
| `workspace POST /knowledge-workspace/libraries/{kid}/documents/{did}/reprocess reprocess_library_document` | Resolve the stored target and guard content and task metadata. |
| `workspace POST /knowledge-workspace/libraries/{kid}/documents/{did}/review submit_review` | Retain existing authorization and verify protected targets and response fields. |
| `workspace POST /knowledge-workspace/libraries/{kid}/publish publish` | Retain existing authorization and verify protected targets and response fields. |
| `workspace POST /knowledge-workspace/reviews/{review_id}/decision decide_review` | Retain existing authorization and verify protected targets and response fields. |
| `workspace POST /knowledge-workspace/search search` | Withhold protected retrieval until the 2B checks are available. |
| `workspace POST /knowledge-workspace/tasks/{tid}/{action} task_action` | Resolve the stored target and guard content and task metadata. |
| `workspace POST /knowledge-workspace/uploads upload` | Retain existing authorization and verify protected targets and response fields. |
| `workspace PUT /knowledge-workspace/applications/{app_id} update_application` | Review selectors or aggregates for protected IDs and metadata. |
| `workspace PUT /knowledge-workspace/documents/{did}/draft save_draft` | Require exact scoped READ before reading or returning content. |
| `workspace PUT /knowledge-workspace/libraries/{kid}/settings save_settings` | Retain existing authorization and verify protected targets and response fields. |
| `platform GET /knowledge-bases bases` | Exclude protected and mixed libraries before counting documents. |
| `platform GET /knowledge-bases/{kid}/documents documents` | Filter persisted document content and metadata on the authorized path. |
| `platform GET /knowledge-bases/{kid}/jobs knowledge_jobs` | Resolve the legacy job’s scoped KB before returning job details or pages. |
| `platform GET /knowledge-bases/{kid}/vector-search vector_search` | Withhold protected retrieval until the 2B checks are available. |
| `platform GET /knowledge-jobs/{jid}/pages knowledge_pages` | Resolve the legacy job’s scoped KB before returning job details or pages. |
| `platform GET /knowledge/search search` | Withhold protected retrieval until the 2B checks are available. |
| `platform PATCH /documents/{did} enable_document` | Retain existing authorization and verify protected targets and response fields. |
| `platform POST /knowledge-bases create_base` | Review selectors or aggregates for protected IDs and metadata. |
| `platform POST /knowledge-bases/{kid}/documents create_document` | Retain existing authorization and verify protected targets and response fields. |
| `platform POST /knowledge-bases/{kid}/uploads knowledge_upload` | Retain existing authorization and verify protected targets and response fields. |
| `platform POST /knowledge-bases/{kid}/vector-index build_vector_index` | Retain existing authorization and verify protected targets and response fields. |
| `platform POST /knowledge-jobs/{jid}/cancel cancel_knowledge` | Retain existing authorization and verify protected targets and response fields. |
| `platform POST /knowledge-jobs/{jid}/retry retry_knowledge` | Retain existing authorization and verify protected targets and response fields. |
| `platform POST /knowledge/chunk-preview chunk_preview` | Retain baseline permissions for input-only or non-Document operations. |
| `platform PUT /knowledge-bases/{kid}/documents/{did} update_document` | Retain existing authorization and verify protected targets and response fields. |
| `open-public DELETE /knowledge-bases/{base_id}/documents/{external_id} remove_synced_document` | Keep protected libraries unavailable to application credentials. |
| `open-public GET /knowledge-bases authorized_knowledge` | Review selectors or aggregates for protected IDs and metadata. |
| `open-public GET /knowledge-bases/{base_id}/documents synced_documents` | Keep protected libraries unavailable to application credentials. |
| `open-public GET /knowledge-tasks/{task_id} knowledge_task` | Keep protected libraries unavailable to application credentials. |
| `open-public POST /knowledge-bases/{base_id}/publish publish_knowledge` | Keep protected libraries unavailable to application credentials. |
| `open-public PUT /knowledge-bases/{base_id}/documents/{external_id} sync_document` | Keep protected libraries unavailable to application credentials. |
| `open-management GET /open-platform/knowledge-bases eligible_knowledge` | Review selectors or aggregates for protected IDs and metadata. |

## Wiki workspace routes

[简体中文](content-entrypoint-inventory.zh-CN.md)

The route dependencies below are the first check. Page reads revalidate the linked source versions and content digests. Protected sources require document access. Search additionally checks search access. See the Wiki service and tests in backend/tests/test_wiki_m2.py and backend/tests/test_wiki_m6.py.

| Registered endpoint | Access and scope |
|---|---|
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki wiki_config` | KnowledgeBrowse. Check the library scope. |
| `workspace PUT /knowledge-workspace/libraries/{kid}/wiki configure_wiki` | KnowledgeManage. Check the library scope. |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/pages wiki_pages` | KnowledgeBrowse. Only current, unexpired publications. |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/drafts wiki_drafts` | KnowledgeManage. Revalidate page evidence. |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/pages create_wiki_page` | KnowledgeManage. Revalidate page evidence. |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/pages/{pid} wiki_page` | KnowledgeBrowse. Only current, unexpired publications. |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/draft wiki_head` | KnowledgeManage. Revalidate page evidence. |
| `workspace PUT /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/draft save_wiki_page` | KnowledgeManage. Revalidate page evidence. |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/versions/{version} wiki_version` | KnowledgeManage. Revalidate page evidence. |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/publish publish_wiki_page` | KnowledgePublish. Revalidate page evidence. |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/versions wiki_versions` | KnowledgeManage. Revalidate page evidence. |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/jobs wiki_jobs` | KnowledgeManage. Scope build tasks to the library. |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/jobs build_wiki` | KnowledgeManage. Scope build tasks to the library. |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/jobs/{jid}/cancel cancel_wiki` | KnowledgeManage. Scope build tasks to the library. |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/search wiki_test_search` | KnowledgeManage. Check search access to published evidence. |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/synthesize wiki_synthesize` | KnowledgeManage + ModelInvoke. Confirm model invocation and validate sources. |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/profiles wiki_profiles` | KnowledgeManage + ModelInvoke + ModelRead. List eligible model profiles. |
| `workspace GET /knowledge-workspace/libraries/{kid}/wiki/health wiki_health` | KnowledgeManage. Inspect visible page heads only. |
| `workspace POST /knowledge-workspace/libraries/{kid}/wiki/pages/{pid}/review wiki_review` | KnowledgePublish. Revalidate page evidence. |
