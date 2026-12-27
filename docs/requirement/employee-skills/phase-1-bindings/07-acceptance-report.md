# Developer acceptance

Developer self-check on 2026-12-15, branch feat/employee-skill-config. [Evidence](06-test-report.md).

AC1 passed isolated UI checks. AC2 passed unit checks. Database-backed publication, workspace isolation and live model behavior remain unverified locally. Run the PostgreSQL integration test before release and check an employee in a fresh conversation. Only the selected instruction text is added to the employee prompt. Binding does not execute a package or grant access to tools.
