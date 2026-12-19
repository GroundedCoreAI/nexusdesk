> Planned | 2026-12-17 | Workspace chat phase 3 G1/G2

# Technical Design

## Data and flow
backend/migrations/versions/0108_chat_links.py adds actor/message references. applications/customer_service/customer_routes.py delegates to business_capabilities/conversation/service.py with ownership checks. Provide scoped GET, idempotent PUT and safe event summaries. frontend-workspace/src/features/employees/EmployeeDirectory.tsx uses existing SSE, review decisions and Export. Inbox renders personal links separately from team tasks. No configuration changes. Migrate before serving, revert bundle/API together and retain references on rollback.
