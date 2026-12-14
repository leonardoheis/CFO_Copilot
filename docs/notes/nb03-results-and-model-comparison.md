# NB03 results: which statistical model wins, and why

Run `run-d1f95425707e453584aaae0c96ce01d0`, commit `f6280f8`, data freeze
`thesis_2026-10-30`, harness `nb02-v1.1.0`; finished 2026-12-08. Spec
`docs/specs/nb03-statistical-models.md`, plan
`docs/plans/nb03-statistical-models.md`. Numbers below come from the stored
records (`data/results/`) and the notebook's outputs. Sections 4 and 5 add
analysis run on the same records outside the notebook (2026-12-08); the
failed-fit count in 4.3 refits the stored windows.

**The N8 pair was re-run on 2026-12-12** (run `run-5f15862118424c99b7cf0d52e292e6ca`,
`nb02-v1.3.0`), after the [NB03 remediation](../specs/nb03-remediation.md)
aligned its windows. Sections 3 to 6 keep the original run's numbers for the
pair; section 10 gives the corrected ones. Sections 1 and 5.4 state the
corrected conclusions.

## 1. The answer in five lines

1. **ETS is the best model so far.** Lowest Protocol A error in 12 of the 16
   target × horizon cells, second in the other 4, and the cheapest model after
   Theta. Theta and AutoARIMA are statistically tied with it on most targets.
2. **At h = 1 the three automatic models beat every baseline** on every
   target, significantly (one-sided HLN–DM, p < 0.05), including revenue's
   hardest baseline, seasonal naive with growth.
3. **At h = 4 no model beats seasonal naive** on any target. The statistical
   models' edge is a short-horizon edge.
4. **The registered SARIMAX is the weakest statistical model.** It meets the
   exit criterion on revenue only (p = 0.026 one-sided, 0.052 two-sided). On
   the other three targets its MAE is slightly lower than seasonal naive's,
   but not significantly.
5. **The macro regressors add nothing.** With the order held fixed, adding
   GDP, CPI and the fed funds rate never improves the forecast, and at h = 4 it
   makes it significantly worse on two of four targets (corrected pair,
   section 10; three in the original run).

## 2. How the experiment works (what you must be able to explain)

### 2.1 Data and targets

- 60 US listed companies, 81 quarters each (2006 to 2026-Q1), frozen as
  `thesis_2026-10-30` so every run reads identical inputs.
- Four targets: revenue, operating income, EBITDA, free cash flow. Revenue is
  always positive; the other three can be zero or negative (signed), which
  rules out logs and multiplicative models for them.

### 2.2 The error scale: why every MAE here is a small number

Errors from different companies must be comparable: a USD 1 bn miss on Apple
is not a USD 1 bn miss on a utility. The harness puts every forecast on one
**error scale** per target before scoring:

- **Revenue: log level.** An MAE of 0.0495 means a typical miss of about
  5 % of revenue.
- **Signed targets: level ÷ the company's trailing four-quarter revenue at
  the origin.** An MAE of 0.0121 for operating income means a typical miss
  of about 1.2 % of a year's revenue.

The same scale is used for every model, baseline and protocol, so all MAEs
for one target are comparable. They are not comparable across targets.

### 2.3 Protocol A: the main test (rolling origin)

- The forecaster stands at an **origin** quarter, sees only quarters up to
  it, and forecasts 1 to 4 quarters ahead (h = 1 to 4).
- 16 scored origins per horizon (h = 1: 2022-Q2 to 2026-Q1), each with up to
  60 companies: about 955 scored forecasts per model, target and horizon.
- Before them, 12 **calibration** origins are forecast but never scored; their
  errors size the prediction intervals (2.6).
- Every model refits at every origin. Nothing after the origin is read: the
  harness checks this, and the tests prove it for each model (spec A3).

### 2.4 Protocol B: how much history does a new company need?

Each company is held out in turn, and its model sees only its last
H ∈ {8, 12, 20, 40} quarters (plus "all"). The **minimum viable H** is the
smallest H at which the model forecasts every row and is no worse than
seasonal naive **at every horizon h = 1 to 4** (spec R7).

### 2.5 The models

| Model | What it does | Refit at each origin |
|---|---|---|
| Seasonal naive | Same quarter last year | — |
| Seasonal naive with growth | Same quarter last year × last year's growth | — |
| Naive, drift | Last quarter; last quarter plus average change | — |
| ETS | Exponential smoothing; error, trend and season chosen by AICc | Full search |
| Theta | Theta method (a damped trend plus a smoothed level), variant chosen automatically | Full search |
| AutoARIMA | ARIMA(p,d,q)(P,D,Q)₄ chosen by AICc | Full search |
| SARIMAX (registered, R5) | Order searched **with** GDP, CPI, fed funds, once, on data to 2017-Q4; then coefficients refit with the regressors | Coefficients only |
| SARIMAX, univariate order (N8) | Order searched **without** regressors, once; refit **with** them | Coefficients only |
| ARIMA, frozen order (N8) | The same order, refit **without** regressors | Coefficients only |

