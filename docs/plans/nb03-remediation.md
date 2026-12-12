# Plan — NB03 remediation

Spec: `docs/specs/nb03-remediation.md` (2026-12-10). Parent: NB03 spec and
plan.

**Status: R1–R7 implemented. Plan steps 7–9 are complete.**
Branch `review/post-nb03`, from `d054a78`.

## Before starting

- **Verification uses saved notebook outputs and evaluation records.**
  - Preserve the original notebook outputs and NB03's saved selective-rerun
    outputs as specified in A8.
  - The post-merge execution and publication steps are separate.
- Notebook `03a` retains its frozen checkpoint outputs. Its source follows the current forecaster interface.
- Each step: a failing test first, then the code, then `uv run poe check`.
  Steps 1 to 6 are independent; 7 to 9 close the branch.

## Steps

### 1. The N8 pair is refit on one window (spec R1)

**Regression coverage:** `test_the_univariate_pair_refits_on_the_same_quarters`
checks the exact inputs to both fits at h = 1–4 for full-history forecasts,
eight-quarter forecasts, and final fits. The fixture includes an interior
missing regressor observation. Before the fix, the h = 1 final ARIMA fit
used 20 observations where SARIMAX used 18.

**Code**, in `forecaster.py`, `_refit_window`:
- Every frozen-order model takes `regression_window`.
- A model whose refits read no regressors keeps the window and drops the
  columns with `regressors[[]]`. StatsForecast treats a zero-column `X`
  as a fit without regressors.
- The future regressors at predict time follow the kept columns, as today.

**Notebook execution for the author:** restart the kernel in the corrected
checkout and run the first code cell under **0. Frozen inputs**. Expect 60
panels. Under **Selective rerun — corrected models only**, run **A** to
prepare, **B** for the smoke test, **C** for the first sweep, and **D** for
the repeat and local draft. Stop before **1. The full run**.

### 2. The univariate order is searched on R5's window (spec R2)

**Regression coverage:**
`test_the_univariate_models_share_one_search_on_the_sarimax_quarters`
compares the exact search inputs for full and 20-quarter histories with a
missing lagged regressor. Before the fix, the univariate
and standard SARIMAX searches used 30 versus 28 quarters for full history
and 20 versus 19 for the shorter history. Both N8 models still share one
univariate search per history.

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
- In the harness tests, use an incomplete candidate that would win by MAE
  on its available rows. Verify that a complete candidate is chosen. Then
  make all candidate baselines incomplete and verify that scoring returns
  available model-only metrics and undefined baseline-dependent metrics.
  Exercise both protocols through the scoring path.

**Code:**
- `metrics.py`, `diebold_mariano`: void the test when either side's errors
  have a NaN, not only the model's.
- `comparison.py`:
  - `against_mae` is NaN when any baseline row is missing;
  - add `against_missing` to `ErrorComparison`.
- In the harness, select the reference from complete candidates. Handle the
  no-reference result before calculating out-of-sample R² or significance, and
  make reporting display the missing reference explicitly.

**Check (spec A9).** The December 10 branch review found zero missing
`y_hat_scaled` values in all four committed NB02 baseline partitions
(45,888 Protocol A and 229,440 Protocol B records each), and zero missing
Protocol A predictions for the frozen-order ARIMA used in the exit table.
Confirm these counts against the pinned inputs before updating the
published comparisons. Investigate any discrepancy before reporting them.

**R4 verification.** The saved NB02 run at `741affa` has 1,101,312 interval
records across the four baselines with zero missing forecasts. The original
and corrected frozen-order ARIMA each have 45,888 Protocol A interval
records with zero missing forecasts. All 96 automatic baseline selections
and all 192 corrected Diebold-Mariano tests match the saved results.
The saved point metrics also match the 672 cached NB03 and 384 archived
NB02 score rows. The NB02 reporting cells accept an absent reference and
retain their saved outputs. No notebook execution is needed for R4.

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
- Document the direct-call contract: the caller supplies a matching
  forecaster, and the sweep guarantees that match through its factory.

**R6 verification.** Both protocols reject a mismatched dataset before
fitting, including a dataset with one incorrect date in an unlabelled row.
All 16 saved feature datasets, covering 77,504 rows, match their requested
horizons. The existing sweep passes the same task to the forecaster and
the harness. This step needs no notebook execution.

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
  - NB03's `save_final_fits` builds the forecaster for each required
    horizon directly. It currently calls `for_task` in the final-fit
    loop. Smoke-test that path with a fake fit and artifact writer.
  - Check that active NB02 and NB03 cells have no calls to the removed
    methods. The `03a` source uses the same constructor with a shared fits cache.
  - Verify each notebook's outputs are byte-identical to `HEAD`.

