# Plan — NB03 corrected-pair execution

Spec: `docs/specs/nb03-remediation.md`, section "Re-run" and the open
decision on how much to re-run. Code: PR #21, merged as `6bb0951`, tag
`nb02-v1.3.0`. Previous plan: `docs/plans/nb03-remediation.md`, "After the
merge".

**Status: steps 1–4 done (2026-12-12); run `run-5f158621…` saved; next step 5.** Branch `execution/nb03-corrected-pair`, from
`6bb0951`.

## Why the 2026-12-10 draft cannot be published as is

The local draft
`data/sweeps/nb03/corrected-pair/thesis_2026-10-30-7e803506d994/58910a6f02aa50aa/verified-run-dc275405e2004c69ae68ee4416d7b0c9.parquet`
has these problems (checked 2026-12-12):

- **It came from earlier code.** Its sweeps ran from 13:10 to 15:49 on
  2026-12-10. The next day, these were still edited:
  - `harness.py`, `metrics.py` and `exceptions.py` (reference selection,
    missing baselines);
  - `forecaster.py`, `sweep.py` and `baselines.py`;
  - `models.py`, the `nb02-v1.3.0` bump. That is why the draft says
    `nb02-v1.2.0`.
- **No commit reproduces its source hash** (`58910a6f…`). Tried: the
  working tree, a clean checkout of `13aeb26`, and the pre-release version
  files with every line-ending variant.
- **The hash is fragile by design.** It reads working-tree bytes:
  - line endings change them;
  - `src/app/__init__.py` and `uv.lock` change on every `chore(release)`.

The 2026-12-11 edits should not change any forecast: R4 only voids cases
that A9 showed never occur. But that is an expectation, not evidence. Step 3
turns it into evidence or refutes it.

## Before starting

- `git pull` master first if CI has added a `chore(release)` commit.
- The author runs the notebook cells; the agent writes code and docs.
- Commits that touch notebooks use `SKIP=pre-commit-update,nbstripout`.
  Outputs are expected to change only in the cells this plan re-runs.

## Steps

### 1. Provenance from the commit, not from file bytes (TDD)

**Tests** in `tests/data/test_provenance.py`. Each one builds a throwaway
repository in `tmp_path` with `git init` and one commit:
- `test_a_clean_checkout_has_no_uncommitted_source`: returns an empty
  list.
- `test_an_edited_module_is_reported_as_uncommitted`: edit one `.py` under
  `src/app/` and expect its path. Red: the function does not exist yet;
  give it a stub returning `[]` first, so the test fails on the
  assertion.
- `test_notebooks_and_docs_do_not_count_as_uncommitted_source`: a changed
  `.ipynb` or `.md` is ignored. Running a notebook rewrites its outputs,
  and docs are not code.
- `test_an_edited_lockfile_is_reported_as_uncommitted`: `uv.lock` counts.

**Code:**
- `app/data/provenance.py` gets
  `uncommitted_source(repository) -> list[str]`. It asks git, through
  GitPython, for `git status --porcelain --untracked-files=all -- src/app
  uv.lock`, and keeps the `.py` files and `uv.lock`.
  - GitPython, not `subprocess`: no `nosec` or lint suppressions (decided
    with the author). It was already installed through wandb.
  - It is now a direct dependency (`uv add gitpython`) and is listed in
    the pylint and mypy pre-commit hooks.
- Export it from `app/data/__init__.py`.
- `playground/nb03_selective.py`:
  - delete `_working_source_hash`;
  - `_check_inputs` asserts `uncommitted_source(...) == []`;
  - the checkpoint folder is keyed by the commit's first 12 characters;
  - the draft keeps `git_commit` and loses `base_git_commit` and
    `source_sha256`.
- **The commit, then the author runs.** Records cite the commit they ran
  at, so this commit must be in place before step 2.

### 2. One corrected sweep at the committed code (the author)

- Restart the kernel.
- Run cell 0 (60 panels), then A (preflight), B (smoke test) and C
  (sweep 1).
- About 1.5 h, measured on 2026-12-10 (13:10 to 14:36 for sweep 1).
- Do not run D yet.

### 3. Compare sweep 1 with the 2026-12-10 draft

**Code:** a `CorrectedPair` method that compares the two record sets:
- align them on the evaluation keys;
- compare every prediction and interval column with `check_exact=True`;
- ignore the provenance columns (`run_id`, `git_commit`,
  `harness_version`) and the draft's `base_git_commit` and
  `source_sha256`;
- return the count of differing rows per model and target.

Add a short cell after C to run it.

