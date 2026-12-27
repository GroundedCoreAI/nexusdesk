# NexusDesk Platform Intelligence and Observability — Design Summary

| Item | Value |
|---|---|
| Version | 2.0 |
| Re-review alignment | 2026-12-04 |
| Status | Revised target design; implementation gated by Phase 0 |
| Full design | [Chinese full design](./platform-observability-v2.md) |
| Shared authorization baseline | [Authorization Architecture](../authorization/authorization-architecture.en.md) |

## 1. First-phase positioning

The Assistant's first phase consumes only currently available platform facts: PostgreSQL aggregate queries, Agent Execution/Run/Worker/Lease state, Model Gateway records, Tool execution ledgers, and existing notification/monitoring data.

This is **not** an independent observability fault domain. These queries share the current business PostgreSQL deployment and may degrade with it. The UI and result envelope must disclose source, time range, collection/update time, and data status.

Prometheus, OpenTelemetry, structured log collection, independent trace/log/metric storage, Alert Manager, and a dedicated observability query API are a separate platform engineering program. They are not prerequisites for the Assistant's read-only first phase.

## 2. Data domains

Keep three domains distinct:

1. **Business facts:** tickets, customers, conversations, and business aggregates.
2. **Platform runtime facts:** Agent, Run, Worker, Lease, Tool calls, and Model Gateway calls.
3. **Infrastructure signals:** host/container resources, service metrics, structured logs, distributed traces, and infrastructure alerts. Most of this domain requires future independent collection.

Do not present missing infrastructure telemetry as if it exists. A missing, stale, partial, or unavailable source must have an explicit status.

## 3. Authorization and data-scope requirements

- Every query runs through the shared platform Authorization/ExecutionPolicy boundary and a server-side Handler.
- Handlers derive deployment tenant, business, and workspace scope from the trusted Principal/Authorization Context.
- The current tenant means deployment. The first phase does not support organization/department hierarchy or cross-tenant queries.
- Model-generated filters, business/workspace IDs, resource IDs, and time ranges are untrusted. The server intersects them with trusted scope; they may narrow but never widen it.
- A platform-operations Profile does not automatically grant access to all business records. Business data and platform runtime data have separate source and permission requirements.
- Missing or invalid context fails closed. Never retry a failed scoped query as an unscoped tenant-wide query.
- Correlate decisions and results with `conversation_id`, `run_id`, and `tool_call_id`.

## 4. Result integrity

Structured metrics and tables are validated by the server and passed through from Tool results. The LLM may summarize or explain them, but cannot rewrite numeric values. Distinguish facts from inferences and return explicit `no_data`, `stale`, `partial`, or `unavailable` states.

The Agent must not execute arbitrary SQL. Access to observability data is through allowlisted Tools and controlled query services.

## 5. Delivery roadmap

- **Phase 0:** inventory current data sources, verify their authorization and scope behavior, add cross-business/workspace tests, and define data freshness/availability semantics.
- **Phase 1:** deliver read-only runtime and customer-service queries using existing sources; clearly disclose the shared PostgreSQL fault domain.
- **Phase 2:** improve metric definitions, historical aggregation, integrity checks, and event correlation.
- **Separate platform program:** introduce OpenTelemetry, Metrics, structured Logs, distributed Traces, independent storage, alert management, and a controlled query API.
- **Later:** correlation analysis, anomaly trends, root-cause candidates, SLO analysis, and approval-governed operational automation.

The independent observability program must have its own owner, requirements, deployment/fault-domain design, budget, tests, and acceptance criteria.