The last two exist to isolate one question: **does macro data help?** They
share the same order and differ only in the regressors, so their difference
is exactly what the regressors add. Comparing SARIMAX with AutoARIMA could
not answer it: they differ in three things at once (regressors in the search,
regressors in the fit, a frozen order).

Regressors at horizon h are lagged by h, so every macro value a forecast uses
is known at the origin (no look-ahead). They are final revised values, which
real-time forecasters would not have had: the SARIMAX result is an upper
bound on what these regressors are worth.

### 2.6 Prediction intervals

Every model gets the same **conformal** interval: the calibration origins'
errors, scaled per company, give the 80 %, 90 % and 95 % bands. So intervals
differ between models only because their errors differ. A good model has
coverage near the nominal level and narrow bands.

### 2.7 Significance: the Diebold–Mariano test

Two models' MAEs can differ by luck. The **Diebold–Mariano test** (with the
Harvey–Leybourne–Newbold small-sample correction) asks whether the per-origin
difference in MAE is consistently on one side.

- The companies at one origin share the same economy, so they are averaged
  first: the test sees **16 observations, one per origin**, not 955. This is
  the honest unit, and it makes the test strict: 15 degrees of freedom.
- **One-sided** p: the chance of seeing an edge this large for the first model
  if the two were equally accurate. Below 0.05, the first model "beats" the
  other.
- "Not significant" does **not** mean "equal": with 16 origins the test
  cannot detect small differences.

### 2.8 What was fixed in advance

The exit criterion (R8: SARIMAX against seasonal naive, Protocol A, h = 1), the
models, the regressors and the viability rule were written before the test
rows were scored. The pairwise comparisons in section 5 were not: they are
descriptive, and with 90 tests per table a few p < 0.05 would appear by
chance. Quote them as supporting evidence, not as new findings.

## 3. Did the run do what it should? (acceptance)

| Check | Result |
|---|---|
| A1, every model, target, protocol, horizon, H | Yes: 45,888 Protocol A and 229,440 Protocol B records per model |
| A2, missing predictions under 1 % | Yes. ETS, Theta, AutoARIMA: none. SARIMAX: 1 row at h = 4 on revenue (F, 2022-Q4) and 1 on EBITDA (BMY, 2024-Q2), plus 3 in Protocol B; univariate-order SARIMAX: 1 in Protocol B |
| A3, no look-ahead | Covered by the test suite (steps 4, 5, 7, 7b), not re-checked in the notebook |
| A4, two runs identical | Yes: 1,651,968 records equal value for value, all four targets |
| A5, exit table | Reported (section 5.4) |
| A6, minimum viable H | Reported (section 5.6) |
| A7, NB02's baseline records unchanged | Yes, fingerprint equal before and after the store |

Run time per run (minutes, the four targets): AutoARIMA 80, SARIMAX 52,
univariate-order SARIMAX 44, frozen-order ARIMA 23, ETS 12, Theta 8,
seasonal naive 5. About 3 h 45 min per run.

## 4. The two anomalies in the error-growth table (N5)

The N5 cell divides each model's MAE at h = 2 to 4 by its MAE at h = 1. Two
values stood out for the univariate-order SARIMAX, ×10.2 at h = 2 on free
cash flow and ×4.6 at h = 3 on EBITDA, while every other model stayed between
×1.0 and ×1.4. SARIMAX showed NaN at h = 4 on EBITDA (and on revenue).

### 4.1 The NaN: a missing prediction, by design

SARIMAX has one missing prediction at h = 4 on EBITDA (BMY, origin 2024-Q2)
and one on revenue (F, 2022-Q4): their refits returned a non-finite forecast,
which spec R6 counts as missing. The harness then reports the cell's MAE as
NaN rather than an average over fewer rows (NB02 R4), so no model can look
better by dropping its hardest rows. Nothing is wrong. Over the other rows
the MAE is 0.0225 (EBITDA) and 0.1404 (revenue).

### 4.2 The jumps: three failed fits, one row each

Each jump is one or two forecasts out of about 955:

