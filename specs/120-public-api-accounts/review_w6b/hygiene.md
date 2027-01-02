# W6b review: hygiene and tests (2026-12-27)
Run: `pytest tests/public_api tests/serving tests/control -q` -> **526 passed** (4m38s). Coverage: album_repo.py 99% (miss 363), uploads.py 97% (miss 95, 285-288, 299). No SQL injection: every query is SQLAlchemy-bound; the only f-string SQL is the sqlite migration test.

## High
None.

## Medium
- M1 race, merge: `album_repo.py:407` `_editable` reads people without row locks. Concurrent `merge A->B` and `merge B->A` can both commit on Postgres READ COMMITTED: both people deleted, faces left pointing at clusters with no person. Fix: `.with_for_update()` on the Person rows in the edit path (reads keep the lock-free query); add a two-session test.
- M2 race and double submit, rerun: `uploads.py:249-292` checks quota and spend (`:273-274`), then inserts. Two fast POSTs (double click) make two albums and can both pass the last quota slot. Fix: an idempotency key or a "same job + style in the last N s" refusal, and re-check quota with `exclude=new_id` after insert (as `complete()` does).
- M3 uncounted job on crash: `uploads.py:277` inserts the Upload with `completed_at=None`; it is set only at `:290` after the job exists. A crash between leaves a queued job that quota and spend never count. Fix: insert with `completed_at=now` (the `except` at 285-288 already deletes it on failure).
- M4 untested failure path: `uploads.py:285-288` (run creation fails -> upload row deleted) has no test. Fix: a test with a `style_spec` that raises, assert `count(Upload)` and `count(Job)` unchanged.
- M5 retention race (forward): a re-run queued at day 6.99 is staged after the W6 originals sweep (not yet written) -> every file "not in the upload", album fails with `no_photo`. Fix: the sweep must skip uploads referenced by `originals_of` of a non-terminal job; note it in tasks.md for W6c.
- M6 query counts not enforced for the new edits: `test_isolation.py:70` covers rename only (and was changed to "Leon" because renaming to the same name issues no UPDATE). Merge (find + select faces + update + N deletes + log) and not-a-person have no count test; each edit route then does a people read. Fix: add `merge` and `not_a_person` rows with explicit limits.

## Low
- L1 input size: `schemas.py:211` `RenameIn.name` and `:217` `MergeIn.others` have no `max_length` / item limit; a huge list becomes a huge `IN (...)`. Fix: `Field(max_length=4*MAX_NAME)` and `List[constr(max_length=64)]` with `max_length=100`.
- L2 names: `album_repo.py:429` accepts a name of only zero-width / control / bidi-override chars (`"​"`, `"‮"`), shown blank or reversed. Fix: strip `unicodedata.category` Cc/Cf before the empty check.
- L3 missing edge tests (test_people.py): exactly 80 chars accepted; unicode name (`"José 李 🙂"`) round-trips; rename to the same name (still logs a row with `previous == label`: decide if that is wanted); marking every group not-a-person -> `[]` (covers line 363); merge with a not-a-person group over HTTP (404, not 422: confirm intended); failed album for merge/not-a-person (only rename checked, `ut_NotReady`).
- L4 missing edge tests (test_rerun.py): photo quota exactly at limit for a re-run (only album count tested); one of several originals gone (only whole prefix deleted); upload with `completed_at None` (line 299).
- L5 weak test: `test_people.py` `test_patch_is_allowed_from_the_website` asserts the constant, not a CORS preflight; it passes if the middleware ignores `CORS_METHODS`. Fix: send `OPTIONS` with `Access-Control-Request-Method: PATCH`, assert the allow header.
- L6 duplication: `_now()` now defined 5 times (`accounts.py:28`, `album_repo.py:90`, `app.py:59`, `limits.py:125`, `uploads.py:94`); object key `f"{id}/{f['key']}"` built 4 times (`uploads.py:193,212,215,305`). Fix: one `utc_now()` and one `object_key(upload_id, f)` helper.
- L7 long function: `rerun` is ~45 lines mixing lookup, checks, writes, rollback. Fix: split `_rerun_source()` (lookup + 404/409/410/422) from the write part. `merge_people` (~35 lines) is borderline.
- L8 hard-coded: `schemas.py` `max_length=64` / `32` magic numbers (tie to column widths); `"rerun:"` source prefix inline; `rerun_styles` default duplicated in `limits.py:74` and `public.yaml`. `UploadRefused(..., 409/410/422)` puts HTTP codes in the service layer (existing pattern).
- L9 UX: a re-run reuses the album name (`uploads.py` `_album_name_of`), so the list shows two albums with one name, told apart only by `style`.
