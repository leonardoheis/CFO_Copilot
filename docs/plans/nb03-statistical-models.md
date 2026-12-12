# Plan — NB03 statistical models

Spec: `docs/specs/nb03-statistical-models.md` (decisions N1–N5 accepted
2026-11-19, N6 2026-12-02, N7 2026-12-06, N8 2026-12-07). Master plan: NB03, D5
exception, D26.

**Status: step 0 done (2026-12-01); Phase 1 steps 1–3 done (2026-12-02),
step 4 and Checkpoint 1 done (2026-12-03); Phase 2 steps 5 and 6 done
(2026-12-04), step 7 done (2026-12-06), Checkpoint 2 done (2026-12-07);
step 7b done (2026-12-07, spec N8); Phase 3 steps 8 and 9 done
(2026-12-07); step 10 done (2026-12-08, results in
`docs/notes/nb03-results-and-model-comparison.md`), next step 11.**

## Before starting

- **Step 0, harness version.** *(Done 2026-12-01.)* Since `nb02-v1.0.0`,
  four commits had changed the harness: Protocol B takes a forecaster
  factory, records carry a `run_id`, and two merges validate their
  cardinality. Records would have cited code they did not run on (spec R1).
  - The full baseline run at `2f58f7d` matched the committed NB02 records
    exactly: 1,101,312 records, every value equal; only the provenance
    columns differ.
  - `EvaluationSettings.harness_version` set to `nb02-v1.1.0` (PR #14), tag
    `nb02-v1.1.0` on its merge commit `e304ed1`, merged into this branch
    (PR #15).
  - NB02 was not re-run: its committed records keep `nb02-v0.1.0`, linked to
    `nb02-v1.1.0` by this check (NB02 plan, step 18).
- Frozen data only (`thesis_2026-10-30`), as NB02.
- `statsforecast` 2.1.1 is already in the dependencies.

## Layout

New service package `src/app/services/statistical/`. The notebook only
orchestrates, as in NB02.

| File | Holds |
|---|---|
| `series.py` | A company's series as one fit sees it: quarters up to the origin, the last H under Protocol B, on the fitted scale (log revenue, signed levels), interior gaps interpolated (R2, R3) |
| `models.py` | `StatisticalModel` (`ets`, `theta`, `autoarima`, `sarimax`) and the statsforecast model each one builds for a target family (R4) |
| `sarimax.py` | The three regressors lagged by h (N1, N2), order selection on the first window, fixed-order refits (R5) |
| `forecaster.py` | `StatisticalForecaster`: the `Forecaster` the harness scores (R1, R6) |
| `__init__.py` | Public names |

Also:

- `src/app/services/evaluation/viability.py`: `minimum_viable_history`, from
  pooled Protocol B metric tables (R7). It adds a report and changes no
  scoring code; NB04–NB07 reuse it.
- `src/app/data/model_store.py`: `ModelStore`, which saves and loads
  `models/trained/<notebook>/model_{family}_{variable}_h{h}.joblib` under
  `Settings.LOCAL_MODELS_DIRECTORY` (R9; local-models plan, step 5). Container
  provider `model_store`.
- `src/app/data/sweep_store.py`: `SweepStore`, which saves each finished piece
  of a long run and loads it on a rerun, so an interrupted full run resumes.

### How the forecaster meets the harness

The harness calls `fit(train).predict(test)` once per origin, with all 60
companies in `test` (Protocol A), or once per held-out company, origin and H
(Protocol B). Like `BaselineForecaster`, the model reads each company's own
panel, not `train`:

- `fit` learns nothing; the work is per company, inside `predict`.
- `predict` forecasts every company at the test's origin and history in one
  `StatsForecast` call (workers per model in `FIT_JOBS`, Checkpoint 1), keeps the levels for h = 1 to 4 in a
  cache keyed by (origin, history), and turns the level at the task's horizon
  into the arm's target with `TargetTransformer.target_for`, as the baselines
  do. The harness converts it back to the error scale.
- The cache is shared by the four horizon tasks of one target (one fit serves
  h = 1 to 4, N5) and by Protocol B's folds (`for_fold` copies the forecaster
  and keeps the cache). Protocol B's H = all is then Protocol A's fits.
- SARIMAX caches per (origin, history, horizon): one fit per horizon (N2).
- A4's second run builds new forecasters, so nothing is reused between runs.

### Workload estimate

Each model forecasts 60 companies at 34 origins per target (the union of the
four horizons' 31 origins), at five histories: 680 fits of 60 companies per
model and run. Measured at Checkpoint 1 on full-history revenue, per fit:
ETS 2.7 s, Theta 0.35 s, AutoARIMA 12.9 s. That gives about 30 min, 4 min and
2.4 h per run, less on the short Protocol B windows; with A4's second run,
about 6 h before SARIMAX. Extrapolated, not measured.

## Steps

Each step ends with `uv run poe check` green.

### Phase 1 — Series and the three automatic models

1. **Fitting series** (`series.py`, R2, R3). For one panel, target, origin and
   optional H: the reported quarters on or before the origin, the last H of
   them when given; log for revenue; leading unreported quarters dropped
   (before listing); interior gaps filled by linear interpolation on the
   fitted scale, with the number filled returned beside the series.
   - *Tests:* nothing after the origin is used; H keeps exactly the last H
     quarters; a gap is filled and counted; revenue comes back in logs; a
     signed series keeps its negative quarters; a gap outside the window is
     not counted.
   - An unreported origin quarter (HON's and OXY's gaps, Facts) has no later
     neighbour to interpolate from, so the series ends at the last reported
     quarter; a gap opening the H window is dropped the same way.
   - *Done 2026-12-02:* `fitting_series` in `series.py`.
2. **Models** (`models.py`, R4). ETS with automatic error, trend and season;
   for signed targets, additive only. Theta automatic. AutoARIMA with seasonal
   orders. All with `season_length=4`.
   - *Tests:* each model forecasts the next year of a seasonal series; on an
     all-positive window with a multiplicative season, a signed target's ETS
     has no multiplicative component and its Theta decomposition is additive,
     while revenue's may be multiplicative.
   - A window with negative quarters cannot test this: statsforecast already
     drops multiplicative forms there. A signed window can be all positive
     (EBITDA over 8 quarters), and Theta's default decomposition is
     multiplicative, so both are set explicitly.
   - *Done 2026-12-02:* `StatisticalModel` and `statsforecast_model` in
     `models.py`. SARIMAX joins the enum in step 7.
3. **Failure catalogue** (R6). Run the three models over every company,
   origin and H of one target in a scratch session, and record which inputs
   raise or return non-finite values. Turn each known cause into an explicit
   check that returns NaN for that company (a missing prediction). Anything
   else propagates as a bug. No `try`/`except` around a fit (CLAUDE.md, error
   handling).
   - *Tests:* one per known cause, giving NaN and a count.
   - *Done 2026-12-02:* run on all four targets, not one. One cause only,
     AutoARIMA at H = 12 (a statsforecast bug, spec N6), and it is avoided
     rather than turned into NaN: as missing predictions it broke A2.
     `statsforecast_model(..., history=)` caps AutoARIMA at one ordinary
     difference on 12 quarters. *Tests:* the 12-quarter series that raised
     now forecasts; an 8-quarter window and the full history keep plain
     AutoARIMA's forecast. Step 4 passes each fit's history.
   - *Upstream (2026-12-03):* reported as statsforecast issue #1371; PR #1372
     fixes it (the guard raises `ValueError`, so the search skips the
     candidate), open and awaiting review. When a release includes it: bump
     statsforecast, drop the cap, and remove or rewrite the two tests that pin
     it (the 12-quarter window forecasts; it may still difference once, added
     after the step 4 mutation run).
4. **Forecaster** (`forecaster.py`, R1, R6). `StatisticalForecaster(model,
   panels=, task=)`, `fit`, `predict(test, history=)`, `for_fold`, the shared
   cache, and the filled-quarter and missing-prediction counts.
   - *Tests:* on a 3-company panel: one `StatsForecast` call per (origin,
     history) whatever the number of companies predicted; horizons 1 and 4
     reuse the same fit; `y_hat` round-trips through `TargetTransformer` to the
     forecast level; a company the model cannot fit gives NaN, not a baseline;
     the harness's leakage checks pass on a full `evaluate` and
     `evaluate_new_companies` run; a series ending before the origin (step 1)
     is forecast h steps past the origin, not past its last quarter.
   - *Done 2026-12-03:* `StatisticalForecaster` in `forecaster.py`.
     - One fit per (target, origin, history) serves every company; copies
       made by `for_fold` (Protocol B folds) and `for_task` (the other
       horizons) share it.
     - A second failure cause, outside step 3's catalogue: statsforecast
       raises on a series shorter than 7 quarters (ETS) or 4 (Theta), which
       aborts the call for every company. Such a company is left out of the
       fit and is a missing prediction (R6); an origin where none can be
       fitted makes no call.
     - Four steps always suffice: a target is defined only if its reference
       quarter, origin + h − 4, is reported.
     - The forecaster keeps no counts: the harness already counts missing
       predictions per table, and the filled quarters (R3) come from
       `fitting_series` in the notebook.
     - *Tests:* the arm target of the forecast level at h = 1 and 4; one fit
       per (origin, history) across companies and horizons; another target
       refits; the too-short boundary per model; a series ending before the
       origin; no quarter after the origin is read; both protocols through
       the harness, every row scored, folds sharing fits. The four that
       passed on first run were proven by a mutation that turned them red.

**Checkpoint 1 (the author runs the notebook).** ETS, Theta and AutoARIMA
through `harness.evaluate` on revenue, h = 1 and 4, all companies. Report the
pooled MAE beside NB02's baselines, the missing predictions and the run time.
Decide from the time whether the full run needs anything else before Phase 3.

- *Done 2026-12-03* (notebook section 1). Protocol A, revenue, no missing
  predictions; rows 956 and 958 and the baselines' MAE match NB02. p is the
  Diebold-Mariano test against the baseline to beat.

  | Model | h = 1 MAE (0.0574) | p | h = 4 MAE (0.0906) | p | Seconds, h = 1 + 4 |
  |---|---|---|---|---|---|
  | ETS | 0.0495 (−13.8 %) | 0.006 | 0.0881 (−2.8 %) | 0.57 | 74 + 19 |
  | AutoARIMA | 0.0504 (−12.2 %) | 0.015 | 0.0944 (+4.2 %) | 0.55 | 366 + 71 |
  | Theta | 0.0522 (−9.1 %) | 0.082 | 0.0900 (−0.7 %) | 0.91 | 9 + 3 |

  - ETS and AutoARIMA beat seasonal naive with growth at h = 1; at h = 4 no
    model differs from seasonal naive.
  - Each `StatsForecast` call starts its own worker pool. For ETS and Theta
    that cost most of the time: the first run, all at `n_jobs=-1`, took
    346 s and 261 s. They now run in one process; AutoARIMA keeps the pool
    (17 s per origin against 21 s in one). Same MAEs in both runs.
  - Decision: nothing more before Phase 3; the full run fits a night (see
    the workload estimate). If AutoARIMA's time matters, fit all origins in
    one `StatsForecast` call so it starts one pool, not 34.
  - Risk for A4: the issue #1371 fix's author could not reproduce the crash
    through AutoARIMA on Linux and calls the search path platform dependent.
    If so, AutoARIMA may select other models on Linux than on Windows, and
    A4's same-machine rerun would not show it. Not verified.

### Phase 2 — SARIMAX

5. **Lagged regressors** (`sarimax.py`, N1, N2). For horizon h, the regressor
   at quarter t is the panel's value at t − h; the future values a forecast
   needs are then all on or before the origin.
   - *Tests:* at origin t, every regressor value used in fitting or
     forecasting comes from quarters on or before t (A3); at h = 1 the last
     value used is the origin's own quarter.
   - *Done 2026-12-04:* `lagged_regressors(panel, quarters=, horizon=)` and
     `SARIMAX_REGRESSORS` in `sarimax.py`. It returns the regressors at any
     quarters, fitted or forecast, so step 7 asks for both from one rule.
     The first h quarters of a panel have no lagged value (NaN); step 7 trims
     them from the fit.
     - *Tests:* the second one runs at every horizon, not only h = 1: the
       forecast quarter, origin + h, reads the origin's own values. Lagging
       one quarter too few fails both tests (it reads past the origin); one
       too many fails the second. Proven by hand: `poe mutate` cannot see a
       file until it is committed.
6. **Order selection and refits** (R5). AutoARIMA with the regressors picks
   the order once per company and target on the quarters before the first
   calibration origin (Protocol A), or per company, target and H on the first
   window (Protocol B). Each origin refits an `ARIMA` with that order, its
   constant or drift choice, and the regressors. The selected orders are kept
   for the report (R8).
   - *Tests:* the order is selected once, not per origin; the selection window
     ends before the first calibration origin; a refit with a fixed order
     reproduces AutoARIMA's forecast on the selection window.
   - *Done 2026-12-04:* `ArimaOrder` and `OrderSelection` in `sarimax.py`.
     - One order per company, target and H, shared by the four horizons
       (spec R5, decided 2026-12-04), searched with the one-quarter lag.
     - The selection origin is passed in, not inferred: the forecaster cannot
       tell which origin the harness asks for first, and an h = 1 run would
       otherwise choose on three quarters later than h = 4's first origin.
       Step 10 computes it from the harness settings (h = 4's first
       calibration origin).
     - The search reuses `statsforecast_model`, so the N6 cap applies at
       H = 12, and drops the panel's first quarter, which has no lagged
       regressor. `ArimaOrder` reads `arma` and the `intercept` / `drift`
       coefficients from `model_`; on AAPL, DUK and TSLA a refit matched
       AutoARIMA's forecast exactly.
     - *Tests:* a refit reproduces AutoARIMA's forecast; each company and H
       is searched once, on 29 and 20 quarters; scrambling every value after
       the selection origin changes no order. The last passed on first run;
       a window ending 4 quarters late fails it (and the count test).
     - Open for step 7: AutoARIMA with three regressors on Protocol B's
       8-quarter windows is untested; check it in the failure catalogue.
7. **SARIMAX in the forecaster.** `StatisticalModel.SARIMAX` uses steps 5–6,
   with one fit per horizon.
   - *Tests:* as step 4, plus four fits per (origin, history), one per
     horizon.
   - *Done 2026-12-06:* `StatisticalForecaster(SARIMAX, orders=OrderSelection(...))`.
     - The orders are passed in, and only to SARIMAX; the notebook keeps
       them for the report (R8). The fit cache adds the horizon for SARIMAX
       alone. Each company is refit in its own loop: the order differs per
       company, so one `StatsForecast` call cannot serve them.
     - `regression_window` returns a `RegressionWindow` (series, lagged
       regressors without the first h quarters), shared with the order
       search.
     - Failure catalogue (the open item of step 6): every search fits, 8
       quarters included. The refits raised on 4,384 of 163,200 windows
       under CSS-ML, a statsforecast bug; they now use maximum likelihood
       (spec N7), and none raise. A non-finite forecast, of any model, is
       now a missing prediction.
     - *Tests:* the arm target of the forecast level at h = 1 to 4; one fit
       per origin, history and horizon, trimmed by h; each horizon reads the
       origin's own macro values; nothing after the origin is read; a series
       ending before the origin; orders given to SARIMAX alone; a non-finite
       forecast is missing; and in `test_sarimax.py`, a real window whose CSS
       start is non-stationary refits. The macro tests use revenue that
       follows GDP: on the noise-free fixture the regressor coefficients are
       about 1e-16, and a change to them shows nothing. Five hand mutants
       (a lag of h − 1, one fit for every horizon, lag 1 at every horizon,
       the one-way orders check, a forecast from the origin instead of the
       last reported quarter) all fail a test.
     - Step 6's equivalence test now checks AutoARIMA's terms (`arma` and
       the coefficient names), not its estimates, since the refit's method
       differs.
     - Forecasts far outside the window, mostly at H = 8: AutoARIMA's
       terms are kept, and R7 reports them (spec N7, decided 2026-12-06).
       Keeping the constant on undifferenced orders was measured and
       rejected: it halves the extremes at H = 8 without removing them.

**Checkpoint 2 (the author runs the notebook).** SARIMAX on revenue at
h = 1, Protocol A: MAE against seasonal naive and with growth, the HLN-DM
p-value, and the order distribution. This is the exit criterion on one target,
early.

- *Done 2026-12-07* (notebook section 2). Orders chosen on the quarters up to
  2017-12-31; 956 rows, no missing predictions; 64 s, order search included.
  Checkpoint 1 reran with the same MAEs and rows.

  | Against | SARIMAX MAE | Baseline MAE | Change | p, one-sided (two-sided) | Beats |
  |---|---|---|---|---|---|
  | Seasonal naive (R8) | 0.0812 | 0.0906 | −10.4 % | 0.026 (0.052) | yes |
  | Seasonal naive with growth | 0.0812 | 0.0574 | +41.5 % | 1.000 | no |

  - R8 is met on revenue, but only on the one-sided test. SARIMAX is the
    worst of the four models: ETS 0.0495, AutoARIMA 0.0504, Theta 0.0522.
  - The loss to seasonal naive with growth is broad: it wins on 20 of 60
    companies, 39 % of the rows and 1 of 16 origins; median error 0.049
    against 0.030. GE has the 8 largest errors (forecasts about 1.3 log
    points too high); without GE the MAE is 0.070.
  - By sector against seasonal naive: Industrials +44 % (GE),
    Consumer Cyclical +2 %, the other seven better (Energy −44 %).
  - Orders: 37 distinct over 60 companies; the random walk (0,1,0) is the
    most common, on 10.
  - statsmodels cross-check (N7) on all 956 forecasts: distance from
    statsforecast's a median 0.8 % of the window's range, 90th percentile
    9 %, largest 39 %. Full histories agree more closely than N7's short
    windows (median 4 to 8 %).
  - **Attribution of the gap to AutoARIMA** (scratch run, 2026-12-07).
    Each variant changes one thing; the test rows are scored, so this is
    R8's evidence only, not a basis for changing the model.

    | Variant | MAE | Median | Without GE |
    |---|---|---|---|
    | A: SARIMAX (order searched with regressors, frozen; regressors in refits) | 0.0812 | 0.0494 | 0.0695 |
    | B: A's order, refit without regressors | 0.0810 | 0.0459 | 0.0669 |
    | D: order searched without regressors, frozen | 0.0587 | 0.0361 | 0.0578 |
    | C: AutoARIMA, searched at every origin | 0.0504 | 0.0314 | 0.0491 |

    - Regressors in the refit (A → B): nothing pooled; B wins on 42 of 60
      companies and its median is 7 % lower.
    - Searching the order with the regressors (B → D): about 72 % of the
      gap. Only 18 of 60 orders match; GE's error falls from 0.91 to 0.11.
      Consistent with N7's known limit: AICc drops the difference or the
      constant and the regressors carry the level.
    - Freezing the order at 2017-12-31 (D → C): about 27 % of the gap; C
      wins on 36 of 60 companies.
    - The 72 % attribution and N8's calibration table predate R1 and R2 of
      the [NB03 remediation](nb03-remediation.md). The corrected N8 pair's
      test-row results are the evidence for the comparison after those
      changes.
  - *Decided 2026-12-07 (spec N8):* R5 stays the registered SARIMAX; two
    models are added beside it, SARIMAX on the univariate order and its
    reference, the same order without regressors (step 7b). The
    calibration-origin check is in N8.

7b. **N8's two models.** `StatisticalModel` gains a SARIMAX on the
    univariate order and an ARIMA on the same frozen order. `OrderSelection`
    searches with or without the regressors; the refits add them for the two
    SARIMAX models only. Both are scored wherever SARIMAX is (R4, A1).
    - *Tests:* the univariate search reads no regressor (scrambling them
      changes no order); the frozen-order ARIMA reads no regressor
      (scrambling them changes no forecast); SARIMAX on the univariate order
      reads the origin's macro values at every horizon; the three
      frozen-order models require orders and the others refuse them.
    - *Done 2026-12-07, calibration-origin check* (scratch run, spec N8):
      on revenue at h = 1, 2019-Q2 to 2022-Q1, the univariate order beats
      R5's by 10 % (p = 0.001), and adding the regressors to it costs 12 %
      (better on 7 of 60 companies).
    - *Done 2026-12-07:* `StatisticalModel.SARIMAX_UNIVARIATE_ORDER` and
      `ARIMA_FROZEN_ORDER`; `REGRESSOR_USE` in `sarimax.py` says where each
      frozen-order model reads the regressors (search, refits).
      - `OrderSelection.order(..., model=)`: the two univariate models share
        one search per company, target and H, on the series alone (no
        quarter trimmed); SARIMAX keeps its own.
      - Without regressors the refit passes a zero-column `X`, which
        statsforecast fits as none (checked against no `X`: identical).
        The frozen-order ARIMA still fits once per horizon, like SARIMAX:
        one cache rule, 20 ms a refit.
      - *Tests:* the univariate order is AutoARIMA's on the series alone
        (red: the search used the regressors); the univariate models share
        one search; orders go to the three frozen-order models alone (red);
        the frozen-order ARIMA reads no regressor (red). Step 7's SARIMAX
        tests now run over the new models: the target, fits per horizon,
        the origin's macro values (the two regression models), look-ahead,
        a series ending before the origin, non-finite forecasts. Two hand
        mutants fail them: SARIMAX on the univariate order refitting
        without regressors (5 tests), the frozen-order ARIMA searching with
        them (1 test).
      - Notebook: the two `orders.order` calls pass `model=`; outputs kept.

### Phase 3 — Full run, reports and records

8. **Minimum viable H** (`viability.py`, R7). From pooled Protocol B tables
   of a model and of seasonal naive: the smallest H in {8, 12, 20, 40} at
   which, at every horizon, the model has no missing prediction and its MAE
   is no greater than seasonal naive's; else "none".
   - *Tests:* a table where H = 12 qualifies but 8 does not; missing
     predictions at one horizon disqualify an H; no qualifying H gives
     "none".
   - *Done 2026-12-07:* `minimum_viable_history(model, seasonal_naive,
     histories=)` in `viability.py`; the histories come from
     `EvaluationSettings.histories`, and "none" is `None`.
     - Seasonal naive's rows name the horizons each H must pass: a model
       with no score at one of them fails that H, and so does an H
       seasonal naive has no score for.
     - *Tests:* H = 12 is the smallest matching seasonal naive at every
       horizon; one worse horizon, a missing prediction, a horizon without
       scores and an H without seasonal naive's scores each disqualify
       H = 8; none qualifying gives None. Four failed on the stub. Five
       hand mutants fail them: ignoring missing predictions, an inner join,
       an unscored H counted viable, the largest H as a fallback, and a
       strictly lower MAE.
9. **Model store** (`model_store.py`, R9). `save` and `load` by notebook,
   family, variable and horizon. ETS, Theta and AutoARIMA serve every horizon
   from one fit, so their four files hold the same fits; the name keeps the
   master plan's rule.
   - *Test:* a save-and-load round trip under a temporary
     `LOCAL_MODELS_DIRECTORY` (local-models plan, step 5).
   - *Done 2026-12-07:* `ModelStore` in `src/app/data/model_store.py`
     (`save`, `load`, `path_for`), container provider `model_store` under
     `LOCAL_MODELS_DIRECTORY / "trained"`.
     - The variable in the name drops `_usd_m`, as W&B's run names do
       (`tracking.run_name`): `model_ets_revenue_h1.joblib`.
     - *Tests:* fitted statsforecast models saved per ticker load back and
       forecast the same; the file has the master plan's name (red: the
       stub saved nothing); the container's store lives under the setting
       (a mutant without `trained/` fails it).
     - Step 8's `viability.py` moved to `services/evaluation/`, where this
       plan's layout puts it for NB04–NB07.
10. **Notebook** `03_statistical_models.ipynb`, replacing the TODO cells
    (the checkpoints now in `03a_statistical_checkpoints.ipynb`):
    - Setup: frozen inputs, provenance, kernel-freshness check (as NB02).
    - Filled quarters per company (R3).
    - The full run: 6 models × 4 targets × h = 1 to 4 × both protocols; twice,
      with new forecasters; `assert_frame_equal` on the records (A4).
    - Missing predictions per model, target, protocol and H (A2).
    - Exit table (R8, A5): SARIMAX against seasonal naive at h = 1, Protocol
      A, per target, with the verdict; where SARIMAX loses, its error by
      sector and the selected orders. N8's two models beside it, with the
      regressors' contribution (SARIMAX on the univariate order against
      the frozen-order ARIMA); the verdict stays R5's SARIMAX's.
    - Minimum viable H per model and target (R7, A6).
    - Iterated models' error growth with h against the baselines' (N5, "to
      check").
    - Records to the results store; NB02's records re-read and compared with
      their fingerprint (A7).
    - W&B: one run per target and protocol, `nb03-statistical-{variable}-{A|B}`,
      with the NB02 tables and figures; final fits saved by the model store
      and logged as `model_{family}_{variable}_h{h}` artifacts (R9).
    - *Written 2026-12-07; the author's smoke run is next.* The full run is
      hours of fitting, so a mistake found late must not cost all of it:
      - `SweepStore` (`src/app/data/sweep_store.py`) saves each piece, one
        model on one target, as it finishes, under
        `data/sweeps/nb03/{smoke|full}-{commit}/run{1,2}/`, and loads it on a
        rerun. A piece is renamed into place only once written whole.
        *Tests:* a finished piece is read back, not rerun; pieces are kept
        apart by name; a piece that fails to save is rerun. Red on the
        stub, which always ran; mutants writing in place and ignoring the
        name fail them.
      - AutoARIMA fits each origin's companies on joblib's worker pool,
        which starts once and is reused: 6 s per origin against 18–22 s with
        StatsForecast's own pool, which restarts every call (12 s). ETS and
        Theta stay in one process. The frozen-order refits take 0.64 s per
        origin for 60 companies, so they stay serial. *Test:* AutoARIMA added
        to the arm-target test, a characterization test that passed before
        the change; a mutant giving every worker the same companies fails it.
      - `StatisticalForecaster.final_fits()`: every company fitted at its
        last reported quarter (R9). *Tests:* ETS's and AutoARIMA's final
        fits forecast the next quarter of exact seasonal growth; the
        frozen-order models refit the selected order, with the regressors
        their refits read; a company too short has none. Red on a stub
        returning nothing; mutants fitting a quarter short, dropping the
        regressors, or searching afresh fail them.
      - `WandbRun.log_model`, an artifact of type "model".
      - In `services/evaluation/`, so the notebook keeps thin cells and
        NB04–NB07 reuse them:
        - `evaluate_horizons` (`sweep.py`) yields Protocol A's evaluation,
          then Protocol B's, at each horizon, from one forecaster's copies;
          `BaselineForecaster.for_task` lets seasonal naive run through it.
        - `compare_errors` (`comparison.py`): both pooled MAEs and the HLN
          Diebold–Mariano test, one-sided for the first model, as
          `ErrorComparison` (R8). statsmodels' test is two-sided only, so
          the one-sided p is scipy's Student's t at the same degrees of
          freedom. *Tests:* half the two-sided p when the model errs less;
          a mutant ignoring significance and one taking the wrong tail fail.
        - `metric_tables` and `log_evaluation_run` (`reporting.py`): NB02's
          labelled tables and W&B figures, which pylint found repeated.
      - The checkpoints moved, outputs intact, to
        `03a_statistical_checkpoints.ipynb`: together with the full run, the
        notebook exceeded pylint's 600 lines (decided with the author).
      - `SMOKE = True` runs three companies of one sector on revenue, all six
        models, and stops before the results store, W&B and the model
        store. It times each model and estimates the full run. A dry run of
        the cells as a script (scratch folders, W&B offline) estimated at
        most 4.5 h per run; AutoARIMA's share is overestimated.
      - A4's second run covers every target (`REPEATED_VARIABLES`, decided
        with the author 2026-12-07): the signed targets take another code
        path (additive ETS, revenue-scaled arm).
    - *Done 2026-12-08:* run `run-d1f9…` at `f6280f8`, about 3 h 45 min per
      run; A1, A2, A4, A7 pass. SARIMAX beats seasonal naive on revenue only
      (p = 0.026); ETS is the best model. Results, the reasons R8 asks for,
      and three failed maximum-likelihood fits that statsforecast returns
      without raising (spec R6 does not catch them; open item): see
      `docs/notes/nb03-results-and-model-comparison.md`.