**R5 verification.** Both protocols use one task-specific factory. Baseline
forecasters share target calculations by task and history, and statistical
forecasters keep sharing fits across folds and compatible horizons. A
before-and-after check found an exact match for scores, intervals and metrics
across 24 synthetic Drift and ETS evaluations. An isolated test of NB03's
final-fit function recorded 15 fake fits and 24 fake saves.

The NB02, NB03 and NB03a changes touch source cells only. Their saved
outputs are byte-identical to the pre-R5 working copy. NB03a shares a fits
cache across horizons and is covered by the same pre-commit notebook
checks. R5 needs no notebook execution.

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
  - Share the suffix-removal rule in the model store and tracking.
  - Keep `run_name` accepting generic strings used in NB00 and NB01.
  - Verify a target's shortened name and unchanged names for `panel`
    and a report label.
- **e. `model` in the figures:**
  - rename `baseline` to `model` in `figures.py`, its docstrings and
    `test_figures.py`;
  - delete the rename in `reporting.py:79-83`;
  - NB02's figure cells (~5746 to 5809), source only, if their tables carry
    `baseline`.

**R7 verification.** The warning tests exercise both forecast paths and
both final-fit branches. The frozen-order path skips short series before
searching for an order. Comparison tests exercise one-sided p-values on
both sides of 0.05. The model-store round trip and container path check
pass, and all six target labels and the NB00/NB01 generic labels retain
their previous names.

All five NB02 plotting calls work with the existing baseline-labelled
tables. The three changed cells are source-only, and the saved notebook
outputs match byte for byte. The before-and-after check of 24 synthetic
Drift and ETS evaluations matched exactly. R7 needs no notebook execution.

### 7. Specs and plans

- **NB03 spec:**
  - R6 is amended as remediation R3 states;
  - N8 gains a note that its calibration table and the 72 % predate
    remediation R1 and R2 (spec decision);
  - R4's table rows for the N8 models name R5's window.
- **NB03 plan:** Checkpoint 2 gains the same note.
- **NB03 spec R1:** amended in the execution step, not here.

**Step 7 verification.** The NB03 spec records R3's failure behavior and the
shared N8 fit window. The NB03 spec and plan identify the 2026-12-07
calibration table and 72 % attribution as evidence from before R1 and R2.
This step updates documentation only and needs no notebook execution.

### 8. Harness version `nb02-v1.3.0`

- `EvaluationSettings.harness_version` becomes `nb02-v1.3.0`. Update
  `test_models.py`'s expectation and the master plan (line 146).
- **NB02 plan, step 18**, records that the published NB02 scores are
  unaffected by the `nb02-v1.3.0` bump, with this evidence:
  - steps 3 to 6 change only interfaces, refusals and void cases;
  - step 3's A9 count shows no existing comparison moves.

**Step 8 verification.** The settings and master plan use `nb02-v1.3.0`
for new evaluations. All 1,101,312 archived NB02 baseline records have
finite predictions, and the original and corrected frozen-order ARIMA
each have 45,888 Protocol A records with finite predictions. The verified
local corrected draft `run-dc275405e2004c69ae68ee4416d7b0c9` contains
550,656 records generated with `nb02-v1.2.0` and retains that provenance.
The default change requires no notebook execution.

### 9. Verification

- `uv run poe check` is green.
- Use `nbformat` to compare saved outputs and execution counts by cell ID
  against `d054a78`. Normalize only the stream timestamps in NB03 setup
  cell `2`. Verify that the only new cells with saved outputs are NB03
  cells A–D and that D reports 550,656 verified rows.
- `git diff d054a78 --stat`: no file under `data/`, `models/` or
  `.metrics/mutate/`.
- Tick the spec's acceptance A1 to A9 here, with the test that covers each.

**Final verification**

`uv run poe check` passed in a temporary copy of the 747-file working tree.
The suite had 919 passing tests and one expected failure. On the first pass,
two results-store tests hit Windows directory-rename errors. All eight
results-store tests passed on a focused retry and the full check passed
on a clean retry. Git shows no
tracked changes or non-ignored untracked additions under `data/`, `models/`,
or `.metrics/mutate/`.

