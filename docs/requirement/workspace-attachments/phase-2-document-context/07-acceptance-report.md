# M2 acceptance report

> Revised 2026-12-23 by Codex against the local working tree based on 93175d4.
> See the [acceptance plan](05-acceptance-plan.md) and [test report](06-test-report.md).

## Local acceptance

The original review left AC5 pending. The PostgreSQL retest closes that gap.

| Criterion | Result | Evidence |
|---|---|---|
| AC1 | Pass | Route limits, serialized overflow and fallback tests in test_document_context.py. |
| AC2 | Pass | Pinned system instructions and the latest parallel tool batch survived compaction. |
| AC3 | Pass | Search and non-contiguous reads did not receive full coverage credit. |
| AC4 | Pass | Budget and progress event assertions excluded private text. |
| AC5 | Pass | The PostgreSQL follow-up verified upload, parsing, history, isolation, delegated search, deletion and revoked read access. Migration 0114 was rolled back and reapplied successfully. |

## Release status

Local engineering checks passed for AC1 through AC5. M1 and M2 remain unapproved for release. Before release, the acceptance owner should run a representative document through a configured model, compare citations with source text and check that the response describes incomplete coverage when rounds run out. The scripted model established delivery only. External CLI engines retain their own context policies. Round limits and continuation behavior are unchanged.
