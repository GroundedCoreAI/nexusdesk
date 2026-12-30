> Planned | 2026-12-28 | 01 G1–G3

# Requirements
## User stories and functions
|Story|Function|Input and behavior|
|---|---|---|
|US-1 Evaluator (G1)|FR-1|Resolve explicit locale then browser preferences then zh-CN. Export localized templates and validate columns before merging.|
|US-2 Operator (G2)|FR-2|Use customer locale or agent language for close and reopen. Auto uses recent customer text.|
|US-3 Author (G3)|FR-3|Accept a bounded language choice or follow source language.|
## Nonfunctional requirements
No global request state, extra model calls or destructive migrations.
## Acceptance criteria
|ID|Scenario|Expected|
|---|---|---|
|AC-1|Import translated, mixed and malformed sheets|Retain all mapped fields or reject ambiguity|
|AC-2|Transition a conversation|Same text in both records and delivery input|
|AC-3|Generate an article|Language instruction changes while exact evidence checks remain|