| Acceptance | Result | Evidence |
|---|---|---|
| A1 | Pass | `test_the_univariate_pair_refits_on_the_same_quarters` checks eligible quarters for both models at horizons 1–4, including full history, eight-quarter windows, and final fits. |
| A2 | Pass | `test_the_univariate_models_share_one_search_on_the_sarimax_quarters` checks the search inputs for full history and 20-quarter windows. |
| A3 | Pass | [NB03 R6](../specs/nb03-statistical-models.md#r6--every-test-row-gets-a-forecast) distinguishes fit exceptions from missing predictions, including the short-history rule. |
| A4 | Pass | `test_a_missing_baseline_prediction_is_counted_and_voids_the_comparison`, `test_a_missing_baseline_prediction_voids_the_diebold_mariano_test`, and `test_only_a_complete_reference_can_be_selected` cover missing rows, void comparisons, and model-only metrics. |
| A5 | Pass | `test_a_forecaster_with_only_fit_and_predict_is_swept` checks both protocols. An isolated check with test doubles exercised NB03's evaluation and final-fit helpers. |
| A6 | Pass | `test_a_dataset_of_another_horizon_is_refused` covers both protocols and mixed-horizon input. |
| A7 | Pass | Source review confirmed the unused interface was removed and labels were consolidated. `test_a_company_too_short_is_logged_with_model_target_and_origin`, `test_a_model_is_saved_under_the_master_plans_artifact_name`, `test_run_name_follows_master_plan`, `test_smaller_errors_without_significance_do_not_beat`, and `test_a_run_logs_its_protocols_tables_and_figures` cover the retained behavior. |
| A8 | Pass | The full check passed on the verified source and notebooks. A read-only `nbformat` comparison checked 181 existing cells across 13 notebooks against `d054a78`. The original outputs and execution counts match after normalizing NB03 setup cell `2`'s stream timestamps. The saved outputs in A–D are present, including D's 550,656 verified rows. |
| A9 | Pass | The saved NB02 records have finite predictions for all 1,101,312 rows (183,552 in Protocol A and 917,760 in Protocol B). The original and corrected frozen-order ARIMA each have finite Protocol A predictions for all 45,888 rows. |

The local corrected NB03 draft has exactly the same 550,656 evaluation keys
as the two models in the original NB03 run and retains its recorded `nb02-v1.2.0`
provenance. A8 was verified from the saved files without executing any
notebook cells.

**Stop.** Summarise and ask for commit approval. Then, separately, ask for:
- the `nb02-v1.2.0` tag on `d054a78`;
- after the merge, the `nb02-v1.3.0` tag on the merge commit.

## After the merge: selective NB03 execution

The notebook now has cells for the author to run and verify the pair locally.
Each sweep resumes from its own checkpoints under `data/sweeps/nb03/`.
The draft records identify the checkout base and the working-source hash.
Finalize provenance, train the two models for artifact publication, and
refresh reports separately after the verified draft is available.

Prepare the execution on its own branch for the author to run. Keep the
standard full sweep available for future experiments. Use a mode or entrypoint
that selects only univariate-order SARIMAX and frozen-order ARIMA.

1. **Preflight.** Pin the frozen inputs, the corrected code commit, the
   original NB03 run ID from the spec, and the published NB02 baseline.
   Smoke-test one target and horizon through the selective fit, final-fit,
   and reporting paths. Confirm that only the N8 pair is scheduled.
2. **Fit the pair twice.** Cover all four targets, h = 1–4, both protocols,
   and every configured history. Compare the two corrected sets by evaluation
   key and prediction and interval values. Match the keys against the original
   pair and expect 550,656 records. Stop on a mismatch in keys or between
   corrected sweeps. The original forecast values are expected to differ
   where the fitting windows change.
3. **Save one corrected run.** Append only the first corrected sweep under
   its new run ID. Preserve the full original NB03 run and its artifacts.
   Save final models for the pair once under distinct artifact paths.
   Record the run IDs, commit, freeze and harness version.
4. **Rebuild affected reporting.** Select the two corrected models by the
   new run ID, the other four by the original run ID, and the references
   from NB02. Adapt the cells that depend on the full in-memory sweep to
   take these pinned sources. Recompute from saved predictions where the
   required inputs are present, and retain published metric tables for
   unchanged quantities that cannot be reconstructed from records alone
   (for example MASE without its per-row scale). Stop and report a missing
   source or duplicate evaluation key before publication.
5. **Review and publish.** Refresh the missing-prediction and minimum-viable-H
   tables, the N8 comparison and affected figures, and NB03 R8's revenue
   verdict against seasonal naive with growth. Keep corrected W&B runs
   separate from the original runs and publish with the author's approval.
   Update NB03 R1 with the corrected pair's provenance and identify the
   four models that retain their original provenance.
