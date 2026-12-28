> Planned | 2026-12-28 | 02 AC-1–3

# Test plan
## Environment and scope
Local Python, synthetic payloads, temporary PostgreSQL for selected HTTP regressions.
|ID|Case|Expected|Trace|
|---|---|---|---|
|P2-UT-01|Current and historical alerts|Localized labels, unchanged evidence|FR-1|
|P2-UT-02|Catalogs and previews|Identifiers and imported text intact|FR-2|
|P2-UT-03|Memory flags and events|No change to customer facts or escalation|FR-3|
|P2-IT-01|HTTP and regression tests|Language selection per request and compatible defaults|AC-1–3|
|P2-CM-01|Ruff and architecture|No new violations|AC-1–3|
## Exit
Block on data or permission changes (P0), wrong language or failed regressions (P1).