| Target, h | Company, origin | Actual | Forecast | Error | Share of the cell's total error |
|---|---|---|---|---|---|
| Free cash flow, h = 2 | GIS, 2025-Q2 | USD 676 m | USD 3.4 **trillion** | 174.6 | 90 % |
| EBITDA, h = 3 | TSLA, 2023-Q4 | USD 3.8 bn | USD 2.5 trillion | 26.2 | 72 % (both rows) |
| EBITDA, h = 3 | TSLA, 2022-Q4 | USD 2.7 bn | USD −1.3 trillion | 16.1 | |

Without them the cells are normal: free cash flow at h = 2 has an MAE of
0.0206 (×1.03 of h = 1), EBITDA at h = 3 0.0180. The same model at the same
origin but another horizon (each horizon is its own fit, N2) is fine, and so
are the other five models.

**Cause: the maximum-likelihood fit failed and statsforecast returned it
anyway.** Refitting these windows reproduces them exactly:

- The log-likelihood is NaN: the optimiser diverged.
- The coefficients sit on the boundary (AR terms of exactly +1 and −1,
  seasonal AR −2) and the regressor coefficients are enormous (GIS: −344,780
  per point of the fed funds rate; TSLA: −624,154 per point of CPI).
- The regressor values at the forecast quarters are inside the range of the
  fitted window, so this is **not** the extrapolation case N7 described.
- The same window refit without regressors, or the same company one origin
  earlier or later, gives sensible coefficients and forecasts.

statsforecast raises nothing and the forecast is a finite number, so R6
(missing = raised or non-finite) does not catch it. It is a third estimator
failure, beside N6 and N7.

### 4.3 How often does it happen?

Every Protocol A refit of the three frozen-order models was repeated and its
log-likelihood checked (45,888 refits, 2026-12-08):

| Model | Refits with regressors | Failed likelihood | Of which: missing (non-finite) | Absurd forecast | Plausible forecast |
|---|---|---|---|---|---|
| SARIMAX (registered) | 15,296 | 4 | 2 | 0 | 2 |
| SARIMAX, univariate order | 15,296 | 4 | 0 | 3 | 1 |
| ARIMA, frozen order | none | 0 of 15,296 | — | — | — |

- **Rare:** 8 of 30,592 regression refits (0.03 %).
- **Only with regressors:** the same orders refit without them never failed.
  The regressors' coefficients, unbounded and on a scale far from the
  series', are what the optimiser loses.
- **Already partly caught:** SARIMAX's two missing predictions (4.1) are two
  of these failures; they happened to end in a non-finite forecast.
- Protocol B was not checked; its short windows are where N7 already found
  the most extreme forecasts.

### 4.4 What it changes

- **The exit table: nothing.** Of the failed fits, only one falls at h = 1
  (univariate-order SARIMAX, EBITDA, error 0.18). It adds 0.0002 to that
  cell's MAE of 0.0136, and the verdict (beats seasonal naive, p = 0.005)
  holds either way.
- **The univariate-order SARIMAX's MAE at h = 2 (free cash flow) and h = 3
  (EBITDA): inflated.** Its ranking there (10th of 10) is an artefact; without
  the failed fits it ranks with the other frozen-order models. Its conclusion
  does not change: it is still worse than the frozen-order ARIMA.
- **The thesis must not quote those two cells' MAE without this note.**

## 5. Results

All on Protocol A unless stated. Bold: the lowest MAE in the row.

### 5.1 Pooled MAE at h = 1

| Model | Revenue | Operating income | EBITDA | Free cash flow |
|---|---|---|---|---|
| ETS | **0.0495** | **0.0121** | **0.0123** | **0.0176** |
| Theta | 0.0522 | 0.0122 | 0.0124 | 0.0181 |
| AutoARIMA | 0.0504 | 0.0126 | 0.0124 | 0.0181 |
| ARIMA, frozen order | 0.0587 | 0.0133 | 0.0131 | 0.0196 |
| SARIMAX, univariate order | 0.0597 | 0.0135 | 0.0136 | 0.0200 |
| SARIMAX (registered) | 0.0812 | 0.0153 | 0.0163 | 0.0195 |
| Seasonal naive with growth | 0.0574 | 0.0182 | 0.0179 | 0.0237 |
| Naive | 0.0813 | 0.0150 | 0.0150 | 0.0269 |
| Drift | 0.0810 | 0.0150 | 0.0150 | 0.0271 |
| Seasonal naive | 0.0906 | 0.0163 | 0.0164 | 0.0200 |

ETS against seasonal naive: −45 % on revenue, −26 % operating income, −25 %
EBITDA, −12 % free cash flow. Against seasonal naive with growth on revenue:
−14 % (p = 0.003).

### 5.2 Pooled MAE at h = 4

