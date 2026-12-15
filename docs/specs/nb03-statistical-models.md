# NB03 — Statistical models

## Problem

The thesis commits to ARIMA/SARIMA (decision D26). NB03 scores the classical
per-company models (ETS, Theta, AutoARIMA with seasonal orders, and SARIMAX
with macro regressors) through the frozen NB02 harness (`nb02-v1.1.0`), on
the four targets and both protocols. These are the first models that have to
beat the NB02 baselines.

Exit criterion (master plan, NB03): **SARIMAX beats seasonal naive on
Protocol A at h = 1, or a documented reason why not.**

## Facts

Measured on the frozen data (`thesis_2026-10-30`, 60 companies, 81 quarters
each), 2026-11-18.

- **History.** Every company has 74 to 81 reported quarters of each target
  (median 81), so every Protocol B history H ∈ {8, 12, 20, 40, all} exists
  for every company.
- **Interior gaps.** Seven companies have 1 to 3 unreported quarters inside a
  series. ARIMA and ETS need a gap-free series. Fitting only the quarters
  after the last gap would keep:

  | Company | Gap | Reported before | Reported after |
  |---|---|---|---|
  | BBY | 2006-Q4 | 2 | 78 |
  | TSLA | 2007-Q2, Q3, 2008-Q2 | 3 | 72 |
  | F (EBITDA only) | 2008-Q1, 2009-Q1 | 5 | 69 |
  | BMY | 2008-Q4 | 10 | 70 |
  | ABT | 2012-Q4 | 26 | 54 |
  | HON | 2025-Q3 | 77 | 3 |
  | OXY | 2025-Q4 | 78 | 2 |

  HON's and OXY's gaps fall inside Protocol A's test period.
- **Signed targets.** Quarters at or below zero, of 60 companies and about
  4,860 company-quarters:

  | Target | Companies with at least one such quarter | Such quarters, all companies |
  |---|---|---|
  | Revenue | 0 | 0 |
  | Operating income | 37 | 203 |
  | EBITDA | 28 | 95 |
  | Free cash flow | 49 | 678 |

  The extreme is DUK's free cash flow: 58 of 81 quarters at or below zero.
- **Macro.** The ten macro columns (D24) have no missing values.
- **statsforecast 2.1.1** (`season_length=4`), timed on one series each:

  | Model | Full history | H = 8 to 12 |
  |---|---|---|
  | AutoETS | 10 to 46 ms | 5 ms |
  | AutoTheta | 3 to 13 ms | under 2 ms |
  | AutoARIMA | 330 to 630 ms | 60 to 120 ms |
  | AutoARIMA + 3 regressors | 1,660 ms | — |
  | ARIMA, fixed order + 3 regressors | 47 ms | — |

  All three automatic models fit DUK's free cash flow at every H from 8 to
  all. AutoETS refuses a 4-quarter series ("tiny datasets"). Its smallest
  working length was not searched for: Protocol B's smallest H is 8.
- **Workload.** Protocol A refits at 31 origins per target at h = 4 (16
  reported, 12 calibration, 3 to cover the horizon): 60 × 31 = 1,860 fits per
  model and target if one fit serves h = 1 to 4. Protocol B adds four
  truncated histories, four times that again.
- **The baselines to beat** (NB02, Protocol A, MAE on the error scale): revenue
  0.0574 at h = 1 (seasonal naive with growth) and 0.0906 at h = 4 (seasonal
  naive). Seasonal naive alone is 0.0906 at h = 1 for revenue, 0.0163
  operating income, 0.0164 EBITDA, 0.0200 free cash flow.

## Requirements

### R1 — Through the frozen harness

Every model is scored by the NB02 harness at `nb02-v1.1.0`, unchanged:
splits, error scale, metrics, conformal intervals and the results store. A
model supplies one point forecast per test row and nothing else. The records
carry the harness version, the data freeze, the commit and the run ID.

