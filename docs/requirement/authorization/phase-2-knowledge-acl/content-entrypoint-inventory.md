# Knowledge content entry-point inventory

> Draft verification inventory, 2026-12-05. Dispositions are proposed.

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
| Service Application release | business_capabilities/customer_service/service_apps/runtime.py::ApplicationRuntimeResolver.resolve | Published application binding; downstream caller binding must be proved | Verify release-to-retrieval path or disable protected use | P2-CM-03 | JackChow (proposed reviewer) |
| Markdown/source export | business_capabilities/knowledge/routes.py::library_document_markdown, download | Authenticated Reader | Check READ and library/document relation before export | P2-IT-02 | JackChow (proposed reviewer) |
| Evaluation | applications/customer_service/platform_routes.py::evaluate, run_case; business_capabilities/evaluation/service.py::EvaluationService.run, run_case | Admin route and evaluation context | Keep protected data unavailable until provenance and scoped principal are verified | P2-CM-03 | JackChow (proposed reviewer) |

Proposed `test_knowledge_content_entrypoint_inventory` enumerates route
registration and consumer bindings and compares their symbols with this
manifest. Missing entry, unreviewed reachable path, or changed disposition
without a denial/allowed behavioral fixture fails the check.
