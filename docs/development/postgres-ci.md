# PostgreSQL CI

## Coverage

All four required PostgreSQL checks retain their names. For backend PRs, only a verified merge diff confined to known business modules can narrow the suite. The mapping in `backend/tests/pg_ci.py` combines affected areas. A shared file, migration, CI change, test edit, unknown backend path or unavailable diff requests all PostgreSQL cases. Unrelated frontend and documentation PRs keep the existing step-level skips.

New PostgreSQL tests run by default. Use one additional `pg_analytics`, `pg_memory`, `pg_knowledge` or `pg_skills` marker only for a business scenario that is safe to omit on unrelated PRs. Keep authorization, tenant isolation, concurrency, migrations, delegation and cross-module contracts unconditionally selected. Pure helpers belong in the unit suite. A module-level PostgreSQL fixture can otherwise skip them even when their own code never connects to a database.

CI pushes to integration and main, manual dispatches and daily runs at 18:17 UTC use the full suite, including performance tests. The existing documentation-only push exclusions still apply. Separate concurrency groups prevent scheduled runs from cancelling deployment checks.

## Balancing and troubleshooting

The selection job builds one plan for all shards. It uses four disjoint timing reports from the latest successful integration push. Incomplete or invalid reports fall back to equal initial weights. The first successful integration push with this workflow supplies the baseline. Each worker uses pytest-split's least-duration algorithm and retains collection order within its group. Keep the timing file inside the backend project so test node IDs remain stable.

To inspect an individual shard, download the run's `pg-plan` artifact into `backend/pg-plan` and run the following from `backend` against a dedicated migrated PostgreSQL test database.

```sh
uv run pytest --rootdir=. -v -m "$(cat pg-plan/marker.txt)" --splits 4 --group 1 \
  --splitting-algorithm least_duration --durations-path pg-plan/times.json \
  --durations=15 --timeout=180 --timeout-method=thread -o faulthandler_timeout=120
```

Inspect the last verbose test ID and the stack dump after 120 seconds. At 180 seconds pytest-timeout terminates the process, including during fixture setup or cleanup. Each job uses a disposable database and has a 20-minute limit. Review the 15 slowest phases in successful logs before changing thresholds. A timeout is a failed check.