`nb02-v1.1.0` scores exactly as `nb02-v1.0.0`: on 2026-12-01 its baseline
run matched the committed NB02 records value for value (NB02 plan, step 18).

Amended 2026-12-12 by the [NB03 remediation](nb03-remediation.md):
- The N8 pair was re-run after its R1 and R2. Its records carry
  `nb02-v1.3.0` and run `run-5f15862118424c99b7cf0d52e292e6ca`, at commit
  `ec02062`.
- ETS, Theta, AutoARIMA and R5's SARIMAX keep `nb02-v1.1.0` and run
  `run-d1f95425707e453584aaae0c96ce01d0`.
- `nb02-v1.3.0` changes the harness interface and voids comparisons with a
  missing reference. It scores no published row differently (remediation
  A9).

### R2 — Per-company fits, on the error scale's series

- Each model fits one company's own series, never other companies' quarters
  (they are local models, NB02 R2).
- Revenue is fitted in logs, the scale its errors are measured on (D4, NB02
  R5); the forecast is turned back into a level. Signed targets are fitted in
  levels: their zero and negative quarters rule out logs and multiplicative
  error, trend or season.
- Seasonal period 4 for every model.
- A fit uses only quarters before its origin. Under Protocol B, only the last
  H of them.

### R3 — Gaps

A gap inside the fitted window is filled for fitting only, by linear
interpolation on the fitted scale (log revenue, signed levels). Filled
quarters are never scored and never become test rows. The number of filled
quarters per company is reported.

### R4 — The models

| Model | Specification |
|---|---|
| ETS | Automatic error, trend and season selection by AICc; additive only for signed targets |
| Theta | Automatic Theta variant |
| AutoARIMA | Automatic (p, d, q)(P, D, Q)₄ selection; d ≤ 1 at H = 12 (N6) |
| SARIMAX | AutoARIMA's order, plus macro regressors (R5); refits by maximum likelihood (N7) |
| SARIMAX, univariate order | Search without regressors on R5's search window and at its selection origin. Refit on R5's horizon-specific window with the lagged regressors (N8). |
| ARIMA, frozen order | Share the univariate order. Refit without regressors on the same R5 window, using only quarters with all regressors available at lag h (N8). |

ETS, Theta and AutoARIMA forecast h = 1 to 4 from one fit per origin (the
iterated forecast these models define). That departs from D5 (direct, one
model per horizon), which was written for the pooled ML models.

### R5 — SARIMAX regressors

- **Set.** `gdp_yoy`, `cpi_yoy` and `fed_funds`: demand, prices and rates,
  one each (N1).
- **No future macro.** At horizon h the regressor at quarter t is its value
  at t − h, so every value the forecast needs is known at the origin. Each
  horizon therefore has its own fit.
- **Order chosen once.** The ARIMA order is chosen once per company and
  target, by AutoARIMA with the regressors, on the quarters before the first
  calibration origin. Each origin then refits only the coefficients, by
  maximum likelihood (N7; about 36 ms against 1.7 s for a search). Under Protocol B the order is chosen per company,
  target and H, on the first window, so a new company never borrows an order
  from its full history.
- **One order for every horizon** (decided 2026-12-04). The search uses the
  regressors lagged by one quarter, the newest macro data, and the first
  calibration origin is h = 4's, the earliest of the four, so no horizon
  refits an order chosen on quarters after its own first origin. Each
  horizon refits that order with its own lag. One search per company and
  target instead of four.
- The macro columns are final revised values (D13); the look-ahead that
  implies is stated with the results.

### R6 — Every test row gets a forecast

A fit that raises an exception stops the run. A non-finite forecast counts
as a missing prediction under NB02 R4. Missing predictions stay in the scored
rows and are counted per model, target, protocol and H.

