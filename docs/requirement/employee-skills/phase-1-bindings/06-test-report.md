# Test results

Windows developer run on 2026-12-15. The console production build and type check passed. All four locales passed the key check. Ruff passed. The non-PostgreSQL selection across employee skills, agent execution compatibility and skill contracts passed 14 tests.

UT1 verified empty defaults, duplicate rejection, pin ordering, missing versions and prompt length. A Chromium component check with mocked options upgraded a pin, added a second skill and removed the first. IT1 in test_skill_library_api_postgres.py was collected and skipped because TEST_DATABASE_URL was unavailable.
