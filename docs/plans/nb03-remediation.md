# Plan — NB03 remediation

Spec: `docs/specs/nb03-remediation.md` (2026-12-10). Parent: NB03 spec and
plan.

**Status: not started.** Branch `review/post-nb03`, from `d054a78`.

## Before starting

- **This branch produces no records.**
  - No notebook is executed.
  - Cells whose code calls a changed interface are edited in source only,
    and their outputs are kept (spec A8).
  - The execution step after the merge runs them.
- Notebook `03a` is a frozen record and is not edited.
- Each step: a failing test first, then the code, then `uv run poe check`.
  Steps 1 to 6 are independent; 7 to 9 close the branch.

## Steps

### 1. The N8 pair is refit on one window (spec R1)

**Tests**, in `tests/services/statistical/test_forecaster.py`:
- `test_the_univariate_pair_refits_on_the_same_quarters`:
  - setup: one company under full history, h = 1 to 4;
  - spy on the refits' fitted series, as the existing spy near line 299
    does;
  - check: SARIMAX on the univariate order and the frozen-order ARIMA
    receive series of the same length and index.
  - Red today: the ARIMA has h more quarters.
- `test_the_univariate_pair_final_fits_share_one_window`: the same check
  for the model store's final fits. Red today: one more quarter at h = 1.

**Code**, in `forecaster.py`, `_refit_window`:
- Every frozen-order model takes `regression_window`.
- A model whose refits read no regressors keeps the window and drops the
  columns: `regressors[[]]`. statsforecast already fits a zero-column X as
  no regressors (forecaster.py:60).
- The future regressors at predict time follow the kept columns, as today.

### 2. The univariate order is searched on R5's window (spec R2)

**Test**, in `tests/services/statistical/test_sarimax.py`:
- `test_the_univariate_search_sees_r5s_quarters`: spy on both searches'
  fitted series at one selection origin; they have the same index.
- Red today: the univariate search has one more quarter.

**Code**, in `sarimax.py`, `_search_alone`: take the series from
`regression_window(..., horizon=1)`, as `_search_with_regressors` does, and
fit it without the regressors. The two searches then differ only by `X`.
Leave merging them out of scope (spec, out of scope).

### 3. A missing baseline prediction voids the comparison (spec R4)

**Tests:**
- In `test_metrics.py`, `test_a_missing_baseline_prediction_voids_the_test`:
  - setup: the same frame as the model-side test, with the NaN in
    `baseline_scaled`;
  - check: the statistic and p-value are NaN.
  - Red today: the test is computed on fewer rows.
- In `test_comparison.py`,
  `test_a_missing_baseline_prediction_is_counted_and_voids_the_comparison`:
  - setup: one baseline row missing;
  - check: `against_mae`, `change` and both p-values are NaN, `beats` is
    False, and the missing row is counted in a new field, `against_missing`.
  - Red today: a finite MAE.

**Code:**
- `metrics.py`, `diebold_mariano`: void the test when either side's errors
  have a NaN, not only the model's.
- `comparison.py`:
  - `against_mae` is NaN when any baseline row is missing;
  - add `against_missing` to `ErrorComparison`.

**Check (spec A9)**, a one-off `uv run python -` against the committed
results store:
- count the missing `y_hat` of seasonal naive's Protocol A records, per
  target and h;
- the count must be 0, so no existing comparison changes;
- record the number in this plan.
- If it is not 0, stop and report it: R4 would change NB03's exit table.

### 4. The harness refuses a dataset of another horizon (spec R6)

**Tests**, in `test_harness.py`:
- `test_a_dataset_of_another_horizon_is_refused`, parametrised over
  Protocol A (`evaluate`) and Protocol B (`evaluate_new_companies`):
  - setup: an h = 2 dataset with an h = 1 task;
  - check: it raises `DatasetHorizonMismatchError`, naming both horizons.
  - Define the exception as an empty class first, so the test fails on
    "DID NOT RAISE", not on the import.

**Code**, in `harness.py`:
- both entry points check that every row's `target_date` is
  `origin_date + QuarterEnd(task.horizon)`;
- the exception lives with the harness's other errors and is exported.

### 5. One function from a task to a forecaster (spec R5)

**Tests:**
- In `test_sweep.py`, `test_a_forecaster_with_only_fit_and_predict_is_swept`:
  - setup: a test class implementing only `fit` and `predict`, swept through
    `lambda task: Fake(task)`;
  - check: it yields both protocols at each horizon, and every forecaster
    it built received its horizon's task.
  - Red today: the sweep calls `for_task` on the function. This is a
    runtime `AttributeError` at the seam, not an import error. It is the
    missing behaviour, so the test stands.