A company with fewer quarters in its window than the model can fit is such a
missing prediction, for that company alone: 7 for ETS, 4 for Theta, 1 for
AutoARIMA. statsforecast 2.1.1 raises `NotImplementedError("tiny datasets")`
below these (ETS: n ≤ 2 + 4 even in its simplest form; Theta: n ≤ 3; checked
2026-12-03 on 1 to 7 points), and one such series would abort the fit of
every company at that origin.

### R7 — Minimum viable history (Protocol B)

For each model and target, the minimum viable H is the smallest
H ∈ {8, 12, 20, 40} at which, at every horizon:
1. the model predicts every test row (R6); and
2. its pooled MAE is no worse than seasonal naive's at the same H.

If no H qualifies, the result is "none", stated as such.

### R8 — Exit

Protocol A, h = 1, for each target: SARIMAX's pooled MAE against seasonal
naive's, with the HLN-corrected Diebold–Mariano test (NB02 R9). SARIMAX
"beats" seasonal naive when its MAE is lower and the one-sided p-value is
below 0.05. Revenue is also compared with its baseline to beat, seasonal
naive with growth (0.0574). Where SARIMAX does not beat seasonal naive, the
reason is shown with evidence, for example the error by sector or the
selected orders.

### R9 — Records and tracking

The records go to the NB02 results store (one partition per model), with the
same W&B layout as NB02 (one run per target and protocol). Each family's
final fit, at the last reported quarter for every company, is saved under
`models/trained/nb03/` with the master plan's artifact name and logged to W&B.

### R10 — Reproducible

Two runs give identical records. These models have no random seed; A4
checks that their selection is also free of other run-to-run variation.

## Acceptance

| # | Check |
|---|---|
| A1 | All six models (R4) have records for both protocols, the four targets, h = 1 to 4, and every H |
| A2 | Missing predictions are reported per model, target, protocol and H, and are under 1 % of test rows for ETS, Theta and AutoARIMA |
| A3 | A run against the leakage checks passes: no fit sees a quarter after its origin, and no regressor value after the origin |
| A4 | Two runs give identical records |
| A5 | R8's comparison is reported for the four targets, with the verdict and, where SARIMAX loses, its reason |
| A6 | R7's minimum viable H is reported for each model and target |
| A7 | The baseline records from NB02 are unchanged |

## Out of scope

- Model-native intervals (analytic state-space, `se_mean`). The harness's
  conformal intervals score every model alike. Native intervals can be
  compared in NB08.
- Pooled or hierarchical statistical models, and regressors chosen per
  sector.
- Forecasting the macro regressors themselves.

## Decisions

- **2026-11-18:** statsforecast 2.1.1, as D26 names, added to the
  dependencies.

Accepted 2026-11-19. Each entry gives the reason, the alternative it rules
out, and the evidence.

### N1 — Three macro regressors: `gdp_yoy`, `cpi_yoy`, `fed_funds` (R5)

- **Why.** One regressor for each channel through which the economy reaches
  a company's accounts: demand, prices and the cost of money. The other
  seven D24 columns largely repeat these signals; a few common factors
  carry most of a macro panel's information [`stock2002diffusion`].
- **Rejected: all ten.** The order is chosen on about 50 quarters (81 less
  the 31 Protocol A origins). Ten regressor coefficients plus the ARMA terms
  would leave about four quarters per parameter, and under Protocol B, at
  H = 8, fewer quarters than parameters.
- **Rejected: per sector, from NB01's macro heatmap.** NB01 read every
  quarter, test period included, so a choice made from it would leak test
  information into the model.
- **Limitation.** `cpi_yoy` and `gdp_yoy` are final revised values (D13).
  Inflation forecasts are the most sensitive to revisions
  [`stark2002forecasting`], and predictive content seen in revised data can
  disappear in real time [`croushore2011frontiers`]. The SARIMAX result is an
  upper bound on what these regressors are worth live.

### N2 — Regressors lagged by h, one fit per horizon (R5)

