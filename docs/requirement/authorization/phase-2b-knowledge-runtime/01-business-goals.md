# Knowledge Phase 2B — Business goals

> Status: Proposed for design review.
> Created: 2026-12-09 (Asia/Shanghai).
> Basis: [Phase 2A acceptance](../phase-2-knowledge-acl/07-acceptance-report.md#12-owner-acceptance-scope-decision-and-final-verdict-2026-12-06) and [authorization roadmap](../../../architecture/authorization/authorization-architecture.md#phase-2--knowledge-acl-userrole-only).

## Problem

An authorized user can search enrolled Knowledge over the scoped HTTP keyword path. The Run guard still refuses protected Knowledge before model or Tool dispatch. Vector retrieval and Runtime replay need to enforce the same live document decision.

## Goals

| ID | Goal | Success condition |
|---|---|---|
| G1 | Retrieve protected content in the scoped Knowledge lane | Only allowed published excerpts reach the caller or reranker across keyword, pgvector and hybrid search. |
| G2 | Enforce revocation during execution and replay | A denied source contributes no text to the next model request, including text derived into prior answers or summaries. |
| G3 | Allow the reviewed query Tool | A trusted, bound ReAct Run can invoke the approved query Tool only when every Tool and Knowledge decision permits it. |
| G4 | Make the completed authorization stages reproducible | After functional acceptance, create idempotent synthetic quickstart scenarios and verify the deployed integration build on the test server. |

## Scope

The first protected Runtime lane uses the existing configured pilot scope and pgvector. Protected Milvus, ambiguous scope or source provenance, and unsupported Runtime consumers refuse protected content. Existing unprotected retrieval and Runtime behavior remain covered by regression tests. Collection inheritance, new resource families, write Tools, and production activation retain their existing scope.
