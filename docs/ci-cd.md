# CI checks for the search-card update

## What runs

GitHub reads .github/workflows/ci.yml on pull requests targeting main,
pushes to main or feature/** branches, and manual runs from the Actions tab.
A workflow is the full automation. Jobs run on separate fresh Ubuntu machines;
steps within a job run in order. The backend and frontend jobs run independently.

- backend-tests: Python 3.14, install requirements.txt, then python scripts/run_tests.py.
- frontend-checks: Node 22, npm ci, npm run lint, npm run build.
- ci-required: waits for both jobs and fails unless both succeeded, including
  when another job was skipped, cancelled or failed.

Python dependencies are pinned in requirements.txt; npm ci uses package-lock.json.
GitHub actions are pinned to resolved commit SHAs. Checks have read-only repository
permissions and require no deployment secrets or production database credentials.

## Run locally

From the project root:
    .venv\\Scripts\\python.exe scripts/run_tests.py

From frontend:
    npm ci
    npm run lint
    npm run build

The maintained backend suite currently contains the test_search_*.py modules:
criteria construction/generation, exact-instance transfer, no-target play,
starter assignments, shop purchase and SQLite reconstruction.
It uses in-memory databases; it does not import main or connect to the game DB.
Legacy print-based/stale test scripts are NOT included in this initial suite.
This is scoped feature regression coverage, not a comprehensive passing backend
suite or PostgreSQL/API/browser test claim. The runner rejects empty discovery.

## Reading a run

Open the Actions tab, select CardGamePlus CI, then a job and step.
The first failing command marks its job failed. Fix the code/test and push to
the same branch; GitHub runs the workflow again. Do not suppress failures simply
to make the check green.

## What this does not configure yet

A workflow file runs checks; it does not by itself prevent merging.
After a hosted run exists, make ci-required a required check on main.
Deployment settings for Render/Vercel are separate follow-up work.
No deployment, production credentials, migrations or automatic promotion are
included here. Only claim a working merge/release gate once it is configured
and a deliberately failing change is observed to be blocked.

## Measurement tooling update

The runner now also includes test_measurements.py. The backend job runs a
two-sample isolated measurement smoke via scripts/measure.py; see measurements.md.
Full collection is manual, and CI timing samples are not performance claims.
