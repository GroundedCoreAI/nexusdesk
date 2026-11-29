# CI gating verification

Temporary file used to verify that a docs-only pull request skips the backend
and frontend suites (the `changes` job reports `backend=false frontend=false`).
It is deleted together with the verification branch and is never merged.
