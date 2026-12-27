# ADR AUTH-06 — Collection and deny precedence

> Status: Business scope approved by the requester in the authorization planning conversation.
> Scope: First Knowledge ACL release. Implementation freeze and production activation remain separate.

## Decision

Defer Collection and folder permissions. Use the requested KB as the access path and evaluate the underlying Document before disclosure. A KB link provides membership only. An applicable deny on the requested KB path blocks access through that path, even if the Document has an ALLOW. A KB-path deny on B does not block an independently authorized request through A. A document-wide DENY applies through every linked KB and overrides a path ALLOW. Missing applicable ALLOW denies in protected scope.

## Rollout

Existing libraries keep their current policy until explicitly enrolled. The Knowledge owner selects a small pilot and reviews each library's initial ACL. Start with authenticated employees with trusted local/SSO user bindings; external channels and unbound/service identities remain outside the protected pilot. Any unsupported principal fails closed on an enrolled library.

A legacy KB link or folder move cannot seed access. Rollback stops the protected lane where necessary and retains ACL and audit evidence.

| Evidence | Scenario |
|---|---|
| ACL-PATH | One document linked to A and B: A independently allows, B denies. A can return the document; B cannot. Adding a document-wide DENY blocks both. |
| ACL-EMPTY | Enrolled KB with no allow returns no content. |
| ACL-ENROLL | Unenrolled libraries retain their recorded baseline; externally sourced/unbound calls cannot enter the enrolled lane. |
