# Platform API Decoupling

The platform API used to be registered by the customer-service business
application. Every platform capability therefore looked like a customer-service
endpoint, and any new business would have had to re-register identity, model
gateway, knowledge, skills, monitoring, and execution credentials just to be
usable. This document records the boundary that replaced that arrangement and
the tests that keep it from regressing.

## Route ownership

| Route kind | Owner | Where it is defined |
|---|---|---|
| Core infrastructure (identity, access control, model gateway, tool gateway, execution credentials, monitoring) | Platform | `core_platform/*`, mounted by `applications/platform/application.py` |
| Reusable capabilities (AI employees and teams, tools, knowledge, evaluation, channels, extensions, observability) | Platform | `applications/platform/routes/*` |
| Customer-service domain (staff, conversations, handoffs, tickets, routing decisions, policy, actions) | Business | `applications/customer_service/customer_routes.py` |
| Channel ingress | Business (customer-service) | `applications/platform/routes/ingress.py`, mounted under the business prefix |

Rules:

1. A handler lives with the capability it serves. A route module moves to
   `applications/platform` when the handler no longer carries business-specific
   semantics.
2. Only `applications/platform` and the business registrant may call
   `include_router`. Capability modules never mount other routers.
3. `applications/platform` must not import `applications.customer_service`;
   `business_capabilities` must not import the application assembly. Both are
   enforced by `backend/tests/test_architecture_dependencies.py`.

## Mounting

`create_app` performs exactly two steps:

```text
register_platform_routes(app)      # /api/v1 and /openapi/v1 roots
business_registry.register_routes(app)  # /api/v1/{business}
```

`BusinessRegistry` still resolves a business by the longest mounted prefix and
never claims root paths unless it holds a single root-mounted business. The
production entrypoint (`customer_service.main:app`) registers one business with
an empty prefix, so its paths stay exactly as they were before the decoupling.

## Scope and authorization

Route ownership and data scope are independent:

- Ownership answers "which capability does this URL belong to".
- Scope answers "which tenant, business, and workspace may this request touch".

Business scope resolution order is: mounted business prefix, then the optional
`X-Business-ID` header, then the single-business registry default. A request
whose scope names no business fails closed (`403 business_scope_required`) when
it tries to read or write scoped data, and a workspace without a business is
rejected before the handler runs. Callers outside a request context (seeds,
migrations, CLI) retain an explicit compatibility scope.

## Compatibility contract

`backend/tests/fixtures/production_routes.txt` snapshots every production
`METHOD /path` pair. Any change to that file is a client-visible change and
needs an explicit decision, not an incidental refactor.

## Tests

| Test | Guarantee |
|---|---|
| `test_platform_route_registration.py` | Production inventory unchanged; platform roots present for every entrypoint; no duplicates; platform API mounts without any business registration |
| `test_business_scope_fail_closed.py` | Scope sources and fail-closed behavior |
| `test_architecture_dependencies.py` | Layer direction and namespace reservations |
| `test_core_boundaries.py` | Migrated routes use service groups, not aggregate attributes |

## Follow-ups

- `/me`, `/policy`, and `/actions` still sit in `customer_routes.py`; they are
  platform concerns and should move with the next capability split.
- Open platform public routes (`/openapi/v1/*`) are still registered by the
  business registrant; only the platform-wide part should move.
- Runtime, memory, and approval routers remain business-owned until their
  handlers stop relying on customer-service state.
