# W6b review: project rules (RULE)

I ran `tests/public_api -q` and got 228 passed, 0 failed. I checked against CLAUDE.md, CODE_REVIEW_CHECKLIST (8 sections) and TESTING_RULES.

## High
None.

## Medium
- **RULE-1** `sim_bench/public_api/uploads.py:726-740`. A re-run writes in three separate transactions: the upload row, then `RunRecords.create`, then `completed_at`. If the last write fails, the job is queued but never counted in quota or spend, and the cleanup in `except` does not cover it. The quota check (`:722`) is also not atomic with the insert. `complete()` has the same race, so the pattern is consistent, but nothing tests it. Fix: set `completed_at=now` on the row when it is inserted (`:727`), so the compensating delete covers every later failure. Add a test where `RunRecords.create` raises and check that the upload row is gone.
- **RULE-2** `sim_bench/public_api/schemas.py:209-217`. `RenameIn.name: str` and `MergeIn.others: List[str]` have no size bounds. A body of several MB, or a huge `IN (...)` list, reaches the DB query (`album_repo.py:300`) before any check runs. Fix: use `name: str = Field(max_length=...)` and `others: List[str] = Field(min_length=1, max_length=...)`. Take the limit from a new `configs/public.yaml` key (for example `max_merge`), not a literal.
- **RULE-3** The magic-number rule. `MAX_NAME = 80` (`album_repo.py:211`) is a user-facing limit hard-coded in code, and W6b now exposes it through a public route. The `64`/`32` in `MergeIn`/`RerunIn` (`schemas.py:216,222`) repeat the `String(64)` column width. Fix: move `MAX_NAME` to `Limits` (`configs/public.yaml`). Derive the schema widths from `Person.person_id.type.length` / `Job.pipeline.type.length`, or name them as constants next to the models.

## Low
- **RULE-4** Missing type hints. `uploads.py:689` `_run(self, inputs)` should be `inputs: "RunInputs"`. `_default_spec()` and `_spec_for(pipeline: str)` (`uploads.py:775-782`) have no return type (`-> "RunSpec"`).
- **RULE-5** `tests/public_api/test_people.py:37` sets the private `world.repo._clock`, although `PublicAlbumRepo(clock=...)` was added for this. Fix: build the repo with `clock=lambda: NOW` in `make_world`, or pass it through.
- **RULE-6** `test_people.py:169-182` (`ut_OneTransaction`) only makes `_log` raise before `s.add`. It never tests a failure while the `user_edits` row itself is flushed or committed. Fix: also make `UserEdit` fail at commit (for example, patch `s.commit` to raise after `add`). Then assert that the rename and merge rows are unchanged.
- **RULE-7** The wording file. `rerun.originals_gone` ("...Please upload them again.", `configs/wording/en.yaml:63`) is fine here, but decision 19 just removed that phrase from `errors.upload`. Record in updates.md that the team chose to keep it here.
- **RULE-8** `uploads.py:710-712` reads `Job`, `Upload` and the first `Upload` in three queries (`get` x2). It works, but those queries are not counted in `ut_QueryCounts` (`test_isolation.py:70`). Fix: add a `rerun` entry with a limit, as `rename` has.

## Passed
- Imports are full, logging is used (no `print`), and no secrets are in the diff.
- `rerun_days` and `rerun_styles` are in `configs/public.yaml`, and `Limits` checks them (`rerun_days <= retention_days`).
- Every refusal text is in `en.yaml`, the KEYS mapping (`wording.py:39-40`) covers them, and the no-text-in-code scan includes them.
- Each edit and its `user_edits` row are in one session and one commit (`album_repo.py:324-390`). The merge rollback is tested with a real `UPDATE`.
- Migration: all three new columns are nullable and added by `_add_missing_columns`. `ut_Migration` drops them from a SQLite DB and reads back a NULL `not_a_person` row. Neon is deferred to T6.7c.
- Tests use `load_limits()`/`load_wording()`, with `replace(...)` only for the spend-cap case. The classes are `ut_*`.
- `docs/architecture/{classes,data_flow,db_schemas}.html` list the 3 columns, 4 routes, new methods and schemas.
- CHANGES_LOG has a [FEATURE] entry. tasks.md has T6.5-T6.7b plus follow-ups T6.7c and T7.1. updates.md has a claim-to-evidence table and full-suite counts.