**Outcome:**
- **Identical everywhere:** the 2026-12-10 sweep becomes NB03's A4 repeat
  run. Record "two runs, identical" in this plan with both dates. Skip D.
- **Any difference:**
  - stop and report which models, targets and keys differ;
  - one of the 2026-12-11 edits changed forecasts. Find which before
    going further;
  - then run D, a second sweep at this commit, for A4.

**Result (2026-12-12): two runs, identical.**
- The runs:
  - 2026-12-10, 13:10 to 14:36, folder `58910a6f02aa50aa/sweep-1`;
  - 2026-12-12, 14:00 to 14:59, at `ec02062`, folder `ec02062680be/sweep-1`.
- Compared their checkpoints instead of adding a method. Each holds the
  `Evaluation`s the records are built from, so no kernel was needed.
- 8 pieces, 24 evaluations each. Task, protocol and history matched.
- In `scored` and `intervals`, 0 of 734,208 rows differ, with exact
  equality (NaN equal to NaN).
- So the 2026-12-11 edits changed no forecast, and the 2026-12-10 sweep is
  NB03's A4 repeat run. No second sweep was run.

### 4. Save the corrected run

- Append sweep 1's records to the results store under a new run ID,
  stamped `nb02-v1.3.0` and the commit.
- The original NB03 run (`run-d1f95425…`) stays untouched: it is the
  source for the other four models.
- Save the pair's final fits once in the model store. Use artifact names
  that cannot overwrite the original NB03 files.

**How (2026-12-12):** cell D now does the save, a notebook-only change.
- Why not in `nb03_selective.py`: a `.py` edit trips `_check_inputs`, and
  a new commit moves the checkpoint folder. Either one means cell C sweeps
  again for an hour.
- Records from cell C, with run ID and commit `ec02062`.
- Final fits under `models/trained/nb03-corrected/`, at the same orders as
  the sweep (`nb03/` stays untouched).
- `preflight()` runs first: HEAD is still `ec02062` and the inputs are
  unchanged.
- The append comes last. The store refuses a run ID it already has, so a
  failed cell can run again.
- After the save, delete `save_verified` from `nb03_selective.py`: D no
  longer calls it.

**Result (2026-12-12):**
- Run `run-5f15862118424c99b7cf0d52e292e6ca`, stamped `nb02-v1.3.0` and
  `ec02062`.
- 550,656 records, 275,328 per model.
- They equal the 2026-12-10 draft exactly, on every key and value column.
- 32 final fits in `models/trained/nb03-corrected/`.
- The newest file in the original partition `run-d1f95425…` is still from
  2026-12-08: nothing was written there. `save_verified` is deleted.

### 5. Rebuild the affected reports

NB03's reporting cells take pinned sources instead of the in-memory full
run:
- the corrected pair, by the new run ID;
- ETS, Theta, AutoARIMA and R5's SARIMAX, by the original run ID;
- the baselines, from NB02.

Stop on a missing source or a duplicate evaluation key. Refresh:
- missing predictions per model, target, protocol and H (NB03 A2);
- the exit table with the N8 pair beside R5's SARIMAX, and the N8
  comparison (the regressors' contribution);
- minimum viable H (R7);
- iterated error growth (N5);
- **NB03 R8's revenue verdict against seasonal naive with growth**
  (0.0574), missing since the review.

Where a quantity cannot be rebuilt from records alone (for example MASE,
without its per-row scale), keep the published table and say so in the
cell.

### 6. W&B (with the author's approval)

- Corrected runs are logged as new runs, apart from the originals, with
  names that mark them corrected.
- Never overwrite the original runs.

### 7. Docs

- **NB03 spec R1:** the N8 pair carries `nb02-v1.3.0` and the new run ID.
  The other four models keep `nb02-v1.1.0` and the original run ID.
- **NB03 spec N8:** the corrected test-row results beside the old
  calibration table, which keeps its "measured before R1 and R2" note.
- **`docs/notes/nb03-results-and-model-comparison.md`:** the N8 numbers
  and their conclusion, if it changes.
- **`docs/specs/nb03-remediation.md`:** close the open decision. Only the
  pair's run was replaced, and step 3 decided whether D was needed.
- This plan: the outcome of each step, with numbers.

### 8. Verification and handover

- `uv run poe check` is green.
- Only the cells re-run in steps 2, 3 and 5 changed outputs (nbformat,
  against `6bb0951`).
- The original run's partition is byte-identical: no write under
  `run_id=run-d1f95425…`.
- **Stop.** Summarise and ask for commit approval. Then, separately, ask
  about pushing, the PR and the W&B publication.
