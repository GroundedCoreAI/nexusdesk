# Technical Design

## Flow and data
Use the scoped catalog and team API, rank locally and carry materials in React state. Reuse bounded text inputs. Load document codecs on demand. Read transient deltas and durable history separately.
## Configuration and model path
No migration or new credentials. Use the existing run gateway and action decision checks. Local matching does not call a model.
## Verification and rollback
Exercise Playwright fixtures and build. Revert the workspace bundle to roll back. Existing approvals remain on the server.
