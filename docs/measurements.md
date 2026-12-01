# Local measurement tools

Run from the project root with your virtual-environment Python:

    python scripts/measure.py --samples 50 --users 4
    python scripts/measure.py --samples 2 --users 2 --output measurement-results/smoke.json

The command creates a temporary SQLite database BEFORE importing the API,
seeds synthetic users/collections/decks, starts an isolated loopback API on an
available port, measures requests, stops the server and deletes the fixture DB.
It ignores any preexisting DATABASE_URL and has no hosted-target option.
It does not modify your game DB or add instrumentation to normal app startup.

Reports are JSON under ignored measurement-results/. Do not commit raw personal
production reports. These fixtures are synthetic; auth tokens/passwords are not
written to the report. Commit/dirty state and environment are included.

## What is measured

- /game/start for 40- and 52-card default decks: loopback client elapsed time,
  from before request to fully read response, and request-scoped SQL command counts.
- /cards/, deck details and /shop/: fixed-size synthetic inventory timing/query counts.
- /game/play: first action in a freshly initialized 40-card match per sample.
  The preceding start is outside the play timer.
- Deck reconstruction and engine initialization: separate in-process timers;
  initialization excludes AI deck construction.
- Distinct-user parallel plays and same-user parallel plays: response statuses,
  returned turns and distinct runtime instances. Same-user races are observations,
  not automatically considered acceptable or exactly-once processing.
- Catalogue generation: isolated repeated function timing and a separate
  tracemalloc allocation sample. This is not module import/cold startup timing.
- Session memory: abandoned active-match count and separate explicit start/end
  service cycles, without complete-game victory or reward simulation.
- Definition inventory and actual regression-suite command/output. Template
  counts are not working-mechanic counts. Criteria generation is not per-login.

## Interpret results

Read operations.*.failures before successful latency. Successful and all-response
distributions are separate. Percentiles use nearest rank (median uses midpoint);
raw samples and SQL counts remain available. Small sample p99 is not strong
tail-latency evidence. A two-sample CI smoke establishes harness operation only,
not performance or capacity.

SQL counters use a mutable request ContextVar propagated into sync handlers,
so different requests do not share a global counter. Counter hooks are installed
only in this measurement process. Command counts include actual SQL executions,
not rows returned or a guaranteed measure of all network round trips.

tracemalloc measures traced Python allocations, not total process RSS; allocator/
ORM caches and garbage collection affect retained deltas. Memory tracing is not
enabled for timing runs. Session cleanup cycles do not prove abandoned-match
expiry, restart persistence or leak freedom. The report explicitly shows retained
abandoned sessions rather than inventing a cleanup policy.

Initial login/token setup, seeding and HTTP warmup are outside timed workloads.
No cold-start result is claimed. Local SQLite numbers do not describe Render,
PostgreSQL, browsers, real users or production concurrency. Record CPU/hardware
details alongside reports when comparing hosts. No fixed speed threshold is
enforced in CI. Comparable before/after workloads are required for speedup claims.

## CI and scope

scripts/run_tests.py includes search regression and measurement utility tests.
The backend CI job also runs a tiny harness smoke. CI runner timings are not
resume benchmarks. Full collection is a separate deliberate local run.
HTTPX is not required by this harness; it uses standard-library HTTP requests.

Future extensions: production-like isolated PostgreSQL fixture; cold-import
measurement; scoped module coverage; full-match/reward concurrency checks and
more inventory sizes. No hosted load test is configured.

The harness also creates an ephemeral JWT signing key before app import. It does not depend on your local .env or require production secrets in CI.