| Model | Revenue | Operating income | EBITDA | Free cash flow |
|---|---|---|---|---|
| ETS | **0.0881** | **0.0166** | **0.0168** | 0.0207 |
| Theta | 0.0900 | 0.0166 | 0.0170 | 0.0209 |
| AutoARIMA | 0.0944 | 0.0170 | 0.0170 | **0.0206** |
| ARIMA, frozen order | 0.0983 | 0.0173 | 0.0172 | 0.0218 |
| SARIMAX, univariate order | 0.1227 | 0.0206 | 0.0206 | 0.0239 |
| SARIMAX (registered) | 0.1404 | 0.0209 | 0.0225 | 0.0223 |
| Seasonal naive (= naive at h = 4) | 0.0906 | 0.0170 | 0.0172 | 0.0209 |

None of the statistical models is significantly better than seasonal naive
here (ETS: p = 0.29, 0.27, 0.22, 0.35). **Why:** at h = 4 the target quarter
is exactly one year after the origin, so seasonal naive's forecast is the
origin quarter itself, the newest data there is. At h = 1 it uses a quarter
three quarters old, while ETS uses the newest. The models' advantage is
newer information, and at h = 4 seasonal naive has it too. Naive and seasonal
naive give the identical forecast at h = 4 for the same reason.

This also answers N5's "to check": the iterated models' error grows with h
faster than seasonal naive's (ETS revenue ×1.78 from h = 1 to 4, seasonal
naive ×1.00), but seasonal naive's is flat by construction, so this is not
evidence of misspecification. Whether a direct model does better at h = 4 is
NB04's question.

### 5.3 Head to head at h = 1 (one-sided HLN–DM p, row better than column)

Only the pairs that decide the ranking. The full 10 × 10 tables are
`compare_errors`' test applied to every pair of the stored records.

| Comparison | Revenue | Op. income | EBITDA | FCF | Reading |
|---|---|---|---|---|---|
| ETS vs Theta | **0.017** | 0.41 | 0.33 | **0.025** | ETS ahead on two targets |
| ETS vs AutoARIMA | 0.14 | 0.09 | 0.31 | **0.040** | Tied except FCF |
| Theta vs AutoARIMA | 0.91 | 0.11 | 0.45 | 0.52 | Tied |
| ETS vs frozen-order ARIMA | **0.000** | **0.005** | **0.036** | **0.000** | Searching every origin wins |
| AutoARIMA vs frozen-order ARIMA | **0.000** | 0.070 | **0.022** | **0.000** | Same family: re-searching the order wins |
| Univariate-order SARIMAX vs frozen ARIMA (**what macro adds**) | 0.75 | 0.85 | 0.96 | 0.77 | Never better; on EBITDA the frozen ARIMA is better (p = 0.042) |
| Univariate-order vs registered SARIMAX (**searching with macro**) | **0.000** | **0.001** | **0.000** | 0.88 | Searching the order with regressors hurts, except FCF |

At h = 4, what macro adds turns negative: the frozen-order ARIMA beats
univariate-order SARIMAX on operating income (p = 0.019), EBITDA (0.017) and
free cash flow (0.012); revenue 0.073.

Significant wins and losses at h = 1, out of 9 opponents each (row beats
column at p < 0.05):

| Model | Revenue | Op. income | EBITDA | FCF |
|---|---|---|---|---|
| ETS | 8 – 0 | 7 – 0 | 7 – 0 | 9 – 0 |
| Theta | 7 – 1 | 7 – 0 | 7 – 0 | 7 – 1 |
| AutoARIMA | 7 – 0 | 6 – 0 | 7 – 0 | 7 – 1 |
| ARIMA, frozen order | 4 – 3 | 5 – 2 | 6 – 3 | 3 – 3 |
| SARIMAX, univariate order | 4 – 3 | 5 – 3 | 5 – 4 | 3 – 3 |
| SARIMAX (registered) | 1 – 6 | 1 – 5 | 1 – 7 | 3 – 3 |

ETS is the only model never beaten significantly by any other.

### 5.4 The exit criterion (R8)

SARIMAX against seasonal naive, h = 1:

| Target | SARIMAX | Seasonal naive | Change | p one-sided | Verdict |
|---|---|---|---|---|---|
| Revenue | 0.0812 | 0.0906 | −10.4 % | 0.026 | **Beats** |
| Operating income | 0.0153 | 0.0163 | −5.8 % | 0.073 | Does not beat |
| EBITDA | 0.0163 | 0.0164 | −0.7 % | 0.43 | Does not beat |
| Free cash flow | 0.0195 | 0.0200 | −2.6 % | 0.19 | Does not beat |

