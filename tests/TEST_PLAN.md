# Test plan

This is the list of every test case in the suite and every known bug, and the rules for adding to both. Each test has an ID comment on its `def` line (for example `# U-ITEM-3`). Each known bug has a `B#` ID, cited in the reason of the xfail that covers it. This file is where both kinds of ID are defined.

How to run the tests is in the [README](../README.md#running-tests). Known weaknesses of the suite itself are in [TESTING_GAPS.md](../TESTING_GAPS.md).

**At a glance (December 2026):** 627 test cases. 586 pass, and 41 are strict xfails covering 19 open bugs. One more open bug, B19e, has no xfail.

| Tier | Cases | Pass | xfail |
|---|---|---|---|
| Unit (`tests/unit`) | 469 | 445 | 24 |
| Functional (`tests/functional`) | 158 | 141 | 17 |

## Contents

1. [Tiers](#tiers)
2. [IDs and conventions](#ids-and-conventions)
3. [Bug registry](#bug-registry)
4. [Unit test cases](#unit-test-cases)
5. [Functional test cases](#functional-test-cases)
6. [Keeping this file current](#keeping-this-file-current)

## Tiers

**Unit** tests check one module at a time, fully offline:

* `pytest_socket` blocks all network access.
* `responses` stubs HTTP calls to third-party APIs, using the recorded replies in [fixtures/](fixtures/).
* `FakeDB` ([helpers.py](helpers.py)) stands in for MySQL. Tests script its replies with `db.on(...)` and `db.fail_on(...)`, then assert on the SQL it received.
* Route tests use the real Flask app with every worker replaced by a `MagicMock`.

**Functional** tests run the real app against a real MySQL 8.0 database. The database is a throwaway Docker container, or the server named by `TEST_DB_HOST`. Only `collection_test` is ever touched.

* Third-party APIs are still stubbed with `responses`.
* Auth runs for real. Only Clerk's signing-key (JWKS) download is stubbed, tokens are real RS256 JWTs, and webhooks carry real Svix signatures.
* Routes that only test authorization use `SKIP_AUTH`/`DEV_USER_ID` (the `client_as` fixture), scoped to a single request.

Both tiers install a fake `Workers.secrets` module before any app code is imported, so real credentials are never loaded.

## IDs and conventions

### Test IDs

A test ID is `<tier>-<area>-<number>`. `U` is the unit tier and `F` is the functional tier. One ID is one test case, which may take several test functions or parametrized cases to cover. A comment like `# F-COL-1 to 7` means a single parametrized test covers seven cases.

| Prefix | Area | File |
|---|---|---|
| U-API | Routes, request validation, responses, request logging, webhook handler | [unit/test_routes.py](unit/test_routes.py) |
| U-AUTH | Clerk authentication and the `SKIP_AUTH` bypass | [unit/test_auth.py](unit/test_auth.py) |
| U-HOOK | Svix webhook signature verification | [unit/test_webhook_verification.py](unit/test_webhook_verification.py) |
| U-BASE | Connection pool, connection contexts, error log fields | [unit/test_base_worker.py](unit/test_base_worker.py) |
| U-ITEM | `ItemWorker`: catalog and collection | [unit/test_item_worker.py](unit/test_item_worker.py) |
| U-LIST | `ListWorker` | [unit/test_list_worker.py](unit/test_list_worker.py) |
| U-USER | `UserWorker` | [unit/test_user_worker.py](unit/test_user_worker.py) |
| U-ROW, U-EXC | Mapping view rows to `Item`s; the standard failure response | [unit/test_row_mapping.py](unit/test_row_mapping.py) |
| U-SD | `SearchWorker` dispatch and the IGDB token | [unit/test_search_dispatch.py](unit/test_search_dispatch.py) |
| U-BOOK, U-MOV, U-VG, U-BGG, U-RPG, U-ANI, U-MUS, U-PAGE | Per-source search lookups and paging | [unit/test_search_lookups.py](unit/test_search_lookups.py) |
| U-RES, U-PLAT, U-GIF, U-RED | Small utilities | [unit/test_pure_functions.py](unit/test_pure_functions.py) |
| F-AUTH | Real token verification | [functional/test_auth.py](functional/test_auth.py) |
| F-COL | Collection routes | [functional/test_collection.py](functional/test_collection.py) |
| F-LST | List routes | [functional/test_lists.py](functional/test_lists.py) |
| F-WH | Clerk webhooks | [functional/test_webhooks.py](functional/test_webhooks.py) |
| F-SRCH | Search against stubbed upstreams | [functional/test_search.py](functional/test_search.py) |
| F-RES | Resilience: failures, outages, logging | [functional/test_resilience.py](functional/test_resilience.py) |
| F-DB | Schema and test-database guard | [functional/test_schema.py](functional/test_schema.py) |
| F-E2E | End-to-end journey | [functional/test_journey.py](functional/test_journey.py) |

IDs are never reused or renumbered. A new case takes the next free number in its area, even when it belongs next to an older one.

### Rules every test follows

* **Known bugs are strict xfails.** Mark them `@pytest.mark.xfail(reason="B#: …")`, and describe the *correct* behaviour in the test. `xfail_strict = true` in [pytest.ini](../pytest.ini) makes a fixed bug show up as an `XPASS(strict)` failure. That's the reminder to remove the marker and update the [bug registry](#bug-registry).
* **A fixture error on an xfail test counts as a failure.** The hook in [conftest.py](conftest.py) does this, so a test that never ran (say, because Docker is down) can't pass as an expected failure.
* **Server errors are forced with server failures, never with invalid input.** In functional tests, use `db.failing_inserts(table, when=...)`, which adds a temporary MySQL trigger that rejects inserts. Or patch a worker dependency so it raises. Input that's invalid today becomes a 400 once it's validated, and a test using it to get a 500 then breaks or quietly stops testing anything. What invalid input *should* return goes in its own test, as an xfail against its bug.
* **The functional tier only touches `collection_test`.** It only connects to localhost (or `TEST_DB_HOST`), and `assert_test_database` runs before any truncate.

## Bug registry

Bugs found by the suite and not yet fixed. Each one is covered by at least one strict xfail, except B19e (see its notes). **Priority** is a suggestion: the November 2026 review ranked B5, B20 and B16 as most urgent (all three are now fixed), and the rest are graded by impact on users.

The next free ID is **B26**. The B19 family (B19b to B19i) covers search lookups mishandling upstream data. New bugs of that kind take the next letter, starting at B19j.

### Open

| Bug | Priority | Problem | Correct behaviour | Test cases |
|---|---|---|---|---|
| B11 | Medium | A bulk add where every item fails still reports `passed=True`, and the same item twice in one request violates the primary key | All failing reports failure, and repeats are collapsed | U-ITEM-29, U-ITEM-30, F-COL-16 |
| B17 | Medium | Lengths aren't validated. Summaries over 1024 characters (BoardGameGeek descriptions can be longer) and genre names over 64 fail with a 500, partway through the write. List names over 64 are a 500, and blank names are accepted | Long summaries are accepted, and overlong or blank names are a 400 before anything is written | F-COL-21, F-COL-24, F-LST-17, F-SRCH-19 |
| B19c | Medium | An empty TMDB `release_date` becomes an empty-string year, which the SMALLINT column rejects, so the movie can't be saved | No date gives no year (`None`) | U-MOV-6, F-SRCH-20 |
| B19d | Medium | Anime with no English title get a null title | Fall back to another title | U-ANI-4 |
| B19h | Medium | BoardGameGeek lookups ignore the page, so every page is identical | Each page returns different results | U-BGG-6 |
| B19i | Medium | One malformed BoardGameGeek or RPGGeek record fails the whole search | The bad record is skipped | U-BGG-5, U-RPG-3 |
| B22 | Medium | The installed Discogs client's `Master` model has no year or notes, so albums lose both | Albums keep their year and notes | F-SRCH-7 |
| B14 | Low | Pool state is assigned to `cls`, so each worker subclass builds its own pool | All workers share one pool | U-BASE-9 |
| B18 | Low | A valid token with no `users` row is a 500, when adding and when reading | 404, with nothing written | F-COL-25 |
| B10 | Low | A page number below 1 isn't rejected, becomes a negative `OFFSET` and fails as a SQL error | 400 | U-API-13, F-LST-18 |
| B7 | Low | `created_by` isn't validated, so a string is iterated one character at a time | 400 unless it's a list | U-API-15 |
| B25 | Low | Non-dict elements in a bulk add aren't validated, so the `TypeError` becomes a 500 | 400 | U-API-14 |
| B23 | Low | A `release_year` that isn't a number isn't validated, so the insert fails as a 500 | 400, with nothing written | F-COL-27 |
| B24 | Low | An unknown `media_type` on a single add isn't validated, so it fails as a 500 | 400, with nothing written | F-COL-28 |
| B12 | Low | Null first and last names in a Clerk webhook produce the username `'None None'` | `'Unknown'` | U-API-21, F-WH-9 |
| B19b | Low | A null TMDB `poster_path` is formatted into the image URL | No image (`None`) | U-MOV-5 |
| B19f | Low | An IGDB game with no release date is reported as 1970 (1969 in US time zones) | No year (`None`) | U-VG-8 |
| B19g | Low | `next_page` keeps incrementing when a search returns no results, for all seven media types | `next_page` is `None` | U-PAGE-2 |
| B19e | Low | RPG results are plain dicts rather than `Item`s | RPG results are `Item`s like every other type | U-RPG-2 (passes; see notes) |

**Notes**

* **B19e has no xfail.** The RPG tests read either shape, so they keep passing once it's fixed, and nothing flags the fix. When you fix it, make U-RPG-2 require an `Item`, then mark B19e fixed here.
* **F-COL-21 is split.** A passing test forces a mid-write failure with an injected trigger to check the rollback, and a separate B17 xfail checks that an overlong genre is a 400. So the rollback stays tested once B17 is fixed.
* **B16 leaves a narrow race.** Ownership is checked before the catalog write, and `add_item_to_list` checks it again. If the owner deletes the list between those two checks, the catalog item is still written and the request is a 404. The leftover is an unlinked catalog row, which is harmless, and closing the gap would mean one transaction across `ItemWorker` and `ListWorker`. Keep the second check: it's what U-API-11's add-to-list case covers.
* **B13 depends on a race.** It can only be triggered through the API by a duplicate-key race, so it's tested at the unit level (U-BASE-17), not through F-RES-6.

### Fixed

| Bug | Problem | Evidence |
|---|---|---|
| B2 | On a cold pool, `check_item` read the media-type mappings before they were loaded, so an existing item looked new and re-adding it was a 500 | U-ITEM-3 and F-RES-4 pass. `check_item` now opens its cursor before reading the mappings, so unknown media types check out a connection but run no query (U-ITEM-1) |
| B3 | The pool was marked initialized before the mappings loaded, so a failed load was never retried | U-BASE-8 passes. The pool and the mappings have separate flags, so a failed load is retried on the next request without rebuilding the pool |
| B5 | Any non-empty `SKIP_AUTH`, including `false` or `0`, disabled authentication (security) | U-AUTH-2, F-AUTH-9 pass |
| B13 | Raw database messages, which can contain user values, were logged | U-BASE-17 (`test_raw_database_messages_are_not_logged`) passes |
| B16 | Adding to a list that didn't exist, or that someone else owned, created the catalog item before checking list ownership | F-LST-15, F-LST-19, U-API-28 and U-LIST-16 pass. See the race note under **Open** |
| B20 | An IGDB token failure at import took down the whole API, not just video game search | F-RES-5 and U-SD-7 pass |

### IDs with no record

B1, B4, B6, B8, B9, B15, B19a and B21 don't appear anywhere in the repo. They were probably fixed or dropped before the suite was committed, but nothing says which. Don't reuse them. If you find out what they were, record it under **Fixed**, or as an open bug with a test.

## Unit test cases

Status is **Pass** unless an xfail is listed.

### Routes and responses (U-API)

| ID | Checks | Status |
|---|---|---|
| U-API-1 | `create_response` builds the standard `{status, data, err_msg, next_page}` body for success and failure | Pass |
| U-API-2 | The health check `/` needs no auth | Pass |
| U-API-3 | On every authenticated route (all 15), an auth failure is a 401 and no worker is called | Pass |
| U-API-4 | Every user-scoped route passes the authenticated user to the worker, ignoring a `user_id` in the body | Pass |
| U-API-5 | A missing required field on the item routes is a 400 naming the field, and so is an empty body | Pass |
| U-API-6 | Bulk add needs a non-empty list, and a bad element is reported by index | Pass |
| U-API-7 | The delete routes reject bodies without `id` or `ids` | Pass |
| U-API-8 | Creating and renaming a list need `list_name` | Pass |
| U-API-9 | Every item field in the request reaches the worker, and absent optional fields are `None` | Pass |
| U-API-10 | A worker failure is a 500 on every route. When the catalog add fails on add-to-list, the list step is skipped | Pass |
| U-API-11 | A worker's `not_found` becomes a 404 on the list routes | Pass |
| U-API-12 | A non-integer page is a 400, a non-integer list ID is a 404, and the wrong method is a 405 | Pass |
| U-API-13 | Page 0 or -1 is a 400 | xfail B10 |
| U-API-14 | Malformed JSON is a 400, the wrong content type is a 415, and a non-dict bulk element is a 400 | xfail B25 (non-dict element only) |
| U-API-15 | A string `created_by` is a 400 | xfail B7 |
| U-API-16 | Search without `media_type` is a 400 that explains why | Pass |
| U-API-17 | Search with an unknown `media_type` is a 400. An upstream failure returns empty `data` | Pass |
| U-API-18 | Search forwards filters, the page and `next_page` | Pass |
| U-API-19 | Failure bodies never contain tracebacks or user IDs, for 500s on every user route and for per-item bulk failures | Pass |
| U-API-20 | `user.created` picks the username from the first email, then the names, then `Unknown` | Pass |
| U-API-21 | Null names give the username `Unknown` | xfail B12 |
| U-API-22 | `user.deleted` calls the worker, other events are ignored, an empty payload is a 400 and a worker failure is a 500 | Pass |
| U-API-23 | urllib3 doesn't log request URLs, which can contain API keys | Pass |
| U-API-24 | Every Zappa stage logs at INFO with `debug` off, so request URLs, raw requests and tracebacks stay out of logs and 500 bodies. Zappa is being retired, so this needs an equivalent for the Docker deployment | Pass |
| U-API-25 | Every response carries a request ID that's readable cross-origin | Pass |
| U-API-26 | Each request logs one summary line, including unmatched routes as 404s | Pass |
| U-API-27 | Unhandled exceptions are logged and summarized | Pass |
| U-API-28 | Adding to a list checks ownership before writing anything: not owned is a 404 and a failed check is a 500, and neither reaches the catalog or the list | Pass |

### Authentication (U-AUTH)

| ID | Checks | Status |
|---|---|---|
| U-AUTH-1 | `SKIP_AUTH` returns `DEV_USER_ID`, or a default user | Pass |
| U-AUTH-2 | An empty `SKIP_AUTH` enforces auth, and so do `false` and `0` | Pass |
| U-AUTH-3 | A signed-in request returns the token's subject | Pass |
| U-AUTH-4 | Signed-out requests and unsigned payloads get a clear message | Pass |
| U-AUTH-5 | Clerk errors become a standard 401 | Pass |
| U-AUTH-6 | The decorator injects `user_id` and keeps the handler's name | Pass |
| U-AUTH-7 | Exceptions raised by the handler aren't reported as auth failures | Pass |
| U-AUTH-8 | Rejections log Clerk's reason, at a level that fits it (expired token is a warning, a config problem is an error) | Pass |
| U-AUTH-9 | A signed-in state without a subject is rejected | Pass |
| U-AUTH-10 | Clerk failures log the error type and location, not the message | Pass |
| U-AUTH-11 | `SKIP_AUTH` warns once, without logging the user ID | Pass |

### Webhook verification (U-HOOK)

| ID | Checks | Status |
|---|---|---|
| U-HOOK-1 | Each missing Svix header is named in the response | Pass |
| U-HOOK-2 | An unconfigured webhook secret is a server error | Pass |
| U-HOOK-3 | A signature from another secret, a tampered body and a stale timestamp are all rejected | Pass |
| U-HOOK-4 | A valid webhook reaches the handler with its body parsed | Pass |
| U-HOOK-5 | Handler errors return a generic 500 | Pass |

### Connection pool (U-BASE)

| ID | Checks | Status |
|---|---|---|
| U-BASE-1 | `local_db_config.json` takes precedence over secrets | Pass |
| U-BASE-2 | The configured port is cast to an int, and defaults to 3306 | Pass |
| U-BASE-3 | Secrets are used when there's no local config | Pass |
| U-BASE-4 | An incomplete local config raises and leaves the pool uninitialized | Pass |
| U-BASE-5 | A failed pool creation is retried on the next call | Pass |
| U-BASE-6 | The pool is only created once | Pass |
| U-BASE-7 | Media-type mappings are loaded, and the connection and cursor are released | Pass |
| U-BASE-8 | A failed mapping load is retried, without rebuilding the pool | Pass |
| U-BASE-9 | Worker subclasses share one pool | xfail B14 |
| U-BASE-10 | Pool exhaustion is logged and re-raised | Pass |
| U-BASE-11 | Other connection errors are logged and re-raised | Pass |
| U-BASE-12 | Both connection contexts close the connection on normal exit and when the body raises | Pass |
| U-BASE-13 | A slow connection acquire logs a warning, and a fast one doesn't | Pass |
| U-BASE-14 | Holding a connection a long time logs a warning, and a short hold doesn't | Pass |
| U-BASE-15 | The cursor context passes the `dictionary` flag, and closes the cursor before the connection even on an exception | Pass |
| U-BASE-16 | Non-database errors still close the connection | Pass |
| U-BASE-17 | Raw database messages aren't logged by either context | Pass (B13 fixed) |
| U-BASE-18 | `_error_log_fields` formats database errors, and errors without codes | Pass |
| U-BASE-19 | `_find_caller` reports the worker method that asked for the connection | Pass |
| U-BASE-20 | `_error_log_fields` names where an error was raised, not its message, keeping only the library frame that raised it | Pass |

### Catalog and collection (U-ITEM)

| ID | Checks | Status |
|---|---|---|
| U-ITEM-1 | `check_item` runs no query for unknown media types | Pass |
| U-ITEM-2 | `check_item` returns the item's ID, or `None` | Pass |
| U-ITEM-3 | `check_item` finds existing items on a cold pool | Pass |
| U-ITEM-4 | `get_item_by_id` and `get_item` return an `Item` or `None`, without fetching when it's missing | Pass |
| U-ITEM-5 | `add_item` returns an existing item without inserting | Pass |
| U-ITEM-6 | `add_item` rejects unknown media types | Pass |
| U-ITEM-7 to 13 | `add_item` writes the subtype row for each of the seven media types with the right parameters | Pass |
| U-ITEM-14 | `add_item` links creators and genres | Pass |
| U-ITEM-15 | `add_item` links platforms, ignores repeated platform names, saves IGDB platform IDs, and makes no platform queries without platforms | Pass |
| U-ITEM-16 | Album tracks are numbered from 1 in list order | Pass |
| U-ITEM-17 | Loops are skipped when the list fields are `None` | Pass |
| U-ITEM-18 | `add_item` commits exactly once | Pass |
| U-ITEM-19 | A failure at each insert step rolls back and doesn't commit | Pass |
| U-ITEM-20 | `add_item` releases its connection before re-fetching the new item | Pass |
| U-ITEM-21 | Repeated creator, genre and platform names are written once | Pass |
| U-ITEM-22 | Collection paging uses `LIMIT 26` and the right `OFFSET` | Pass |
| U-ITEM-23 | `next_page` is set only when there's another page | Pass |
| U-ITEM-24 | Collection read failures report the step that failed | Pass |
| U-ITEM-25 | Removing an item reports rows deleted, and rolls back on failure | Pass |
| U-ITEM-26 | Bulk add inserts all new items | Pass |
| U-ITEM-27 | Bulk add separates items already in the collection | Pass |
| U-ITEM-28 | Bulk add carries on past a failed item | Pass |
| U-ITEM-29 | When every item fails, bulk add opens no connection and reports failure | xfail B11 (reporting failure) |
| U-ITEM-30 | Bulk add collapses duplicates in one request | xfail B11 |
| U-ITEM-31 | Bulk add writes nothing when nothing is new | Pass |
| U-ITEM-32 | Bulk add with an unknown user keeps the earlier per-item results | Pass |
| U-ITEM-33 | Bulk remove binds every ID, and rolls back on failure | Pass |
| U-ITEM-34 | Add-to-collection stops when `add_item` fails | Pass |
| U-ITEM-35 | Add-to-collection skips an existing pair | Pass |
| U-ITEM-36 | Add-to-collection inserts a new pair | Pass |
| U-ITEM-37 | Add-to-collection failures report the step that failed | Pass |
| U-ITEM-38 | Non-database failures log where they happened | Pass |

### Lists (U-LIST)

| ID | Checks | Status |
|---|---|---|
| U-LIST-1 | `get_list` on a list the caller doesn't own is not found | Pass |
| U-LIST-2 | `get_list` paging and `next_page` | Pass |
| U-LIST-3 | `get_list_names` returns the rows | Pass |
| U-LIST-4 | `get_user_lists` groups rows by list and keeps their order | Pass |
| U-LIST-5 | `get_user_lists` handles empty lists | Pass |
| U-LIST-6 | Adding to a list the caller doesn't own is not found | Pass |
| U-LIST-7 | Adding an item already in the list is reported as already there | Pass |
| U-LIST-8 | Adding a new item inserts it | Pass |
| U-LIST-9 | `get_lists_containing_item` is scoped to the caller and the item | Pass |
| U-LIST-10 | Removing from a list checks ownership, then deletes and commits | Pass |
| U-LIST-11 | `create_list` returns the new ID | Pass |
| U-LIST-12 | `delete_list` checks ownership, and removes the list's items before the list | Pass |
| U-LIST-13 | Renaming a missing list is reported. Renaming to the current name still succeeds | Pass |
| U-LIST-14 | Renaming only updates the caller's list | Pass |
| U-LIST-15 | Every step of every method reports the step that failed, and steps that write roll back | Pass |
| U-LIST-16 | `confirm_list_ownership` finds the caller's list, and reports a missing or unowned list as not found | Pass |

### Users (U-USER)

| ID | Checks | Status |
|---|---|---|
| U-USER-1 | `create_user` skips existing users | Pass |
| U-USER-2 | `create_user` inserts new users | Pass |
| U-USER-3 | `create_user` reports database errors without logging the Clerk ID | Pass |
| U-USER-4 | `delete_user` tolerates unknown users | Pass |
| U-USER-5 | `delete_user` deletes in foreign-key order, then commits | Pass |
| U-USER-6 | `delete_user` doesn't commit a partial delete | Pass |
| U-USER-7 | Database errors are logged once | Pass |

### Row mapping and failure responses (U-ROW, U-EXC)

| ID | Checks | Status |
|---|---|---|
| U-ROW-1 to 7 | Each media type maps its own columns from `items_complete_view` | Pass |
| U-ROW-8 | Another type's columns don't leak in | Pass |
| U-ROW-9 | Null aggregates map to their empty values, and JSON creators and genres are parsed | Pass |
| U-ROW-10 | The ID is converted to a string | Pass |
| U-EXC-1 | Every worker builds the standard failure response | Pass |
| U-EXC-2 | The failure response works for an exception with no traceback | Pass |

### Search dispatch (U-SD)

| ID | Checks | Status |
|---|---|---|
| U-SD-1 | Each media type calls its own lookup | Pass |
| U-SD-2 | An unknown media type fails and lists the valid types | Pass |
| U-SD-3 | Page and options have defaults | Pass |
| U-SD-4 | A crashing lookup is logged and propagates | Pass |
| U-SD-5 | Search results are logged correctly for each outcome | Pass |
| U-SD-6 | Startup fetches an IGDB token and sets the headers | Pass |
| U-SD-7 | Bad IGDB credentials at startup don't raise, and mark the token as missing | Pass |
| U-SD-8 | An expired IGDB token is refreshed before searching | Pass |
| U-SD-9 | IGDB credentials are sent in the body, not the URL | Pass |

### Search lookups

| ID | Checks | Status |
|---|---|---|
| U-BOOK-1 | Open Library filters are ANDed into the query | Pass |
| U-BOOK-2 | Publish-year range filters | Pass |
| U-BOOK-3 | Unknown book options are ignored | Pass |
| U-BOOK-4 | Book fields are mapped | Pass |
| U-BOOK-5 | Missing book fields, including an edition without an ISBN, become empty strings | Pass |
| U-BOOK-6 | Invalid JSON reports the request context | Pass |
| U-MOV-1 | TMDB options are filtered | Pass |
| U-MOV-2 | Detail and credits are fetched for each result, keeping order | Pass |
| U-MOV-3 | Movie fields and directors are mapped | Pass |
| U-MOV-4 | A missing poster and release date use defaults | Pass |
| U-MOV-5 | A null poster gives no image | xfail B19b |
| U-MOV-6 | An empty release date gives no year | xfail B19c |
| U-MOV-7 | A failed detail call fails the search | Pass |
| U-MOV-8 | Connection errors are logged without the API key | Pass |
| U-VG-1 | The IGDB body has the search term, limit and offset | Pass |
| U-VG-2 | The title is escaped in the IGDB query | Pass |
| U-VG-3 | A known platform adds a `where` clause, and an unknown one is left out | Pass |
| U-VG-4 | Date filters become timestamps | Pass |
| U-VG-5 | An invalid date filter is skipped with a warning | Pass |
| U-VG-6 | IGDB fields are mapped, and missing optional fields use empty values | Pass |
| U-VG-7 | An IGDB error object fails the search, with the request body in the context | Pass |
| U-VG-8 | A missing release date gives no year | xfail B19f |
| U-BGG-1 | The BoardGameGeek search request, then the detail calls | Pass |
| U-BGG-2 | Board game fields are mapped | Pass |
| U-BGG-3 | No image gives `None`, and a game with a missing detail record is dropped | Pass |
| U-BGG-4 | No results, and malformed XML fails | Pass |
| U-BGG-5 | One malformed record is skipped | xfail B19i |
| U-BGG-6 | Different pages return different results | xfail B19h |
| U-RPG-1 | RPGs use RPGGeek and map fields | Pass |
| U-RPG-2 | RPG results have the same shape as other types | Pass (B19e: accepts either shape) |
| U-RPG-3 | One malformed record is skipped | xfail B19i |
| U-ANI-1 | Jikan options are filtered and the page forwarded, or `None` without options | Pass |
| U-ANI-2 | Anime fields are mapped, and no results | Pass |
| U-ANI-3 | A client error fails the search | Pass |
| U-ANI-4 | A null English title falls back to another title | xfail B19d |
| U-MUS-1 | Discogs search parameters and page | Pass |
| U-MUS-2 | The main release's artists are preferred, with a fallback to raw artist data | Pass |
| U-MUS-3 | Album fields are mapped, and absent attributes become `None` | Pass |
| U-MUS-4 | A failed master lookup is skipped | Pass |
| U-MUS-5 | A search error fails the search | Pass |
| U-MUS-6 | Search and master errors are logged without the token | Pass |
| U-PAGE-1 | When there are results, `next_page` advances, for every type | Pass |
| U-PAGE-2 | No results end paging, for every type | xfail B19g |
| U-PAGE-3 | A non-numeric page fails cleanly, for every type | Pass |

### Utilities (U-RES, U-PLAT, U-GIF, U-RED)

| ID | Checks | Status |
|---|---|---|
| U-RES-1 | `resolve_user_id` reads dict rows | Pass |
| U-RES-2 | `resolve_user_id` reads tuple rows | Pass |
| U-RES-3 | `resolve_user_id` raises when the user is missing | Pass |
| U-RES-4 | `resolve_user_id` binds the ID as a parameter | Pass |
| U-PLAT-1 | Platform aliases map to one IGDB ID | Pass |
| U-PLAT-2 | Platform lookup ignores case and whitespace | Pass |
| U-PLAT-3 | Unknown platforms return `None` | Pass |
| U-PLAT-4 | Supported platforms are sorted and unique | Pass |
| U-GIF-1 | `get_if_useful` returns truthy values | Pass |
| U-GIF-2 | `get_if_useful` defaults missing keys | Pass |
| U-GIF-3 | `get_if_useful` defaults falsy values | Pass |
| U-GIF-4 | `get_if_useful` follows key paths | Pass |
| U-GIF-5 | `get_if_useful` defaults when a step in the path is missing or falsy | Pass |
| U-RED-1 | `redact_secrets` hides credential query parameters | Pass |
| U-RED-2 | `redact_secrets` handles several parameters and quotes | Pass |
| U-RED-3 | `redact_secrets` leaves other text alone | Pass |
| U-RED-4 | `redact_secrets` accepts exceptions and `None` | Pass |

## Functional test cases

### Authentication (F-AUTH)

| ID | Checks | Status |
|---|---|---|
| F-AUTH-1 | A valid token passes real verification, and is scoped to its subject | Pass |
| F-AUTH-2 | A session cookie is accepted | Pass |
| F-AUTH-3 | Expired, not-yet-valid, wrong-key and garbage tokens are a 401 | Pass |
| F-AUTH-4 | A token for another party, or with no `azp`, is a 401 | Pass |
| F-AUTH-5 | No token is a 401 on every authenticated route (hand-kept list; see gap 6 in TESTING_GAPS.md) | Pass |
| F-AUTH-6 | One user's token can't read another user's data | Pass |
| F-AUTH-7 | The no-token message reads as an auth failure | Pass |
| F-AUTH-8 | A valid token with malformed JSON is a 400 | Pass |
| F-AUTH-9 | `SKIP_AUTH=false` still requires a token | Pass |

### Collection (F-COL)

| ID | Checks | Status |
|---|---|---|
| F-COL-1 to 7 | Every field survives a round trip, for each media type | Pass |
| F-COL-8 | Adding twice is idempotent | Pass |
| F-COL-9 | Two users share one catalog row | Pass |
| F-COL-10 | Collections are isolated between users | Pass |
| F-COL-11 | Delete removes only the caller's pairing | Pass |
| F-COL-12 | Deleting an item you don't have changes nothing | Pass |
| F-COL-13 | Pagination across the page boundary. Exactly one full page has no `next_page` | Pass |
| F-COL-14 | Bulk add sorts items into added, already-existed and failed | Pass |
| F-COL-15 | Bulk delete removes only the caller's listed items | Pass |
| F-COL-16 | Bulk add with the same item twice | xfail B11 |
| F-COL-17 | Shared creators and genres get one row | Pass |
| F-COL-18 | Shared platforms get one row, IGDB platform IDs round-trip, and a later save fills in a missing IGDB ID | Pass |
| F-COL-19 | A repeated platform, creator or genre in one item is stored once | Pass |
| F-COL-20 | Album tracks come back in track order | Pass |
| F-COL-21 | A failure partway through a write leaves no rows, and a retry succeeds. An overlong genre is a 400 before anything is written | xfail B17 (overlong genre only) |
| F-COL-22 | Unicode titles and creators round-trip | Pass |
| F-COL-23 | SQL in a title is stored literally | Pass |
| F-COL-24 | A 5000-character summary is accepted | xfail B17 |
| F-COL-25 | A token with no `users` row is a 404, when adding and when reading | xfail B18 |
| F-COL-26 | A database failure doesn't leak a traceback | Pass |
| F-COL-27 | A non-numeric `release_year` is a 400 | xfail B23 |
| F-COL-28 | An unknown `media_type` is a 400 | xfail B24 |

### Lists (F-LST)

| ID | Checks | Status |
|---|---|---|
| F-LST-1 | A created list appears in every list view | Pass |
| F-LST-2 | An added item is visible from both the list and the item | Pass |
| F-LST-3 | Adding to a list twice is idempotent | Pass |
| F-LST-4 | List items are newest first | Pass |
| F-LST-5 | List pagination | Pass |
| F-LST-6 | List previews are capped at the ten newest | Pass |
| F-LST-7 | A rename persists | Pass |
| F-LST-8 | Removing from a list keeps the catalog row and the collection pairing | Pass |
| F-LST-9 | Deleting a list keeps its items and the user's other lists | Pass |
| F-LST-10 | An item in two lists returns both, sorted by name | Pass |
| F-LST-11 | Removing from the collection leaves lists alone | Pass |
| F-LST-12 | Other users can't touch a list | Pass |
| F-LST-13 | "Lists containing this item" shows only the caller's lists | Pass |
| F-LST-14 | Renaming someone else's list, or a missing one, is a 404 and changes nothing | Pass |
| F-LST-15 | Adding to a missing list is a 404 and creates nothing | Pass |
| F-LST-16 | A list name at the 64-character limit is accepted | Pass |
| F-LST-17 | Too-long, empty and blank list names are a 400 | xfail B17 |
| F-LST-18 | Page 0 is a 400, on the collection and on a list | xfail B10 |
| F-LST-19 | Adding to someone else's list is a 404 and creates nothing | Pass |

### Webhooks (F-WH)

| ID | Checks | Status |
|---|---|---|
| F-WH-1 | A created user can use the API immediately | Pass |
| F-WH-2 | Redelivering a webhook is idempotent | Pass |
| F-WH-3 | Forged webhooks (bad signature, stale, tampered) are rejected with no database changes | Pass |
| F-WH-4 | Other event types change nothing | Pass |
| F-WH-5 | Deleting a user removes their data and keeps the catalog | Pass |
| F-WH-6 | Deleting a user leaves other users untouched | Pass |
| F-WH-7 | Deleting twice succeeds both times | Pass |
| F-WH-8 | A re-created user starts empty | Pass |
| F-WH-9 | Null names give the username `Unknown` | xfail B12 |
| F-WH-10 | A created event without an ID fails without leaking a traceback or writing a row | Pass |

### Search (F-SRCH)

| ID | Checks | Status |
|---|---|---|
| F-SRCH-1 to 7 | Each source's recorded reply becomes normalized items, and goes to the right upstream URL | Pass |
| F-SRCH-3 | IGDB requests carry the token | Pass |
| F-SRCH-7 | Album search keeps the year and notes | xfail B22 |
| F-SRCH-8 | Filters reach the upstream (book, movie, anime, album, and the video game platform) | Pass |
| F-SRCH-9 | An upstream non-JSON error page is a 500, for every type | Pass |
| F-SRCH-10 | An upstream connection error is a 500, for every type | Pass |
| F-SRCH-11 | No results is a 200 with empty `data` | Pass |
| F-SRCH-12 to 18 | Search results can be added to the collection as they are, for every type | Pass |
| F-SRCH-19 | A board game with a long description can be added | xfail B17 |
| F-SRCH-20 | A movie with an empty release date can be added | xfail B19c |

### Resilience (F-RES)

| ID | Checks | Status |
|---|---|---|
| F-RES-1 | Failing requests don't leak connections: failures on the first write, partway through, in the second transaction, and on a read | Pass |
| F-RES-2 | Pool exhaustion fails fast with a 500 and recovers | Pass |
| F-RES-3 | An unreachable database fails cleanly and recovers | Pass |
| F-RES-4 | After a cold start, re-adding an existing item is reported as already existing | Pass |
| F-RES-5 | A Twitch outage at startup only affects video game search | Pass |
| F-RES-6 | Logs contain no Clerk IDs, emails or list names, across a user's lifecycle including failures | Pass |

### Schema and end to end (F-DB, F-E2E)

| ID | Checks | Status |
|---|---|---|
| F-DB-1 | The schema loads, with the seeded media types and the view | Pass |
| F-DB-2 | The truncate guard refuses any database but `collection_test`, and accepts it | Pass |
| F-E2E-1 | A user's whole lifecycle: created by webhook, searches for a book, adds it to the collection and a list, tidies up, and is deleted | Pass |

## Keeping this file current

**Adding a test case:** give it the next free ID in its area, put the ID in a comment on the `def` line, and add a row to the area's table here.

**Finding a bug:** take the next free bug ID (B26 at the time of writing). Write a test for the correct behaviour, marked `@pytest.mark.xfail(reason="B#: <what's wrong>")`. Add the bug to [Open](#open), and set the test's status to xfail.

**Fixing a bug:** the xfail becomes an `XPASS(strict)` failure. Remove the marker, move the bug from **Open** to **Fixed**, and set the test's status back to Pass.

**Checking this file against the code:** `python -m pytest -rx` lists every xfail with its reason. Each bug ID it shows should be under **Open**, and every bug under **Open** should show up there except B19e.
