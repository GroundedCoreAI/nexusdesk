# M4 · test plan

> Planned · 2026-12-23 · Workspace attachments · See the preceding phase documents

## Local cases
| Case | Method | Expected | Trace |
|---|---|---|---|
| P4-UT-01 | Role wiring and identity decisions | Auxiliary paths stay passive, mismatches cannot signal | FR1, FR3 |
| P4-IT-01 | Isolated Docker PostgreSQL 17, two boots, synthetic process | Fresh heartbeat or valid lease protects work | FR2 |
| P4-IT-02 | Concurrent claims, expired owner | One claimant, persisted recovery reason | FR3 |
| P4-CM-01 | Migration cycle, lint and architecture | Reversible schema and passing checks | FR1–3 |

Run host and composition regressions. Block on signal safety failures, regressions or open P0/P1.