**Revenue against its baseline to beat** (R8; computed 2026-12-12, missing
until then): SARIMAX 0.0812 against seasonal naive with growth's 0.0574,
+41.5 %, DM +7.87, p one-sided 1.0. SARIMAX beats seasonal naive on revenue
but loses clearly to the harder baseline.

**The documented reason it does not beat seasonal naive on three targets**
(R8 asks for one):

1. *Searching the order with the regressors picks worse orders.* The same
   regressors on the order searched without them (univariate-order SARIMAX)
   beat seasonal naive on revenue and operating income (corrected pair,
   p ≤ 0.001). EBITDA did too in the original run (p = 0.005); in the
   corrected run one failed fit hides it (section 10).
   At Checkpoint 2 this explained about 72 % of SARIMAX's gap to AutoARIMA on
   revenue; GE alone went from an error of 0.91 to 0.11. AICc on about 50
   quarters with three extra coefficients tends to drop the difference or the
   constant and let the regressors carry the level (spec N7).
2. *The regressors themselves carry no forecasting signal here* (5.3).
3. *The order is frozen at 2017-Q4*, and the test origins are 2022 to 2026,
   after COVID and the 2022 rate cycle. Re-searching every origin (AutoARIMA)
   beats the frozen order on three targets.

Free cash flow is different: no frozen-order model beats seasonal naive, but
the automatic models do (ETS p = 0.003). FCF is noisy and often negative
(49 of 60 companies have a quarter at or below zero), and a model chosen once
in 2017 does not track it.

### 5.5 Per company and in the tails

Companies (of 60) where each model's h = 1 MAE is worse than seasonal naive's:

| Model | Revenue | Op. income | EBITDA | FCF |
|---|---|---|---|---|
| ETS | 4 | 8 | 10 | 15 |
| Theta | 6 | 9 | 10 | 18 |
| AutoARIMA | 7 | 11 | 12 | 13 |
| ARIMA, frozen order | 10 | 12 | 11 | 24 |
| SARIMAX, univariate order | 13 | 21 | 20 | 32 |
| SARIMAX (registered) | 20 | 22 | 21 | 29 |

The pooled win is broad, not carried by a few companies: ETS beats seasonal
naive on 56 of 60 companies on revenue. The registered SARIMAX's revenue
errors are concentrated: 27 of its 33 errors above 1.0 (a factor of e in
revenue, all horizons) are GE's.

Median errors rank the models the same way, but the frozen-order models'
gap to ETS is smaller in the median than in the MAE (revenue, h = 1: +10 %
against +19 %). Part of their weakness is occasional large misses rather than
a worse typical forecast.

### 5.6 Short histories (Protocol B) and minimum viable H

MAE at h = 1 by history (revenue; the signed targets follow the same pattern):

| Model | H = 8 | 12 | 20 | 40 | All |
|---|---|---|---|---|---|
| ETS | 0.0755 | 0.0667 | 0.0536 | 0.0504 | 0.0495 |
| Theta | 0.0769 | 0.0704 | 0.0638 | 0.0511 | 0.0522 |
| AutoARIMA | 0.0790 | 0.0620 | 0.0574 | 0.0530 | 0.0504 |
| SARIMAX | 0.1298 | 0.0938 | 0.3958 | 0.0745 | 0.0812 |
| Seasonal naive | 0.0906 | 0.0906 | 0.0906 | 0.0906 | 0.0906 |
| Seasonal naive with growth | 0.0574 | 0.0574 | 0.0574 | 0.0574 | 0.0574 |

Minimum viable H (R7):

| Model | Revenue | Op. income | EBITDA | FCF |
|---|---|---|---|---|
| ETS | none | 20 | 40 | none |
| Theta | none | 40 | 40 | none |
| ARIMA, frozen order | none | 40 | none | none |
| AutoARIMA, both SARIMAX | none | none | none | none |

**Read "none" carefully.** At h = 1 ETS already beats seasonal naive with
8 quarters on revenue, operating income and EBITDA (free cash flow needs 20).
"None" comes from h = 4, where nothing beats seasonal naive even with full
history (5.2), and R7 asks for every horizon. For revenue, ETS at H = 40
misses h = 4 by 2.6 % (0.0930 against 0.0906). So the honest summary is:
*with 8 quarters the models help one quarter ahead; a year ahead, seasonal
naive is as good at any history length*. On revenue, seasonal naive with
growth stays ahead of every model up to H = 12.

SARIMAX with 8 to 20 quarters is unusable (revenue h = 4 MAE 0.51 at H = 8):
three regressor coefficients plus the ARMA terms on 8 quarters is the
parameter shortage N1 predicted.

### 5.7 Prediction intervals