- **Why.** A regression on contemporaneous macro values needs the future
  macro values to forecast with (an ex-ante forecast). Regressing on values
  known h quarters earlier makes every input known at the origin
  [`hyndman2021fpp`, §7.6].
- **Rejected: a fixed lag of 4, one fit for all horizons.** It also avoids
  look-ahead, but at h = 1 it would discard the three most recent quarters
  of macro data, which is where a macro signal should help most.
- **Cost.** Four fits per origin instead of one, at about 47 ms each with the
  order fixed (Facts); 36 ms by maximum likelihood (N7).

### N3 — Gaps filled by linear interpolation, for fitting only (R3)

- **Why.** At most 3 of 81 quarters per series are filled, and never scored.
- **Rejected: fit only the quarters after the last gap.** HON and OXY would
  have 3 and 2 quarters to fit on for the latest test origins, so those
  predictions would be missing, not scored. ABT would lose 26 quarters
  (Facts, interior gaps).
- **Limitation.** A straight line ignores the season, so a filled quarter
  sits between its neighbours rather than on the seasonal pattern. With one
  filled quarter per series in all but two cases, the effect on the fitted
  coefficients is small. It can be checked by comparing those companies'
  errors with the rest.

### N4 — Minimum viable H requires accuracy, not just a fit (R7)

- **Why.** The question Protocol B answers is how much history a new company
  needs before the model is worth using. Seasonal naive is the mandatory
  baseline (D6), so "worth using" means "no worse than seasonal naive". It
  also gives the accuracy-against-history crossover the master plan asks for
  (Appendix F.2, claim e).
- **Rejected: "the smallest H at which every row gets a forecast."** All
  three automatic models already fit at H = 8 (Facts), so that answer would
  be 8 for every model and say nothing.

### N5 — Iterated forecasts for h = 1 to 4, departing from D5 (R4)

- **Why.** ETS, Theta and ARIMA are defined by one equation that is iterated
  forward; a "direct" ETS has no standard form. For autoregressive models on
  macro data, iterated forecasts are generally as accurate as direct ones or
  better, except when the model is badly misspecified
  [`marcellino2006comparison`].
- **Rejected: one fit per horizon, as D5 states.** D5 was written for the
  pooled ML models (NB04), whose source [`bentaieb2012multistep`] compares
  machine-learning strategies. Applying it here would mean inventing
  horizon-specific versions of these models.
- **SARIMAX is a hybrid.** Its regressors are direct, one fit per horizon
  (N2); its ARMA part is still iterated within each fit.
- **To check.** If the iterated models' error grows faster with h than the
  baselines' error, that is the misspecification case above, and it is
  reported.

### N6 — AutoARIMA takes one ordinary difference at most on 12 quarters (R4, R6)

Accepted 2026-12-02.

- **Evidence.** Fitting ETS, Theta and AutoARIMA on every company, origin and
  H of the four targets (40,800 series each), ETS and Theta never failed and
  never returned a non-finite forecast. AutoARIMA raised on 33 series, all at
  H = 12: `resid length (12) must be >= ncond (13)`. As missing predictions
  (R6), revenue at H = 12 would miss 1.25 to 1.36 % of its test rows, above
  A2's 1 %; the other targets 0.10 to 0.42 %.
- **Cause.** A statsforecast bug, not our data. AutoARIMA's search should
  skip a candidate it cannot fit; it skips only on `ValueError`.
  statsforecast 2.1.0 (PR 1073) added a guard for a candidate that needs more
  quarters than the series holds, but it raises `std::logic_error`, which
  reaches Python as `RuntimeError`. Before 2.1.0 the same candidate wrote past
  the end of an array instead. 2.1.1 is the latest release; no issue reported
  it (searched 2026-12-02). Reported 2026-12-03 as issue #1371; PR #1372
  fixes it and awaits review. The cap stays until a release includes it.
