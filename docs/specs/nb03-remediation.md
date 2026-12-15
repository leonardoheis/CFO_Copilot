# NB03 remediation

## Problem

The post-merge review of NB03 (PR #20, merge `d054a78`) found code that does
not do what the NB03 spec says, and harness seams that NB04 would copy as
they stand. This spec fixes them on a **remediation branch**: it changes
code, tests and specs, and produces no records. Re-running NB03 is a
separate execution step after the merge (see "Re-run").

## Facts

Measured on the frozen data (`thesis_2026-10-30`, 60 companies, panels from
2006-Q2), 2026-12-10, at `d054a78`.

- **F1. The N8 pair is refit on different windows.** NB03 N8 says the two
  models "differ only by the regressors". They do not:
  - SARIMAX on the univariate order is refit on the quarters that have a
    regressor lagged by h, so it loses the panel's first h quarters.
  - The frozen-order ARIMA is refit on every quarter
    ([forecaster.py:41-61](../../src/app/services/statistical/forecaster.py#L41-L61)).
  - Under full history (Protocol A, and Protocol B's H = all), the frozen
    ARIMA fits these extra quarters, on average and at most:

    | h | Mean | Max |
    |---|---|---|
    | 1 | 0.95 | 1 |
    | 2 | 1.93 | 2 |
    | 3 | 2.90 | 3 |
    | 4 | 3.90 | 4 |

    Every one of the 60 companies is affected. The windows are 57 to 80
    quarters long at the first test origin.
  - Under Protocol B's H ∈ {8, 12, 20, 40}, the windows are identical: no
    quarter is dropped at the first or last test origin.
  - The model store's final fits share this window, so they differ too.
- **F2. The univariate order is searched on another window than R5's.** N8
  says it is searched "on R5's window and selection origin":
  - R5's search drops the first quarter, which has no regressor lagged by
    one ([sarimax.py:155-170](../../src/app/services/statistical/sarimax.py#L155-L170)).
  - The univariate search keeps that quarter
    ([sarimax.py:172-182](../../src/app/services/statistical/sarimax.py#L172-L182)).
  - That one quarter changes the selected order for **70 of 240** company
    and target pairs under Protocol A (selection origin 2017-12-31):

    | Target | Orders changed |
    |---|---|
    | Revenue | 17 of 60 |
    | Operating income | 16 of 60 |
    | EBITDA | 15 of 60 |
    | Free cash flow | 22 of 60 |

  - Protocol B's H ≤ 40 searches are unaffected: the selection origin is the
    panel's 47th quarter, so a 40-quarter window never reaches the first
    quarter.
- **F3. Some N8 evidence comes from these windows.** Both of these were
  measured with the windows of F1 and F2:
  - the calibration table in NB03 N8 (2026-12-07, notebook `03a`);
  - Checkpoint 2's "about 72 %" share of SARIMAX's gap to AutoARIMA (NB03
    plan).
- **F4. NB03 R6 and the code disagree.**
  - R6 says a fit that fails becomes a missing prediction.
  - The code lets the exception stop the run, by design (NB03 plan, step 3:
    "No try/except around a fit").
  - The full run finished, so no fit raised and no record depends on the
    choice.
- **F5. A missing baseline prediction is dropped silently.**
  - A missing prediction of the model voids the Diebold–Mariano test (NB02
    R4).
  - A missing prediction of the baseline is left out of the baseline's MAE
    instead
    ([metrics.py:213](../../src/app/services/evaluation/metrics.py#L213),
    [comparison.py:50](../../src/app/services/evaluation/comparison.py#L50)).
    The two sides are then scored on different rows.
  - A two-row probe with complete model forecasts and one missing forecast
    in the lowest-MAE reference raised `ValueError: Input contains NaN`
    during out-of-sample R², before the significance check.
  - All 1,101,312 published NB02 records across four baselines and both
    protocols have predictions. The published frozen-order ARIMA also has
    every Protocol A prediction needed for the NB03 exit comparison.
- **F6. The sweep needs a wrapper per model family.**
  - It takes a forecaster that can copy itself for another task.
  - Each family implements that copy, and Protocol B's copy per fold too.
    The baselines and the statistical models each have their own.
  - NB04 would write a third pair.
- **F7. The task is given twice.** The harness and the forecaster each
  receive a task, and nothing checks that they match. A forecaster built for
  another arm or horizon is scored without error.
- **F8. Unused and duplicated code.**
  - Used only by tests:
    - the model store's load;
    - the comparison's significance-level parameter and its exported
      constant.
  - Duplicated: the rule that turns a target name into its short form (drop
    `_usd_m`) appears twice.
  - Skipped without a warning: a company too short to fit, which CLAUDE.md
    requires to be logged.
  - Renamed and renamed back: the figures label models `baseline`, so
    reporting renames the column before plotting.

## Requirements

### R1 — The N8 pair is refit on one window (F1)

At every origin, horizon and history, the SARIMAX on the univariate order
and the frozen-order ARIMA are fitted on the same quarters: those that have
every regressor lagged by h (R5's window). The final fits follow the same
rule.

### R2 — The univariate order is searched on R5's window (F2)

The univariate order is searched on the same quarters and at the same
selection origin as R5's order, without the regressors. The two N8 models
keep sharing that order.

### R3 — NB03 R6 states what the code does (F4)

NB03 R6 is amended:
- A fit that raises stops the run. A bug in a model must not turn into
  missing predictions.
- A non-finite forecast is still a missing prediction.
- So is a company too short for its model.

The code does not change.

### R4 — A missing baseline prediction voids the comparison (F5)

When the baseline has a missing prediction, the comparison treats it as it
treats a missing prediction of the model:
- the Diebold–Mariano test and the baseline's MAE are void;
- the missing row is counted, including when it has no matching baseline row.

Automatic reference selection ranks only baselines that predict every scored
row. If no complete reference exists, report no selected baseline and leave
the baseline-dependent metrics and significance test undefined. Report the
model's own metrics wherever its forecasts allow them.

### R5 — One function from a task to a forecaster (F6)

A model family is swept in both protocols by supplying one function from a
task to a new forecaster. It implements nothing beyond the forecaster
interface (fit and predict). Protocol B's fresh forecaster per fold comes
from the same function.

### R6 — Validate the dataset horizon and share the task in the sweep (F7)

Both protocols refuse a dataset unless every row's target quarter is h
quarters after its origin for the supplied task. The sweep builds and scores
the forecaster with the same task. Direct callers are responsible for matching
their forecaster's configuration to the task. The dataset carries no arm
label, so the harness cannot independently verify the arm.

### R7 — Cleanups (F8)

- Code used only by tests is removed.
- The target short-form rule lives in one place. Existing run names for
  generic labels such as `panel` and report names stay valid.
- A company skipped as too short is logged as a warning, with the model,
  the target and the origin.
- The figures label the compared column `model`, and reporting stops
  renaming it.

## Acceptance

| # | Check |
|---|---|
| A1 | For one company and h = 1 to 4 under full history, both N8 models are fitted on the same quarters, at each origin and in the final fits |
| A2 | The univariate search sees the same quarters as R5's search |
| A3 | NB03 R6 reads as R3 states |
| A4 | A comparison with a missing baseline prediction returns void statistics and counts the row. The harness skips incomplete reference candidates and still reports available model-only metrics when all references are incomplete |
| A5 | A test forecaster that implements only fit and predict runs through both protocols via one function from a task. NB03's final-fit path also works with the new interface |
| A6 | A dataset of another horizon is refused, in both protocols |
| A7 | None of the code in R7 remains; the warning is logged |
| A8 | `uv run poe check` passes and the saved notebook outputs satisfy the preservation rule below |
| A9 | All 1,101,312 published NB02 baseline records across both protocols have predictions, and the frozen-order ARIMA reference has no missing Protocol A predictions |

**A8 notebook-output preservation.** Compare saved notebook outputs and
execution counts cell by cell with `d054a78`. Existing cells match exactly,
except for timestamps in NB03 setup cell `2`'s stream output. The saved
outputs of the four added NB03 selective-rerun cells A–D are retained.
Only those four new cells may have saved outputs. Verify from the saved
files without executing notebooks.

## Re-run

After the merge, the author runs a separate, selective execution. A full
NB03 `Run All` is outside the remediation.

| Change | Changes NB03's records? | Execution |
|---|---|---|
| R1, R2 | **Yes**: both N8 models, every target, protocol, h and H | Repeat only the two corrected model evaluations for NB03 A4. Save their final fits once and refresh the affected reporting |
| R3 | No | — |
| R4 | No, if A9 holds | — |
| R5, R6, R7 | No | Edit the notebook cells that use the old interface; NB02's and NB03's outputs stay |
| NB03 R8's revenue verdict against seasonal naive with growth (review finding) | No new fits | Compute from the records in the same execution |

Publish the corrected N8 pair under a new run ID and preserve the complete
original NB03 run (`run-d1f95425707e453584aaae0c96ce01d0`). Reporting must
select exactly one source per model: the new run for the N8 pair, the original
NB03 run for ETS, Theta, AutoARIMA and standard SARIMAX, and the existing NB02
baseline records for the references. Keep each source's provenance.

The prior run has 275,328 records per model on this freeze. The corrected
pair must match its original evaluation keys (550,656 records in all) and
pass an exact comparison between its two new sweeps. Refresh affected tables,
verdicts and tracking from the selected sources without refitting the other
four models. NB00, NB01, NB02 and the frozen `03a` checkpoint have no execution
step in this remediation.

## Versioning

- **`nb02-v1.2.0`** is the harness NB03 merged with (`d054a78`). This spec
  does not change it. Tagged on `d054a78`.
- **`nb02-v1.3.0`**: R4 to R7 change the harness interface and its handling
  of missing references. A9 covers the published comparisons. By the
  project's precedent (v1.1.0, the per-fold factory), that is
  a minor bump:
  - the settings default becomes `nb02-v1.3.0`;
  - the tag goes on this branch's merge commit, with the author's
    permission (done: `6bb0951`);
  - a major version is kept for a change in what is scored.
- R1 and R2 change NB03's models, not the harness. They do not move its
  version. The re-run's records show them through their commit.
- **Records:**
  - the re-run's records carry `nb02-v1.3.0`;
  - NB03's other records keep `nb02-v1.1.0`;
  - NB04 onwards records `nb02-v1.3.0`;
  - NB03 R1 ("scored at `nb02-v1.1.0`, unchanged") is amended in the
    execution step to say so.

## Out of scope

- **NB03 A3, the leakage check.** Statistical models read the panels, not
  the training frame, so the harness's check passes without testing
  anything. A3 rests on the unit tests. Making the check meaningful needs a
  new harness seam. That belongs to its own spec, before a model reads
  panels again.
- **The other review smells**, left for later:
  - repeated switches on the model kind;
  - the two near-identical order searches;
  - data clumps in the model store;
  - the vectorised coverage report.
- **Additional notebook execution** on this branch. Use the saved NB03
  selective-rerun outputs for A8.

## Decisions

- **2026-12-10, the pair takes R5's window (R1)**, not the full window. N8
  defines both models on R5's window. Giving the univariate SARIMAX every
  quarter would change the design N8 recorded.
  - Consequence: the frozen ARIMA's window depends on h, so it needs one fit
    per horizon. The review's suggestion to share one fit across horizons is
    withdrawn.
- **2026-12-10, N8's calibration table and Checkpoint 2's 72 % stay as
  measured (F3).**
  - Notebook `03a` is the frozen record of the checkpoints. It is not
    re-run.
  - N8 and the NB03 plan gain a note that both figures predate R1 and R2.
  - The corrected N8 pair's test-row results are the evidence for the comparison.
- **2026-12-10, R7 keeps the model store's path rule.** The container
  test uses it as the artifact-name contract. Only the store's load goes.
- **2026-12-12, only the pair's run was replaced, with one new sweep.**
  Executed by `docs/plans/nb03-corrected-pair-execution.md`.
  - The sweep at `ec02062` equals the 2026-12-10 sweep exactly: 0 of
    734,208 scored and interval rows differ. The 2026-12-10 sweep is the A4
    repeat, so the second sweep at the same commit was not run.
  - The 2026-12-10 sweep ran on code edited the next day. The exact match
    shows those edits change no forecast, as A9 predicted.
  - Stored as `run-5f15862118424c99b7cf0d52e292e6ca`: 550,656 records on
    the original keys. The original run's partition was not written.
  - The other four models, the baselines and NB02 have no new records.
    Every reporting table is rebuilt from the stored runs' checkpoints. Each
    piece is checked against its stored records before use.