Coverage is close to nominal for every model at h = 1 (80 % bands: 0.79 to
0.82; 95 %: 0.94 to 0.96), as conformal intervals should be. The better point
forecasts buy narrower bands: on revenue at h = 1 ETS's 80 % band is 0.177
wide against seasonal naive's 0.336, half the width at the same coverage. At
h = 4 revenue bands over-cover (0.82 to 0.87 for 80 %) and the models' bands
are no narrower than seasonal naive's. A likely cause, not checked: the 12
calibration origins (2019-Q2 to 2022-Q1) include 2020, so the bands they size
are wider than the calmer test period needs.

### 5.8 Reading the W&B runs

NB03 logs eight runs, `nb03-statistical-{target}-{A|B}`: one per target and
protocol. Each holds the six models and seasonal naive only; naive, drift and
seasonal naive with growth live in NB02's runs, so the hardest revenue
baseline is not on these charts. The sixteen figures themselves, with a
reading of each, are embedded in section 4 of
`src/app/playground/03_statistical_models.ipynb`.

Eight more runs, `nb03-statistical-corrected-{target}-{A|B}` (2026-12-14),
hold the same tables and figures rebuilt with the corrected N8 pair. Protocol
A runs add the pair's final fits as `model_…_corrected` artifacts; revenue A
adds `against_baseline_to_beat`, R8 against seasonal naive with growth. The
original runs are untouched.

**Tables** (all on the error scale of 2.2):

| Table | Holds | Read it for |
|---|---|---|
| `point_pooled` | MAE, median error and missing count per model and horizon (and H under B) | The numbers of 5.1, 5.2 and 5.6 |
| `point_by_sector` | The same per sector | Where a model wins or loses |
| `interval_pooled`, `interval_by_sector` | Coverage and width per level | 5.7 |
| `significance` | DM against **seasonal naive only**: statistic (negative means the model is better), two-sided p | The exit test; halve p for the one-sided verdict when the statistic is negative |
| `exit` (A) | R8's verdict per target | 5.4 |
| `minimum_viable_history` (B) | R7's H per model | 5.6 |

The model-against-model tests of 5.3 are not in W&B; they come from the
results store.

