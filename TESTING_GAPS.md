# Testing gaps

Known gaps and problems in the test suite, roughly in the order they're worth fixing. They come from a review of the suite in November 2026. At the time, every test passed: 570 passed and 46 xfailed across both tiers, in about 100 seconds. The unit tier gives 99% line and branch coverage of the app code, and running the unit files in reverse order changes nothing. So the problems below are about what the suite doesn't enforce, not about tests that fail.

## Conventions to keep

The rules every test follows are listed in [tests/TEST_PLAN.md](tests/TEST_PLAN.md#rules-every-test-follows). New tests should follow them too.

## 1. Passing tests assert buggy behaviour (fixed)

Several passing tests used invalid input (`release_year="not a year"`, an unknown `media_type`, a 65-character genre, a user with no `users` row) to force 500s, so fixing those bugs would have broken them. They now fail the database with injected triggers instead, or patch `resolve_user_id` to raise a lost-connection error. The connection-leak test now covers a failure on the first write, one partway through, one in the second transaction, and one on a read. Breaking connection cleanup or the rollback makes these tests fail, so they still catch what they're for. What invalid input should return is covered by new xfails: B18 on `GET /collection`, B17 for genre length, and the new B23 and B24.

## 2. No CI

**Priority: high**

Nothing runs the tests automatically. There's no `.github/` directory and no other CI config. The 85% coverage minimum and the strict xfails only take effect when someone remembers to run `pytest`.

**Suggested fix:** add a GitHub Actions workflow. Run the unit tier on every push and the functional tier on pull requests. GitHub's Ubuntu runners have Docker, so the testcontainers path works there as is. Run it on the Python version picked in gap 4.

## 3. Open bugs (registry done, bugs still open)

**Priority: high (these are app bugs, not test gaps)**

The registry now exists. [tests/TEST_PLAN.md](tests/TEST_PLAN.md) defines every test ID and bug ID, lists the 20 open bugs with their priority and the test cases covering them, and records the fixed ones (B2, B3, B5, B13, B16, B20). It also lists the IDs nothing records (B1, B4, B6, B8, B9, B15, B19a, B21). The bug with no ID is now B25.

The three most urgent bugs (B5, B20, B16) are fixed, and so are the two pool startup bugs (B2, B3). What's left is the rest of the registry. **Suggested fix:** work through the Medium bugs next, starting with B17 (lengths, which also cause 500s partway through writes).

## 4. Tests run on a different Python version from deployment

**Priority: medium**

The tests were run on Python 3.10 (the local venv). The [Dockerfile](Dockerfile) uses `python:3.9-slim-bullseye`, and [zappa_settings.json](zappa_settings.json) targets 3.12. Zappa is being retired, so Docker is presumably the deployment going forward, but Python 3.9 reached end-of-life in October 2025. pytest 9 also appears to have dropped 3.9 support, so `requirements-dev.txt` probably won't install in that image.

**Suggested fix:** pick one supported Python version, update the Dockerfile to it, and make CI and the local venv use it too.

## 5. No checks against the real third-party APIs

**Priority: medium**

All seven search sources are stubbed with fixture files in [tests/fixtures/](tests/fixtures/), recorded at some point in the past. If an API changes its response format, nothing notices until users do. B22 shows this kind of drift has already happened.

**Suggested fix:** add one small live smoke test per source, behind an opt-in marker (for example `@pytest.mark.live`, left out of default runs). Run them by hand or nightly with real credentials from CI secrets. They should only check the shape of the response, not specific values.

## 6. The list of authenticated routes is maintained by hand

**Priority: medium**

`test_no_token_is_rejected_on_every_route` in [tests/functional/test_auth.py](tests/functional/test_auth.py) checks the hard-coded `AUTHENTICATED_ROUTES` list. It currently matches all 15 authenticated routes in [api.py](api.py), but a new route added without `@authenticate_request` would never be checked.

**Suggested fix:** build the list from `app.url_map`, minus an explicit list of public routes (`/` and `/webhooks/clerk`), filling in path parameters with dummy values.

## 7. `FakeDB` silently accepts queries it wasn't set up for

**Priority: medium**

In [tests/helpers.py](tests/helpers.py), SQL that matches no scripted fragment returns no rows, with no error. A typo in a fragment, or a query that was renamed, can turn a test into one that passes without checking anything.

**Suggested fix:** add an optional strict mode, or make it the default, that raises on unmatched SQL. Tests that expect an empty result then register it explicitly, for example `db.on("SELECT id FROM items", rows=[])`.

## 8. Coverage configuration

**Priority: low**

* **Stale and dead entries.** [.coveragerc](.coveragerc) excludes `Collections/*`, which doesn't exist. It also excludes [Utilities/ValidateRequestInput.py](Utilities/ValidateRequestInput.py) and [Workers/CollectionWorker.py](Workers/CollectionWorker.py), which nothing imports. Delete the dead code rather than excluding it. `ValidateRequestInput` sets a 512-character summary limit, which contradicts the 1024 behind B17, and could mislead whoever adds validation.
* **Test files are measured too.** With a plain `--cov=.`, the test files count toward the total. The README's narrower command is right, but nothing makes it the default.
* **No branch coverage by default.** Branch coverage is also 99% today, but nothing keeps it there.
* **The functional tier is never measured.** You can't see code that's covered only through mocks.

**Suggested fix:** in `.coveragerc`, set `source = api, Workers, Utilities, DataClasses` and `branch = True` under `[run]`, and remove the stale `omit` entries. Optionally, collect functional coverage too and combine the two reports.

## 9. Smaller gaps

**Priority: low**

* **Uncovered code paths.** The webhook decorator's unexpected-error branch ([Utilities/VerifyClerkWebhook.py:60-62](Utilities/VerifyClerkWebhook.py#L60-L62)) and two branches in `BaseWorker` startup ([Workers/BaseWorker.py](Workers/BaseWorker.py) lines 31 and 45) have no tests.
* **The end-to-end test is thin.** [tests/functional/test_journey.py](tests/functional/test_journey.py) covers a single book. A second run with a source that makes follow-up detail requests (movie or board game), plus a bulk add, would be cheap to add.