- **Why only 12 quarters.** The search caps the orders by length. At 12
  quarters it allows one seasonal and two ordinary differences and lags of
  3 quarters and 1 year: 4 + 2 + 3 + 4 = 13 quarters. Under 9 quarters there
  is no seasonal difference, and from 24 the caps leave room.
- **Why one difference.** Compared on all 16,320 windows of H = 8 and 12:

  | Change at H = 12 | Failures left | H = 12 forecasts changed | H = 8 changed |
  |---|---|---|---|
  | `max_d=1` | 0 | 82 of 8,127 (1.0 %) | 0 (not applied) |
  | `max_P=0` (no seasonal AR) | 0 | 1,500 (18 %) | 0 |

  The 82 changed windows had three differences on 12 quarters, which
  statsforecast itself warns against.
- **Known limit: AICc on short windows** (accepted 2026-12-03). AICc adds
  2k(k + 1) / (n − k − 1) to the AIC, with n the differenced quarters and k
  the parameters. Once k ≥ n − 1 the term changes sign and rewards extra
  parameters. statsforecast guards only n − k − 1 = 0, and R's `forecast`
  uses the same formula unguarded (`newarima2.R` line 1247, `ets.R` line 759,
  at commit `9064461`), so this is the method, not a port bug. Checked
  2026-12-03:

  | Window | Model chosen | n − k − 1 | AIC | AICc |
  |---|---|---|---|---|
  | The 12 quarters that raised, with `max_d=1` | (1,1,3)(1,1,1)₄ | −1 | 0.02 | −111.98 |
  | Their first 10 quarters | (2,1,2)(0,1,0)₄ | −1 | 1.94 | −58.06 |
  | An 8-quarter window (`EIGHT_QUARTERS` in the tests) | (0,2,0)(0,0,0)₄ | 4 | −17.08 | −16.08 |

  The 12-quarter model fits 7 parameters on 7 differenced quarters and wins
  on the sign change, not the fit; its forecast is finite. ETS selected
  3-parameter models on the same windows. Not corrected: R7 already rejects
  an H whose MAE is worse than seasonal naive's, so short-window AutoARIMA
  shows as "not viable" rather than hidden. Revisit if R7 rejects AutoARIMA
  at H = 12 or 8 while ETS and Theta qualify: cap the orders so k < n − 1, or
  select by BIC there.
- **Rejected: missing predictions.** Breaks A2 for revenue.
- **Rejected: statsforecast 2.0.3.** Its out-of-bounds write is worse than the
  error.
- **Revisit** when statsforecast skips the candidate: the cap is then removed,
  and the 82 forecasts return to plain AutoARIMA's.

### N7 — SARIMAX refits by maximum likelihood, not CSS-ML (R5, R6)

Accepted 2026-12-06.

- **Evidence.** The order search and every refit were run on every company,
  target, H, origin and horizon: 1,200 searches and 163,200 refits. With
  statsforecast's default method (CSS-ML), no search failed, but 4,384
  refits raised `ValueError: zero-size array to reduction operation
  minimum` and 23 gave non-finite forecasts. Share of refits raising, by H:
  8, none; 12, 9.8 %; 20, 1.9 %; 40, 1.1 %; full history, 0.6 %. The same
  windows fail without the regressors.