**`mae_by_sector` (Protocol A).** One heatmap per model: sectors down,
horizons across, cell = MAE, one colour scale shared by all panels, darker =
better. Look for two things: whether a model's panel is darker than seasonal
naive's (it wins in that sector), and whether colour grows left to right
(error grows with horizon). Caution: the shared scale runs from the smallest
to the largest cell, so one bad cell bleaches the rest. On free cash flow the
scale tops out at 1.38 (univariate-order SARIMAX, Consumer Defensive, h = 2:
GIS's failed fit, 4.2) while the median cell is 0.02, so every other cell
looks equally dark; EBITDA has the same problem at 0.30 (Consumer Cyclical,
h = 3: TSLA). Read those two from `point_by_sector` instead. On revenue and
operating income the scale is honest: the top revenue cells are SARIMAX in
Industrials (h = 3 to 4, GE, 5.5) and Energy. At h = 1, ETS or Theta has the
lowest MAE in 7 of 9 sectors on revenue and 6 of 9 on operating income.

**`coverage_reliability` (both protocols).** One dot per model per scored
cell (Protocol A: one per horizon; B: one per horizon and H), against each
nominal level; the dashed line is the target. Dots on the line are calibrated
bands, dots above over-cover (bands too wide), below under-cover. Expect
Protocol A's dots near the line with the h = 4 revenue ones above it (5.7).
Coverage says nothing about width: a calibrated band can still be wide, so
read it with `interval_pooled`'s width.

**`error_by_history` (Protocol B).** One panel per horizon, MAE against H
(8, 12, 20, 40, all), one line per model. Seasonal naive is flat, since it
uses only the last year. A model is viable at the first H where its line
falls under seasonal naive's, and R7 needs that in every panel. At h = 1 the
automatic models cross early; at h = 4 they never do, which is why most
minimum viable H are "none". SARIMAX's spike at H = 20 on revenue is the
parameter shortage of 5.6.

## 6. Pros and cons of each model

| Model | Pros | Cons | Verdict |
|---|---|---|---|
| **ETS** | Best MAE in 12 of 16 cells, second in the rest; never significantly beaten; beats every baseline at h = 1 on all targets; best or near best on short histories at h = 1; fast (12 min per run); narrowest intervals at h = 1 | Does not beat seasonal naive at h = 4; FCF still worse than seasonal naive on 15 of 60 companies; the AICc choice on short windows is a black box to explain | **Current best**. The statistical model to carry into NB08's comparison |
| **Theta** | Statistically tied with ETS on operating income and EBITDA; fastest model (8 min); simple to explain | Behind ETS on revenue and FCF (p = 0.017, 0.025); no h = 4 win | Strong, cheap runner-up; a good robustness check beside ETS |
| **AutoARIMA** | Tied with ETS except FCF; lowest FCF MAE at h = 3 and 4 (not significant); the classical ARIMA the thesis commits to (D26) | 6 to 10 times slower (80 min per run); needed a statsforecast workaround (N6); AICc misbehaves on 12-quarter windows; no viable H on any target | Keep as the ARIMA reference; no reason to prefer it over ETS |
| **ARIMA, frozen order** | Cheap; the clean reference for the macro question; best of the frozen-order models | Order frozen in 2017 loses to re-searching on three targets; worse than seasonal naive on 24 of 60 companies' FCF | A diagnostic model, not a candidate |
| **SARIMAX, univariate order** | Beats seasonal naive on revenue, operating income, EBITDA at h = 1; isolates the regressors' effect | Never better than the same order without regressors; worse at h = 4 on three targets; three failed fits with absurd forecasts (section 4); unusable at H ≤ 20 | Shows that macro adds nothing; not a candidate |
| **SARIMAX (registered)** | The pre-registered model: its verdict is honest; beats seasonal naive on revenue | Weakest statistical model; loses to every automatic model significantly; order search with regressors picks bad orders (GE); unusable at short H; 52 min per run | Exit criterion met on revenue only, with a documented reason for the rest |
| Seasonal naive with growth (baseline) | Hardest revenue baseline; best of all on revenue at H ≤ 12 at h = 1 | Worst model at h = 4 on every target; poor on signed targets | Still the revenue baseline to beat for NB04+ |

## 7. Critical points: what you can and cannot claim

**You can claim:**

- Univariate automatic models (ETS, Theta, AutoARIMA) forecast all four
  targets one quarter ahead significantly better than every naive baseline,
  on 16 post-COVID origins, with the test unit being the origin.
- With these three regressors, macro data does not improve a univariate
  ARIMA, and hurts a year ahead. Because the regressors are final revised
  values, this negative result is conservative: real-time data would not
  help more.

**Be careful with:**

1. **"ETS is the best."** It is best by MAE everywhere and never beaten
   significantly, but it is significantly better than Theta and AutoARIMA on
   only one or two targets. Say *"ETS is the best, and Theta and AutoARIMA are
   statistically indistinguishable from it on most targets."*
2. **The exit criterion on revenue.** p = 0.026 is one-sided; two-sided it is
   0.052. The one-sided test was the registered rule (R8), so the verdict
   stands, but say it was narrow.
3. **Multiple comparisons.** Section 5.3 runs 90 tests per target and
   horizon. Only R8's test was planned. A correction such as Holm's would
   remove the weaker results (p between 0.01 and 0.05), not the main ones
   (ETS against the baselines and the frozen order: p ≤ 0.005 on most).
4. **Sixteen origins, one period.** 2022 to 2026 is one regime (inflation,
   rate rises). The ranking could differ in another. This is a limitation to
   state, not to fix.
5. **h = 4.** Do not say the models "forecast better"; say they forecast
   better *one quarter ahead*.
6. **The frozen order is a design choice, not a property of ARIMA.**
   SARIMAX's poor result is largely the 2017 order and the search with
   regressors. A SARIMAX that re-searches every origin was not tested (it
   would cost about 1.7 s per search, hours per run).
7. **The three failed fits** (section 4): disclose them; they are part of the
   result, not removed from it.

## 8. Questions a committee is likely to ask

- *Why is seasonal naive so hard to beat at h = 4?* Section 5.2: it uses the
  newest quarter there, so the models lose their information advantage.
- *Why not drop SARIMAX, since it loses?* It was registered before the test
  rows were scored; dropping it after seeing them would be selecting on the
  test data. The two N8 models were added to explain it, not to replace it.
- *Why average the companies per origin in the DM test?* They share macro
  shocks, so 955 rows are not 955 independent observations; treating them as
  such would overstate significance.
- *Why conformal intervals instead of each model's own?* So every model is
  judged by the same rule; native intervals are compared later (NB08).
- *Why are the MAEs so small?* The error scale (2.2): log revenue, and
  signed targets as a share of trailing revenue.
- *Is two runs being identical meaningful?* Yes: AutoARIMA's search and the
  parallel workers could in principle vary between runs; A4 shows they don't
  on this machine. Another platform could select different orders (plan,
  Checkpoint 1 risk), which A4 cannot show.

## 9. Decisions and open items

- **Decided 2026-12-08: NB03 is not amended.** The stored records stand as
  scored, section 4 is disclosed in the thesis, and from NB04 on a failed
  likelihood (NaN) counts as a missing prediction, a rule fixed before any
  scoring. The reasoning follows.
- Should a failed likelihood count as a missing
  prediction (an R6 amendment)? On Protocol A it would turn 6 scored rows
  into missing ones (the 3 absurd forecasts among them). Since one missing row
  makes a cell's MAE NaN (4.1), five more cells would lose their MAE:
  SARIMAX on EBITDA h = 2 and operating income h = 3, and univariate-order
  SARIMAX on EBITDA h = 1 and 3 and free cash flow h = 2. EBITDA h = 1 is
  in the exit table, so two of its rows would have no verdict. It would also
  need a rerun of the two SARIMAX models. The rule
  was found on the test rows, so if adopted it must be justified as an
  estimator check (a failed fit is not a forecast), never by its effect on
  the MAE. My recommendation: keep the records as they are, disclose
  section 4 in the thesis, and apply the rule from NB04 on, where it is
  decided before scoring.
- The plan's step 11 (thesis): use sections 2, 5 and 7 of this note.

## 10. The corrected N8 pair (2026-12-12)

The remediation fitted both N8 models on R5's window, with the univariate
order searched there too. The other models, the baselines and the test rows
are unchanged. Run `run-5f158621…` repeats the 2026-12-10 sweep exactly (A4).
Numbers from its checkpoints, Protocol A.

**MAE, corrected (original run in brackets):**

| h | Model | Revenue | Op. income | EBITDA | FCF |
|---|---|---|---|---|---|
| 1 | SARIMAX, univariate order | 0.0611 (0.0597) | 0.0136 (0.0135) | **0.0772** (0.0136) | 0.0198 (0.0200) |
| 1 | ARIMA, frozen order | 0.0602 (0.0587) | 0.0134 (0.0133) | 0.0131 (0.0131) | 0.0197 (0.0196) |
| 4 | SARIMAX, univariate order | 0.1228 (0.1227) | 0.0203 (0.0206) | 0.0204 (0.0206) | 0.0236 (0.0239) |
| 4 | ARIMA, frozen order | 0.0961 (0.0983) | 0.0172 (0.0173) | 0.0172 (0.0172) | 0.0214 (0.0218) |

**What macro adds** (one-sided HLN–DM p):

| | Revenue | Op. income | EBITDA | FCF |
|---|---|---|---|---|
| h = 1, univariate SARIMAX better | 0.71 | 0.69 | 0.84 | 0.59 |
| h = 4, frozen ARIMA better | 0.057 | **0.034** | **0.024** | 0.054 |

The conclusion stands: the regressors never improve the forecast, and a year
ahead they make it worse (now significant on two targets, three before).

**Against seasonal naive at h = 1** (one-sided p): univariate SARIMAX beats
it on revenue (0.000) and operating income (0.001), not EBITDA (0.82) or FCF
(0.38). The frozen ARIMA beats it on revenue, operating income and EBITDA
(p ≤ 0.001), not FCF (0.29). Companies worse than seasonal naive:
univariate SARIMAX 13, 21, 21, 31; frozen ARIMA 8, 14, 12, 24.

**Missing predictions:** unchanged; one, univariate SARIMAX on FCF in
Protocol B. **Minimum viable H (R7):** unchanged.

**Failed fits (section 4), univariate SARIMAX:**

| Target, h | Company, origin | Actual | Forecast | Share of the cell's error | Status |
|---|---|---|---|---|---|
| EBITDA, h = 1 | BMY, 2024-Q1 | USD 5.2 bn | USD −2.75 **trillion** | 82 % | New |
| EBITDA, h = 3 | TSLA, 2023-Q4 and 2022-Q4 | USD 3.8 bn, 2.7 bn | USD 2.5 trillion, −1.3 trillion | 70 % | Unchanged |
| FCF, h = 2 | GIS, 2025-Q2 | — | — | — | Gone: MAE 0.0212, was 0.2044 |

- BMY: the corrected search picks AR(3)×SAR(1), where the original picked
  AR(1)×SAR(1). With the three regressors, maximum likelihood ends on the
  boundary (ar1 = −1, ar2 = ar3 = sar1 = 1, σ² = 1.1 × 10¹³). The same
  order without regressors forecasts 4,065; the original order with them,
  3,852. The data is normal (EBITDA 4,067, then 5,180).
- Without the BMY row, EBITDA h = 1 has an MAE of 0.0136, as before.
- **Reported as is** (decided with the author 2026-12-12), like section 4's
  fits: the rule that a failed likelihood counts as missing applies from
  NB04 (section 9). The thesis must not quote this cell without the note.
- 4.3's failed-likelihood count was not repeated for the corrected pair.