11. **Thesis** (`docs/plans/thesis-update.md`, a new round). After the
    author's run of step 10:
    - Metodología: a section on NB03 after `sec:arnes`. The four models, the
      per-company fits, SARIMAX's lagged regressors, the order chosen once
      and refit by maximum likelihood, the minimum viable H, and the
      deviations from statsforecast's defaults (N5, N6, N7).
    - Resultados: `sec:res-nb03`, with the exit table (R8), missing
      predictions (A2), minimum viable H (R7), and the selected orders.
    - The upstream work (N6, N7) under "Trabajos presentados vinculados con
      el trabajo final" or "Contribuciones principales": issue #1371 and
      PR #1372, and the `arCheck` defect already fixed on statsforecast's
      main branch (`e501f7d`, PR #1212). State what the thesis reported and
      what others fixed; claim no authorship beyond that.
    - `references.bib`: statsforecast, Hyndman and Khandakar (2008) for the
      automatic ARIMA, the ETS and Theta sources, and Marcellino et al.
      (2006), which the spec cites (N5) and the bibliography lacks.
    - *Done 2026-12-09:* all four items, plus Theta in `tab:notebooks`, the
      "nada que seleccionar" claim, and ARIMA dropped from the models that
      predict a transformed change. Round log: `docs/plans/thesis-update.md`,
      2026-12-09; thesis edits in its commit `53e3a4f`.

## Verification

- `uv run poe check` green.
- The author runs the notebook end to end. A1–A7 hold; the cells assert what
  can be asserted (A2's 1 % bound, A4, A7).
- `git diff nb02-v1.1.0 -- src/app/services/evaluation` shows only the new
  `viability.py`. *Did not hold (2026-12-09):* NB03 also added
  `comparison.py`, `reporting.py`, `sweep.py` and
  `BaselineForecaster.for_task`, all additions, none edited. Recorded as
  `nb02-v1.2.0` (NB02 plan, step 18).
- `git status` shows nothing under `models/` but `README.md`.