- **Cause.** CSS-ML takes its starting point from a conditional sum of
  squares (CSS) fit. On these windows the CSS estimate is non-stationary
  (on AAPL's 12 quarters to 2020-Q3, ar1 = −1.035). R rejects such a start
  ("non-stationary AR part from CSS"). statsforecast 2.1.1 ports the check
  with `np.argmax`, which finds the first non-zero coefficient of
  (1, −φ) instead of the last, so the check always passes. Maximum
  likelihood then maps |φ| > 1 to NaN, every residual is NaN, and the fit
  raises. A statsforecast bug, not our data: fixed on its main branch by
  `e501f7d` (PR #1212, 2026-09-03), not yet released. With the fix,
  CSS-ML would raise R's error on the same windows; it still would not fit
  them.
- **Decision.** Refits use `method="ML"`, which needs no CSS start: its
  parameterisation admits only stationary models. Run on the same 163,200
  refits (2026-12-06): none raised, 7 non-finite (missing predictions,
  R6). On 255 windows where both methods fit, the forecasts differ by a
  median 1.5 % of the series' range (90th percentile 22 %). ML is faster:
  36 ms per refit against 121 ms. The order search keeps AutoARIMA's
  default, so a refit has AutoARIMA's terms but not its exact estimates.
- **Cross-check.** statsmodels' `SARIMAX` fitted 299 of 300 sampled failing
  windows and gave the same extreme forecasts as ML below. Its forecasts
  differ from statsforecast's ML by a median 4 to 8 % of the range (90th
  percentile 42 %): on 8 to 20 quarters the likelihood is too flat for two
  optimisers to agree. Report this with the results.
- **Rejected: missing predictions.** About 10 % of the rows at H = 12; R7
  could never accept that H.
- **Rejected: CSS alone.** It fits every window, but its forecasts explode:
  on the 4,361 failing refits, a median 1.35 times the series' range away
  from the last quarter, and up to 492 times.
- **Rejected: a new search where a refit fails.** Every row gets a
  forecast, but R5's single order no longer holds, and it adds about 2.5 h
  per run.
- **Rejected: statsmodels, pmdarima or skforecast's `Sarimax`.** All three
  estimate with statsmodels' state-space model: the same method as ML,
  about 10 times slower (351 ms per refit), and a second ARIMA
  implementation beside AutoARIMA's. skforecast's `Arima` (a numba port,
  0.27.0) adds three dependencies and was not measured.
- **Known limit: forecasts far outside the window** (accepted 2026-12-06).
  Share of ML refits whose forecast lies more than 10 times the series'
  range from its last quarter, by H: 8, 2.5 %; 12, 20 and 40, 0.1 % or
  less; full history, none (1 of 32,636 beyond twice the range). In 99.2 %
  of them a regressor at the forecast quarters lies outside its range in
  the fitted window, and CSS-ML gives the same forecast on 848 of the 886:
  the model causes them, not the estimator. A second cause: on short
  windows AICc drops the constant (233 of the 1,200 orders are undifferenced
  without one, 68 % of the orders at H = 8), and the regressors then carry
  the level.
  - *Decision:* AutoARIMA's terms are kept as chosen. Short-window SARIMAX
    shows in R7 as "not viable" rather than being repaired, as N6 does for
    AutoARIMA; with three regressors on 8 quarters this is N1's
    parameter shortage, reported as a result.
  - *Rejected: keep the constant whenever an order has no difference.*
    Measured on the 233 orders it changes (31,688 refits): at H = 8, the
    refits beyond 10 times the range fall from 2.5 % to 1.2 % and the
    largest distance from 432 to 42; at H = 12 and 20 almost nothing
    changes; at full history 4 refits pass 10 times instead of 1. It halves
    the extremes without removing them, since extrapolated regressors
    remain, and adds a rule on top of AutoARIMA's choice that the results
    would have to defend. Chosen on this measurement, not on test-row MAE,
    which would select on the test data.
- **Revisit** when a statsforecast release includes `e501f7d`: CSS-ML would
  then fail with R's message instead of a crash; ML stays.

### N8 — A SARIMAX on the univariate order, beside R5's (R4, R5, R8)

Accepted 2026-12-07, after Checkpoint 2 had scored SARIMAX on the test rows.

- **Why.** The thesis asks whether macro data improves on a univariate
  model. R5's SARIMAX differs from AutoARIMA twice: its order is searched
  with the regressors, and its refits use them. A comparison with
  AutoARIMA cannot tell the two apart. Two models added to R4 can:
  - *SARIMAX, univariate order*: AutoARIMA searches the order without the
    regressors, on R5's window and selection origin; the refits add the
    regressors, as R5's do (lag, maximum likelihood, N7).
  - *ARIMA, frozen order*: the same order, refit without regressors.
  The two differ only by the regressors, so their gap is what macro data
  adds to the forecast.
- **The reason is the design, not the score.** It holds whatever the
  numbers show, and it is recorded before the new models are scored.
- **Order of events.** Checkpoint 2 showed on the test rows that searching
  the order with the regressors accounts for about 72 % of SARIMAX's gap to
  AutoARIMA (plan, Checkpoint 2). Choosing a model on that would select on
  the test data. So:
  - R5's SARIMAX stays the registered model: R8's verdict is its verdict.
  - The two models of this decision are reported beside it, for every
    target, protocol and H, whatever their results; never in its place.
- **Historical evidence.** The calibration table below and Checkpoint 2's
  72 % attribution were measured before R1 and R2 of the
  [NB03 remediation](nb03-remediation.md) aligned the refit and search
  windows for the N8 pair. The corrected pair's test-row results are the
  evidence for the remediated comparison.
- **First evidence outside the test rows.** Before the full run, the three
  are compared on revenue at h = 1 on the calibration origins, which are
  refit but never scored (2019-Q2 to 2022-Q1, 720 rows, none missing;
  orders chosen on quarters up to 2017-12-31). Measured 2026-12-07:

  | Model | MAE | Median |
  |---|---|---|
  | SARIMAX (R5) | 0.1183 | 0.0670 |
  | SARIMAX, univariate order | 0.1065 | 0.0614 |
  | ARIMA, frozen order | 0.0952 | 0.0589 |
  | Seasonal naive | 0.1570 | 0.0985 |
  | Seasonal naive with growth | 0.1022 | 0.0502 |

  - The order searched without the regressors is better outside the test
    rows too: SARIMAX on it beats R5's by 10 % (one-sided HLN-DM
    p = 0.001).
  - The regressors make the forecast worse: SARIMAX on the univariate order
    is 12 % behind the same order without them, better on 7 of 60
    companies (one-sided p that it is better: 0.92). This window holds
    2020's GDP swings, where macro data had the most to offer.
  - Neither result changes the decision above: both models are scored in
    the full run and reported as stated.
