# Phase 6 · Acceptance plan

> Executed locally · 2026-12-12 · Based on [G1–3](01-business-goals.md), [AC-1–4](02-requirements.md) and the [test plan](04-test-plan.md).

## Scope and responsibility

One acceptance owner may execute the checks and record the conclusion. Developer checks do not imply independent owner acceptance or production activation.

## Prerequisites

Require passing applicable tests and no open P0 or P1. Exercise writes in isolated Quickstart. Preserve retained PostgreSQL, mock business and volumes.

## Functional scenarios

| ID | Step | Pass criterion | Evidence |
|---|---|---|---|
| A1 / AC-1 | Follow a role and open three centers | Correct destinations and retained context | P6-IT-01 |
| A2 / AC-2 | Review and exercise parent and child rules | One consistent list, exact target and expected runtime sequence | P6-IT-02–03 |
| A3 / AC-3 | Grant each subject type, inspect sources and revoke | Scope, rule state and fallback match decisions | P6-IT-04 |
| A4 / AC-4 | Compare direct links and navigation as viewer and admin | No hidden-page bypass or privileged operation elevation | P6-IT-05–06 |

## Manual checks

Check toolbar hierarchy and narrow-screen menu selection against the approved prototype (A1, A3). Review how the decision explains inherited access after revocation (A3).

## Hard gates

| ID | Gate | Evidence |
|---|---|---|
| C1 | Scope isolation, no privileged writes or secrets exposed | P6-CM-02 and P6-IT-06 |
| C2 | Prior rules, migration safety and runtime behavior retained | P6-CM-01 and P6-IT-03 |
| C3 | Only app replaced, health and migration verified, old data intact | Compare service identities, volume mounts, revision and read-only 46437 smoke results |

## Decision and record

Record owner, executor, date, revision and working tree, environment, observations, evidence and verdict once in the acceptance report. Require all A and C checks. Only non-blocking P2/P3 issues with owners and deadlines may qualify a pass. Record unavailable evidence as pending_env. A failed gate requires correction and retest.
