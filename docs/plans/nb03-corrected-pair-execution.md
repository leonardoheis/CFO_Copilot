# Plan — NB03 corrected-pair execution

Spec: `docs/specs/nb03-remediation.md`, section "Re-run" and the open
decision on how much to re-run. Code: PR #21, merged as `6bb0951`, tag
`nb02-v1.3.0`. Previous plan: `docs/plans/nb03-remediation.md`, "After the
merge".

**Status: done (2026-12-14); waiting for the PR.** Branch `execution/nb03-corrected-pair`, from `6bb0951`.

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

**How (2026-12-12):** the tables read each run's checkpoints, not records,
so every quantity is rebuilt, MASE included. Commit `72c5d46`.
- Cell 9 names the original run's sweep folder, so cell 11 loads and fits
  nothing.
- `pinned_pieces` swaps in the corrected pair. Every piece must rebuild its
  source's stored records exactly: `run-5f158621…`, `run-d1f95425…`, or
  NB02's seasonal naive. All 28 pass.
- Cells 22 and 23 refuse to store records or save fits from pinned
  checkpoints.

**Result (2026-12-12):**

Exit table, Protocol A, h = 1 (MAE; ✓ = beats seasonal naive):

| Target | Univariate-order SARIMAX | Frozen-order ARIMA | Change from the original run |
|---|---|---|---|
| Revenue | 0.0611 ✓ | 0.0602 ✓ | +0.0014 / +0.0015 |
| Operating income | 0.0136 ✓ | 0.0134 ✓ | +0.0001 / +0.0001 |
| EBITDA | **0.0772 ✗** | 0.0131 ✓ | **+0.0636** / 0.0000 |
| Free cash flow | 0.0198 | 0.0197 | −0.0002 / +0.0001 |

- **N8, what the regressors add** (univariate SARIMAX against frozen
  ARIMA): never significant. p one-sided 0.71, 0.69, 0.84, 0.59.
- **R8, revenue against seasonal naive with growth:** SARIMAX 0.0812
  against 0.0574 (+41.5 %), DM +7.87, p one-sided 1.0. SARIMAX loses.
- **R7, minimum viable history:** unchanged.
- **N5:** the free cash flow h = 2 spike of univariate SARIMAX (10.2×) is
  gone. EBITDA's TSLA spike at h = 3 stays, with MAE 0.0632 against 0.0630.
- **EBITDA h = 1 is one failed fit, reported as is (decided with the
  author).**
  - BMY, origin 2024-03-31: forecast −60.48 against an actual of 0.11 on
    the error scale. Without this row the MAE is 0.0136, as before.
  - The corrected search picks AR(3)×SAR(1) for BMY, where the original
    picked AR(1)×SAR(1).
  - With the three regressors, maximum likelihood ends at ar1 = −1,
    ar2 = ar3 = sar1 = 1, with σ² = 1.1 × 10¹³. A normal fit here has
    σ² ≈ 2 × 10⁵.
  - The forecast is −2,753,829 USD m. The actual is 5,180.
  - The same order without regressors forecasts 4,065. The original order
    with regressors forecasts 3,852.
  - The data is normal: EBITDA was 4,067 then 5,180. The fit is the
    failure: spec N7's non-stationary estimate, which statsforecast
    accepts.

### 6. W&B (with the author's approval)

- Corrected runs are logged as new runs, apart from the originals, with
  names that mark them corrected.
- Never overwrite the original runs.

**How (2026-12-14):** a new cell at the end of section 3 calls
`log_corrected_runs`.
- It logs one run per target and protocol, in the groups
  `nb03-statistical-corrected-{target}-{A|B}`. The originals are in
  `nb03-statistical-…`.
- Each run gets section 2's tables and figures, built with the corrected
  pair.
- Protocol A runs add:
  - the exit table;
  - that target's 8 corrected final fits, as `model_…_corrected`
    artifacts, 32 in all. These names leave the original artifacts'
    `latest` alias where it is;
  - for revenue only, R8 against seasonal naive with growth.
- Protocol B runs add minimum viable history.
- `harness_version` names all three harnesses behind the tables, read
  from the stored runs rather than typed in code: `nb02-v1.3.0 (N8 pair);
  nb02-v1.1.0 (other NB03 models); nb02-v0.1.0 (baselines)`. The settings
  default only says what the next run will use.
- To stay under pylint's 600-line limit for the notebook, cell D's body
  moved, unchanged, into `CorrectedPair.save`.

**Result (2026-12-14):** published with the author's approval, from
`c784771`; outputs saved in `089cf8c`.
- 8 runs, `nb03-statistical-corrected-{target}-{A|B}-20261214T…`, all
  synced. W&B could not save the notebook's code history (no `nbformat`);
  the tables, figures and artifacts are complete.
- The re-run cells' tables equal the previous commit's. Only the
  provenance banner, timings and the W&B log changed.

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

**Result (2026-12-14):**
- NB03 spec R1 is amended with both runs and harness versions.
- NB03 spec N8 gains the corrected test-row table and the BMY note. The
  calibration table keeps its note.
- The results note keeps the original run's sections and adds section 10,
  the corrected pair. Its conclusions change in two places:
  - at h = 4 the regressors are significantly worse on two targets, not
    three (operating income p = 0.034, EBITDA 0.024);
  - the univariate SARIMAX no longer beats seasonal naive on EBITDA at
    h = 1, because of BMY's failed fit.
- Section 5.4 of the note adds R8's revenue verdict against seasonal naive
  with growth, and 5.8 adds the corrected W&B runs.
- The remediation spec records the decision and both tags (`d054a78`,
  `6bb0951`).

### 8. Verification and handover

- `uv run poe check` is green.
- Only the cells re-run in steps 2, 3 and 5 changed outputs (nbformat,
  against `6bb0951`).
- The original run's partition is byte-identical: no write under
  `run_id=run-d1f95425…`.
- **Stop.** Summarise and ask for commit approval. Then, separately, ask
  about pushing, the PR and the W&B publication.

**Result (2026-12-14), at `541aae0`:**
- `uv run poe check`: 924 passed, 1 xfailed.
- Notebook against `6bb0951`, by cell ID: no cell removed. Outputs
  changed only in cells re-run by this plan:
  - setup and cells A to D (steps 2 and 4);
  - `SMOKE = False` through N5 (step 5);
  - the W&B cell (step 6).
- Visible changes are in cells C and D, the provenance banner, the exit
  table and N5. Minimum viable H is unchanged. Elsewhere only execution
  counts and timings changed. The two "Pinned" guard cells changed source
  only.
- `data/results`: the only change is the new run's two files. The
  original run's partition has no change in git and no file newer than
  2026-12-08.
- NB02's notebook and records are unchanged.