- In `test_baselines.py`,
  `test_targets_are_computed_once_per_task_and_history_across_folds`:
  - setup: two forecasters built with one shared `targets` cache;
  - check: `baseline_levels` is called once per (task, history).
  - This replaces the cache sharing `for_fold`'s shallow copy gave. It
    keeps Protocol B from recomputing every panel for each of its folds.
  - Red: the cache parameter does not exist yet. Add it defaulting to a
    fresh dict first, so the test fails on the call count.

**Code:**
- `sweep.py`:
  - `evaluate_horizons(harness, forecaster_for: Callable[[ForecastTask], Forecaster], ...)`;
  - Protocol A scores `forecaster_for(horizon_task)`;
  - Protocol B receives `partial(forecaster_for, horizon_task)`;
  - delete `TaskForecaster`.
- `baselines.py`:
  - `BaselineForecaster(..., targets=...)`, keyed by (task, history);
  - delete `for_fold` and `for_task`.
- `forecaster.py`:
  - delete `for_fold` and `for_task`. Its `fits=` cache is already keyed by
    target, origin, history and horizon, so one dict serves every task;
  - update the class docstring's usage.
- `services/evaluation/__init__.py`: drop the `TaskForecaster` export.
- Existing tests that call `for_fold` or `for_task` (test_baselines:223,
  245; test_harness:364; test_forecaster:103, 130, 226, 314) build the
  forecaster for the task directly, sharing the cache where the test is
  about sharing.
- **Notebook source only, outputs kept:**
  - NB02 cells at lines ~2525 and ~4002 pass a function that builds a
    `BaselineForecaster` with a shared `targets` dict;
  - NB03's `evaluate_piece` passes a function that builds the forecaster
    with one shared `fits` dict.
  - Verify each notebook's outputs are byte-identical to `HEAD`.

### 6. Cleanups (spec R7)

One commit-sized change each. Mechanical changes are made directly and
checked by the existing tests.

- **a. Warning before a skip.**
  - Test `test_a_company_too_short_is_logged_with_model_target_and_origin`
    (caplog): it covers `_refit_every_company`, `_fit_every_company` and
    `final_fits`. Red: no record.
  - Code: a module logger and `logger.warning` at the three skips.
- **b. The model store's `load`:**
  - delete it;
  - `test_model_store.py:26` reads the saved file with `joblib.load` on the
    path `save` returns;
  - keep `path_for` (spec decision).
- **c. Significance level:**
  - drop the parameter and the `SIGNIFICANCE_LEVEL` export; keep a private
    constant, 0.05 (NB03 R8);
  - rewrite `test_comparison.py:66-78` on evaluations whose p-value falls
    either side of 0.05.
- **d. Short form of a target name:**
  - a `short_name` on `TargetVariable`;
  - `model_store.py:29` and `tracking/config.py:30` use it.
  - The existing tests pin both names (`test_model_store`, the run-name
    tests).
- **e. `model` in the figures:**
  - rename `baseline` to `model` in `figures.py`, its docstrings and
    `test_figures.py`;
  - delete the rename in `reporting.py:79-83`;
  - NB02's figure cells (~5746 to 5809), source only, if their tables carry
    `baseline`.

### 7. Specs and plans

- **NB03 spec:**
  - R6 is amended as remediation R3 states;
  - N8 gains a note that its calibration table and the 72 % predate
    remediation R1 and R2 (spec decision);
  - R4's table rows for the N8 models name R5's window.
- **NB03 plan:** Checkpoint 2 gains the same note.
- **NB03 spec R1:** amended in the execution step, not here.

### 8. Harness version `nb02-v1.3.0`

- `EvaluationSettings.harness_version` becomes `nb02-v1.3.0`. Update
  `test_models.py`'s expectation and the master plan (line 146).
- **NB02 plan, step 18**, gains the bullet "Bumped to `nb02-v1.3.0`, no
  change in scores", with this evidence:
  - steps 3 to 6 change only interfaces, refusals and void cases;
  - step 3's A9 count shows no existing comparison moves.

### 9. Verification

- `uv run poe check` is green.
- The notebook outputs are unchanged against `d054a78`, compared cell by
  cell with nbformat.
- `git diff d054a78 --stat`: no file under `data/`, `models/` or
  `.metrics/mutate/`.
- Tick the spec's acceptance A1 to A9 here, with the test that covers each.

**Stop.** Summarise and ask for commit approval. Then, separately, ask for:
- the `nb02-v1.2.0` tag on `d054a78`;
- after the merge, the `nb02-v1.3.0` tag on the merge commit.

## After the merge (execution step, its own plan)

Not part of this plan. Listed so nothing is lost (spec, "Re-run"):
- re-run both N8 models, twice (NB03 A4), and replace their two
  results-store partitions;
- re-save their final fits;
- re-run the cells that read them: missing predictions, exit table,
  minimum viable H, W&B;
- NB03 R8's revenue verdict against seasonal naive with growth, from the
  records;
- amend NB03 R1 for the re-run's `nb02-v1.3.0` records.
