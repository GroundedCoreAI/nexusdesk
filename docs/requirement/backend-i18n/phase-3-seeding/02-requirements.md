> Planned | 2026-12-28 | 01 G1–G3

# Requirements and user stories
|Story|Function|Acceptance|
|---|---|---|
|US-1 Installer|FR-1 Use seed_locale for new defaults, recognize previously seeded resources|AC-1 Repeat across locales without resetting operator edits|
|US-2 Customer and operator|FR-2 Resolve language per audience. Keep IDs, payloads, tool risks and confirmation rules|AC-2 Localized messages and unchanged business outcomes|
|US-3 Maintainer|FR-3 Validate Python literals and translation resources on backend changes|AC-3 Reject new unclassified literals, duplicate keys, missing languages and inconsistent placeholders|
## Nonfunctional constraints
No per-request global language state. Preserve Chinese parsing and historical input aliases.