- **Corrected test-row results** (run `run-5f158621…`, 2026-12-12; Protocol
  A). The univariate SARIMAX is never significantly better than the frozen
  ARIMA:

  | | Revenue | Operating income | EBITDA | Free cash flow |
  |---|---|---|---|---|
  | MAE h = 1, univariate SARIMAX | 0.0611 | 0.0136 | 0.0772 | 0.0198 |
  | MAE h = 1, frozen ARIMA | 0.0602 | 0.0134 | 0.0131 | 0.0197 |
  | p, SARIMAX better, h = 1 | 0.71 | 0.69 | 0.84 | 0.59 |
  | p, ARIMA better, h = 4 | 0.057 | **0.034** | **0.024** | 0.054 |

  - p is one-sided HLN–DM. At h = 4 the regressors make the forecast
    significantly worse on two targets.
  - **EBITDA h = 1 is one failed fit, reported as is.** BMY, origin
    2024-Q1: the fit with regressors ends on the boundary (ar1 = −1,
    ar2 = ar3 = sar1 = 1, σ² = 1.1 × 10¹³). It forecasts −2,753,829 USD m
    against an actual 5,180, which is 82 % of the cell's error. Without that
    row the MAE is 0.0136. The same order without regressors, and the
    original order with them, forecast 4,065 and 3,852. It is a third
    estimator failure, beside N6 and N7: finite, so R6 does not count it as
    missing.
- **Rejected: replacing R5's search.** It is what the test rows favour,
  hence the one change they cannot justify.
- **Rejected: AutoARIMA as the reference.** It also searches its order at
  every origin, a second difference from SARIMAX on the univariate order.
