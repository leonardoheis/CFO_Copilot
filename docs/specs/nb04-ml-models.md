# NB04 — Regularized linear regression and LightGBM

Status: accepted 2026-12-15, with every default confirmed. Amended 2026-12-16:
the Optuna check (R12). Amended 2026-12-18: the grids live in a file, and every
value has a stated reason (R13). **Results recorded 2026-12-21** (R6, R7, R8,
R11 and Acceptance); no requirement changed after the run. Results note:
[`docs/notes/nb04-results-and-model-comparison.md`](../notes/nb04-results-and-model-comparison.md).
Plan:
[`docs/plans/nb04-ml-models.md`](../plans/nb04-ml-models.md).

## Problem

The thesis commits to a linear regression and LightGBM trained on all the
companies at once (decision D26). NB04 scores them through the frozen NB02
harness, on the four targets and both protocols. It answers three questions
that NB03 left open:

1. **Pooling.** Does one model for 60 companies forecast better than one
   model per company? Does it matter which companies are pooled (D21)?
2. **Macro.** NB03 found no gain from three macro regressors in per-company
   models. Does a pooled model, which can learn a different sensitivity per
   sector, gain from the ten?
3. **One year ahead.** At h = 4 no statistical model beat seasonal naive. Does
   a direct model, fitted for that horizon, do it?

Exit criterion (master plan, NB04): **pooled LightGBM compared with local
LightGBM, and the macro group's contribution re-measured at 60 companies.**
A negative answer, with its evidence, also meets it.

## Facts

Measured 2026-12-15 on the frozen data (`thesis_2026-10-30`), with LightGBM
in a throwaway environment. Errors were computed only for origins whose target
is on or before 2017-12-31: the last 12 such origins per horizon, at h = 1, 2
and 4. That is before the first calibration origin of any horizon, so **no
calibration or test error informed this spec**. The models in these
measurements used one fixed LightGBM configuration, or a ridge penalty chosen
on the last four training quarters.

- **Two companies never have a gross margin.** UNH and UNP lack it in every
  quarter. The rule "train only on rows with every feature present"
  (`pre-listing-and-training-rows.md`, R5) would therefore drop both from
  every fit, and a model that needs complete rows could not forecast them.
  They are 32 of the 953 to 958 test rows of each target and horizon.
- **The same rule discards recent-history rows.** Revenue, h = 1, training
  rows:

  | Origin | Target known | Every feature present |
  |---|---|---|
  | First calibration origin (2019-Q2) | 2,856 | 2,340 |
  | Last test origin (2026-Q1) | 4,472 | 3,901 |

  On the pre-2018 origins, LightGBM's MAE differs by 2 % or less between the
  two sets, in either direction.
- **Every H = 8 row is incomplete.** Protocol B blanks lags 5 and 8 and the
  8-quarter statistics there (NB02 R3).
- **The features cannot express the naive forecast.** They hold year-over-year
  growth, so last quarter's level relative to the target's year-earlier
  quarter cannot be derived from them. Yet naive is the baseline to beat for
  operating income and EBITDA at h = 1. Adding naive's own forecast, expressed
  as the target, changes the MAE as follows:

  | Target | h | LightGBM | with it | Better origins | Ridge | with it | Better origins |
  |---|---|---|---|---|---|---|---|
  | Revenue | 1 | 0.0485 | 0.0467 | 8 of 12 | 0.0495 | 0.0491 | 10 |
  | Revenue | 2 | 0.0686 | 0.0693 | 7 | 0.0709 | 0.0706 | 9 |
  | Operating income | 1 | 0.0101 | 0.0092 | 10 | 0.0126 | 0.0119 | 10 |
  | Operating income | 2 | 0.0117 | 0.0110 | 9 | 0.0130 | 0.0125 | 10 |
  | EBITDA | 1 | 0.0103 | 0.0094 | 9 | 0.0125 | 0.0118 | 10 |
  | EBITDA | 2 | 0.0118 | 0.0110 | 10 | 0.0132 | 0.0124 | 10 |
  | Free cash flow | 1 | 0.0149 | 0.0143 | 10 | 0.0155 | 0.0152 | 9 |
  | Free cash flow | 2 | 0.0159 | 0.0155 | 9 | 0.0163 | 0.0158 | 10 |

  At h = 4 it adds nothing: naive and seasonal naive are then the same
  forecast.
- **Absolute-error training suits these targets.** LightGBM trained on
  absolute error has a lower MAE than on squared error in all 12 cells
  measured (4 targets × 3 horizons), for example 0.0101 against 0.0110 for
  operating income at h = 1.
- **Ridge is at risk one year ahead.** At h = 4 it was worse than predicting
  zero on all four targets (operating income 0.0146 against 0.0130).
- **ElasticNet converges.** None of 192 fits (16 target–horizon pairs × 12
  origins) warned.
- **Workload.** Each model needs 472 fits under Protocol A and 28,320 under
  Protocol B (60 companies held out).

  | Fit, about 4,500 rows | Time |
  |---|---|
  | Ridge or ElasticNet, penalty chosen by validation | about 40 ms |
  | LightGBM, one configuration, 100 to 300 trees | 60 to 150 ms |
  | LightGBM, tuned as R5 states | 0.6 to 0.8 s |

  So a tuned LightGBM takes about 5.5 h for Protocol B and 6 minutes for
  Protocol A. A 50-resample bootstrap takes at least 23 h under Protocol B.
- **An Optuna search at every fit is not affordable in the full run.** Measured
  2026-12-16, times only, no error was read: 50 trials take 10.4 s on 4,472
  rows, so about 80 h for Protocol B. On the pre-2018 rows they take 6.5 to
  15.8 s per fit, against about 0.5 s for R5's grid. The same seed gives the
  same choice twice.
- **The bars to beat** (published NB02 and NB03 records, Protocol A, MAE):

  | Target | Baseline to beat, h = 1 | ETS, h = 1 | Baseline to beat, h = 4 | ETS, h = 4 |
  |---|---|---|---|---|
  | Revenue | 0.0574 | 0.0495 | 0.0906 | 0.0881 |
  | Operating income | 0.0150 | 0.0121 | 0.0170 | 0.0166 |
  | EBITDA | 0.0150 | 0.0123 | 0.0171 | 0.0168 |
  | Free cash flow | 0.0200 | 0.0176 | 0.0209 | 0.0207 |

- **The stored records hold the 16 reported origins only**, not the earlier
  ones that calibrate the intervals. Changing how Protocol A scales its
  intervals would mean refitting every NB02 and NB03 model.
- **The production image installs no system packages** (`Dockerfile`), and
  LightGBM depends on the OpenMP runtime. NB03's provenance code already
  stopped the app from starting without git, in a way CI could not see.

## Requirements

### R1 — Through the frozen harness

Every model is scored by the harness at `nb02-v1.3.0`, unchanged. A model
supplies one point forecast per test row. Each horizon has its own fit (D5).

### R2 — The registered models

| Model | Specification |
|---|---|
| LightGBM | Pooled, trained on absolute error, tuned by R5 |
| Ridge | Pooled, standardized features, penalty chosen by R5 |
| ElasticNet | As Ridge, plus the mix of both penalties chosen by R5 |

- They use every feature of R3 and each target's default arm: the
  seasonal-naive residual for revenue, the revenue-scaled year-over-year
  change for the rest.
- They run under both protocols. Their results are NB04's results, whatever
  R7's variants show.

### R3 — Features

- **NB01's feature groups**, with two changes:
  - **`seasonality_regime` is not used, in either protocol.** It is computed
    from each company's full history, test quarters included. NB02 R3 already
    removes it from Protocol B and left Protocol A to this spec.
  - **The naive anchor is added:** naive's forecast expressed as the target
    of the arm in use. It reads only the origin and the target's year-earlier
    quarter, so it exists at every H.
- The company's ticker is not a feature: a new company has none to learn from.
- The frozen feature files are not rewritten. The anchor is derived from the
  frozen panels and passes NB01's look-ahead check.

### R4 — Training rows and missing features

- A model trains on every row with a known target, including rows with missing
  features. This amends `pre-listing-and-training-rows.md` R5.
- LightGBM receives missing values as they are. The linear models receive the
  median of the training rows at that origin, never a value computed from
  later rows or from the row being forecast.
- Every test row gets a forecast (NB02 R4). A non-finite forecast is a missing
  prediction. Forecasts are never clipped. A linear fit that stops before
  converging keeps its forecast and is counted in the report.

### R5 — Tuning inside the training rows

- At each origin, the last four training quarters, cut on the target date, are
  the validation rows. The model picks its settings on them, then refits on
  all the training rows (`docs/notes/validation-set-rationale.md`).
- Settings are chosen by the validation rows' error and nothing else:
  - **LightGBM:** the number of trees, 7 or 31 leaves, and the shrinkage
    λ ∈ {0.25, 0.5, 0.75, 1} that multiplies its forecast. With λ < 1 the
    forecast moves toward the arm's own anchor: seasonal naive with growth for
    revenue, seasonal naive for the rest.
  - **Ridge and ElasticNet:** the penalty, and for ElasticNet also the share of
    it that is L1. Random or leave-one-row-out validation is not used:
    companies in one quarter share its shocks.
  - R13 lists every value.
- Under Protocol B the held-out company takes no part in the choice.
- Every model picks by the mean absolute error, the metric it is scored on.
- The chosen settings are kept per origin. λ is reported against the number of
  training rows (the master plan's figure).
- LightGBM's settings come from a small fixed grid. R12 checks, before any test
  row is scored, that the grid is not too small.

### R6 — The two registered tests

On LightGBM, Protocol A, h = 1, each of the four targets:

- **T1, pooling:** pooled against local.
- **T2, macro:** with the macro groups (X and XD) against without them.

Each is a one-sided HLN-corrected Diebold–Mariano test (NB02 R9), with Holm's
correction over its four targets, at 5 %. Every other comparison is
descriptive: its p-value is shown and it supports no claim alone.

**Result, 2026-12-21** (run `run-5a974f3077d44be4b470fc4f7446a8f7`, commit
`81b7e7e`): **T1 holds on all four targets; T2 holds on none.** MAE at h = 1:

| Target | Pooled | Local | T1, Holm p | With macro | Without | T2, Holm p |
|---|---|---|---|---|---|---|
| Revenue | 0.0477 | 0.0522 | 0.0015 | 0.0477 | 0.0479 | 1.0 |
| Operating income | 0.0121 | 0.0136 | 0.0015 | 0.0121 | 0.0120 | 1.0 |
| EBITDA | 0.0122 | 0.0135 | 0.0015 | 0.0122 | 0.0121 | 1.0 |
| Free cash flow | 0.0176 | 0.0192 | 0.0012 | 0.0176 | 0.0177 | 1.0 |

So the exit criterion is met, with a positive answer on pooling and a negative
one on macro.

### R7 — Variants that explain the result

Protocol A only, LightGBM and Ridge, all horizons. Each changes one thing from
the registered model and is tuned the same way.

- **Pooling (D21):** all 60 companies; within sector; within three equal
  groups by the volatility of the target's growth, computed from the training
  rows at each origin; one model per company.
  - The groups of a variant share one configuration per origin, chosen on all
    60 companies' validation rows. Otherwise a company's own four validation
    rows would tune its model, and T1 would measure bad tuning, not pooling.
  - Local LightGBM may also use a smaller minimum leaf, since it has 27 to 75
    rows. This can only favour the local model.
- **Feature groups:** the model without each of: own history (L and R), margins
  (M), macro (X and XD), the real rate (XD), D24's three added macro series,
  the target quarter (C), sector, the flags (F) and the naive anchor.
- **Macro placebo:** the real macro quarters in a random order, the same order
  for every company, over five seeds. Macro has one value per quarter, so it
  can act as a date label. If the true order is no better than the shuffled
  one, the gain is the label, not the economy.
- **Revenue arms:** `log_diff1` and `log_diff4` beside the default. At h = 4,
  `log_diff4` is anchored on seasonal naive, the baseline to beat there. Both
  use only the rows where the default arm's target is known: they are defined
  on 66 to 240 more rows, and a different row set would not compare.

No variant replaces a registered model in this notebook: choosing one by its
test error would select on the test data. Whether clustered pooling is adopted
(the master plan's fallback rule) is decided in NB08, with the Model
Confidence Set.

**Result, 2026-12-21, descriptive.** Against pooling all 60 companies,
LightGBM's MAE is higher within sector in all 16 cells (+0.7 to +7.3 %), and
not clearly different within volatility groups (−1.5 to +2.3 %). Shuffled
macro is as good as real macro at h = 1 (−0.3 to +0.9 %).

### R8 — Reports

- Each registered model against the baseline to beat **and against ETS**,
  NB03's best model, per target and horizon, pooled and by sector.
- Protocol B: NB03 R7's minimum viable H; and whether the intervals narrow
  from H = 8 to the full history (NB02 A6 leaves this check to NB04).
- Technology revenue in 2025–2026: whether a model with growth features covers
  the quarters seasonal naive missed (NB02 R8).
- LightGBM's SHAP values by feature group and sector, from the final fit.
  They describe the model, not cause and effect. S&P 500 sensitivity is
  compared between cyclical and defensive sectors (D24).
- Forecasts far outside a company's past range are listed with their share of
  the cell's error, as NB03 did for its failed fits.

**Result, 2026-12-21, descriptive** (sections 4.1 to 4.8 of the results note):

- LightGBM beats the baseline to beat in 13 of 16 target and horizon cells
  (p < 0.05). With full history it ties ETS: 1 of 16 cells.
- Minimum viable H: 8 for all three models on operating income, EBITDA and
  free cash flow; none on revenue, because of h = 4.
- With 8 or 12 quarters of history, LightGBM's MAE is lower than ETS's in all
  32 cells, with p < 0.05 in 29.
- **Closes NB02 A6's question:** intervals do not narrow from H = 8 to the full
  history. The median width falls in 59 of 144 cells.
- **Closes NB02 R8's question:** growth features help Technology revenue, but
  do not solve it. At the last two origins LightGBM's 80 % intervals held
  56 % of the values, seasonal naive's 44 %.
- No forecast was more than 10 past ranges from the last reported value.

### R9 — Records, tracking, reproducibility

- Records go to the NB02 results store under one run ID, with NB03's W&B
  layout. Variants are recorded under their own model names.
- Each registered model's final fit, at the last reported quarter, is saved
  with the master plan's artifact name.
- With the same seed, two runs on the same machine give identical records.

### R10 — The deployed app still starts

Adding LightGBM does not stop the API from starting in the production image.

### R11 — CatBoost stays optional until it earns its place

CatBoost is not installed, run or reported in NB04. First the three registered
models show how far they go. It becomes a fourth registered model only if both
hold, in this order:

1. **Need.** Boosted trees are what helps: in the registered results, Protocol
   A at h = 1, LightGBM has a lower MAE than both linear models, with a
   one-sided p below 0.05, on at least one target. If a linear model does as
   well, another tree model answers nothing.
2. **Demonstration, on quarters that score nothing at h = 1.** With the same
   features, training rows and number of candidate settings, over the 12
   calibration origins of h = 1 (2019-Q2 to 2022-Q1), CatBoost has a lower MAE
   than LightGBM on at least three of the four targets, and significantly so
   on at least one (one-sided, Holm's correction over the four).

If both hold, this spec is amended **before** any CatBoost test error is
computed. CatBoost then runs in full and is reported whatever its result. If
either fails, it stays optional and the thesis says why, without claiming it
is worse: it was not tested on the test rows. Testing it first on the test rows
and keeping it if it won would select on the test data.

**Result, 2026-12-21: the first condition is met.** At h = 1 LightGBM beats
both Ridge and ElasticNet on revenue, operating income and EBITDA (every
p < 0.001), and not on free cash flow (p = 0.088 and 0.081).

**Decision, 2026-12-21 (the author's): CatBoost is not used, and the second
condition is not run.** Why:

- It would answer no question of the thesis. Trees already beat the linear
  models and tie ETS with full history. A second library of the same family
  compares libraries, not approaches.
- One of its two new ideas is how it handles categorical features. Here there
  are two, sector and target quarter, and removing either changes LightGBM's
  MAE by 1.6 % at most. The other, ordered boosting, is untested.
- A fourth registered model needs its own justified grid, both protocols and
  the repeat run. That time goes to NB05 to NB07.

**CatBoost was never run, so nothing says it is worse.** The decision came
after the test results, but it adds and removes no forecast.

### R12 — LightGBM's grid is checked once against Optuna

R5's grid holds the learning rate, the minimum leaf, the row and feature
sampling and the L1 and L2 penalties at one value each. This check asks whether
that costs accuracy.

- **Data:** only rows whose target is on or before 2017-12-31, in the rehearsal,
  before any calibration or test error is computed. Pooled LightGBM, Protocol A,
  the four targets, h = 1 and h = 4.
- **Comparison:** the grid against a 50-trial Optuna search at every origin.
  Both use the same features, training rows and validation rows, and both choose
  by mean absolute error. Optuna also searches the settings the grid fixes.
- **Rule, on h = 1:** the grid is too small if Optuna has a lower MAE on at least
  three of the four targets, and significantly so on at least one (one-sided,
  Holm's correction over the four, 5 %). h = 4 is reported and decides nothing.
- **If the grid holds,** it is kept, and the thesis cites this check.
- **If it is too small,** it is widened once, with the values Optuna chose most
  often. The wider grid replaces the first only if it has a lower MAE than the
  first on at least three of the four targets, on the same rows. This spec is
  amended before the full run.
- **Optuna itself never produces a registered result.** The registered models and
  their variants use a grid in both cases.
- Ridge and ElasticNet are not part of the check: the grid already covers their
  one and two settings.

The rehearsal scores 8 origins, so the test detects only a large difference. A
grid that holds means "no clear loss was found", not "the grid is optimal".

**Result, 2026-12-19, before any calibration or test error (A11): the grid
holds.** At h = 1 Optuna had the lower MAE on 1 of the 4 targets (revenue,
0.0433 against 0.0436, one-sided p = 0.32); after Holm's correction every p is
1.0. At h = 4 it was lower on revenue only. The grid is kept. Rehearsal commit
`91218198`, outputs committed in `988e995`.

### R13 — The grids live in a file, and every value has a reason

- **`config/models.yaml`** holds, per model, the values it chooses from and the
  values it fixes. A model's training loss, the seed, the threads and the
  feature columns are not in it: they define the experiment.
- **This spec keeps the values** that were committed to before any result. The
  file is where the code reads them. Changing a value changes both.
- **The grid may change until the full run starts.** After that, a different
  grid is a new experiment: this spec is amended first, the run gets its own run
  ID, and both results are reported. The first is never replaced.
- **A run refuses a file with uncommitted changes**, in the rehearsal and in the
  full run, as it refuses uncommitted code. Every record names its commit, and
  the commit holds the file, so the results store needs no new field.
- **Loading refuses** an unknown name, an empty list, a repeated value, and a
  value that cannot run (one leaf, no trees, a shrinkage above 1, a penalty or
  share outside its range), naming the section and the value.
- **W&B records the file; it never sets a value.** Each run logs the file's
  values in its config and the chosen setting of every model, target, horizon
  and origin as a table.
- **Every model of a later notebook that is tuned, or has values fixed by hand,
  gets a table like the one below in its spec**, before its run.

Long lists are written out, rounded to three significant figures.

| Value | Why | Kind | Sources |
|---|---|---|---|
| **LightGBM** | | | |
| Absolute-error loss | Lower MAE than squared error in all 12 cells measured; MAE is the score | Measured, library | Facts; [S3] |
| Learning rate 0.05, fixed | A small rate with more trees is more accurate, and the two trade off, so the rate is fixed and the trees are chosen. LightGBM's default is 0.1 | Literature, library | [S1] p. 1206; [S2] p. 365; [S3]; [S7] p. 17 |
| Leaves 7 or 31 | 4 to 8 leaves work well for boosting; 31 is LightGBM's default | Literature, library | [S2] p. 363; [S3] |
| Minimum leaf 20 | LightGBM's default | Library | [S3] |
| Minimum leaf 5 beside 20, local model only | One company has 27 to 75 rows; this can only favour the local model | Our design | R7 |
| Trees 25, 50, 100, 200, 400, chosen on validation | The measured fits needed 100 to 300 trees. Choosing the count on held-out rows is early stopping | Measured, literature | Facts; [S2] p. 365 |
| Shrinkage λ 0.25, 0.5, 0.75, 1 | Pulls the forecast towards the arm's anchor; λ = 1 leaves it unchanged. No paper does exactly this | Our design, related to combining a forecast with a benchmark's | [S10] §1; [S11] |
| **Ridge** | | | |
| Penalty 0.01 to 100,000, 15 values on a log scale | From nearly ordinary regression to nearly every coefficient at zero. No source states that the choice must fall inside the range; this is common practice | Literature, common practice | [S12] p. 275; [S8] |
| **ElasticNet** | | | |
| L1 share 0.1, 0.5, 0.7, 0.9, 0.95, 0.99, 1 | scikit-learn's suggested list, with more values close to lasso | Library | [S4a]; [S9] |
| Penalty share 1 down to 0.001, 20 values on a log scale, of the smallest penalty that zeroes every coefficient | glmnet's and scikit-learn's penalty path; 0.001 is the paper's value and scikit-learn's default | Literature, library | [S5] §2.5 p. 7; [S4a] `eps` |
| At most 10,000 iterations | Ten times scikit-learn's default; none of 192 measured fits needed more | Measured, library | Facts; [S4b] |
| **The Optuna check (R12)** | | | |
| 50 TPE trials on rows up to 2017 | Checks whether the fixed values cost accuracy; some values matter much more than others | Literature | [S6]; [S13]; [S7] p. 14 |
| Leaves 4 to 63, log scale | Covers the 4 to 8 leaves that work well for boosting and LightGBM's default 31, up to twice it | Literature, library | [S2] p. 363; [S3] |
| Learning rate 0.01 to 0.2, log scale | Inside the middle 90 % of the rates best for xgboost on 38 data sets (0.002 to 0.355), around LightGBM's default 0.1 and the grid's 0.05 | Literature, library | [S7] Table 3 p. 15; [S3] |
| Minimum leaf 5 to 100, log scale | The values Optuna's own LightGBM tuner tries (5, 10, 25, 50, 100); LightGBM's default 20 is inside | Library | [S14] L580–585; [S3] |
| Feature share and row share 0.4 to 1, rows drawn again for every tree | Optuna's tuner's range for both. The middle 90 % of the best xgboost shares falls inside it (features 0.419 to 0.864, rows 0.545 to 0.958). Drawing rows for every tree is xgboost's `subsample` | Literature, library | [S14] L222–227; [S7] Table 3 p. 15; [S3] `bagging_freq` |
| L1 and L2 penalties 0.001 to 10, log scale | From the smallest value Probst et al. search (2⁻¹⁰) to the largest Optuna's tuner searches. LightGBM's default 0 cannot sit on a log scale | Literature, library | [S7] Table 1 p. 9; [S14] L212–214; [S3] |
| Trees and shrinkage: the grid's values | The search changes only what the grid fixes | Our design | R12 |

Every link was opened between 2026-12-17 and 2026-12-19; the library pages are
the versions installed. S7's tables were read from the PDF on 2026-12-19:
Table 1 (p. 9) is the space searched, Table 3 (p. 15) the 5 % and 95 %
quantiles of the best values.

| | Source | Link | Where |
|---|---|---|---|
| S1 | Friedman, J. H. (2001). Greedy function approximation: a gradient boosting machine. *Annals of Statistics* 29(5), 1189–1232 | https://doi.org/10.1214/aos/1013203451 | p. 1206: smaller ν "provide higher accuracy, with a diminishing return for ν < 0.125" |
| S2 | Hastie, T., Tibshirani, R., Friedman, J. (2009). *The Elements of Statistical Learning*, 2nd ed. Springer | https://hastie.su.domains/ElemStatLearn/ | §10.11 p. 363: "4 ≤ J ≤ 8 works well in the context of boosting"; §10.12.1 p. 365: "set ν to be very small (ν < 0.1) and then choose M by early stopping" |
| S3 | LightGBM 4.7.0 documentation, Parameters | https://lightgbm.readthedocs.io/en/v4.7.0/Parameters.html | `num_leaves` 31, `min_data_in_leaf` 20, `learning_rate` 0.1; `regression_l1`, "L1 loss" |
| S4a | scikit-learn 1.7 documentation, `ElasticNetCV` | https://scikit-learn.org/1.7/modules/generated/sklearn.linear_model.ElasticNetCV.html | `l1_ratio`: "[.1, .5, .7, .9, .95, .99, 1]"; `eps=1e-3` "means that alpha_min / alpha_max = 1e-3" |
| S4b | scikit-learn 1.7 documentation, `ElasticNet` | https://scikit-learn.org/1.7/modules/generated/sklearn.linear_model.ElasticNet.html | `max_iter`, default 1000 |
| S5 | Friedman, J., Hastie, T., Tibshirani, R. (2010). Regularization paths for generalized linear models via coordinate descent. *Journal of Statistical Software* 33(1), 1–22 | https://doi.org/10.18637/jss.v033.i01 | §2.5 p. 7: λ from λmax to ϵλmax on the log scale; "Typical values are ϵ = 0.001" |
| S6 | Akiba, T., Sano, S., Yanase, T., Ohta, T., Koyama, M. (2019). Optuna: a next-generation hyperparameter optimization framework. *KDD '19*, 2623–2631 | https://doi.org/10.1145/3292500.3330701 | The tool |
| S7 | Probst, P., Boulesteix, A.-L., Bischl, B. (2019). Tunability: importance of hyperparameters of machine learning algorithms. *JMLR* 20(53), 1–32 | https://jmlr.org/papers/v20/18-444.html | p. 14: for xgboost the learning rate and booster are "quite tunable"; p. 17: trees and learning rate trade off |
| S8 | Hoerl, A. E., Kennard, R. W. (1970). Ridge regression: biased estimation for nonorthogonal problems. *Technometrics* 12(1), 55–67 | https://doi.org/10.1080/00401706.1970.10488634 | Ridge regression |
| S9 | Zou, H., Hastie, T. (2005). Regularization and variable selection via the elastic net. *JRSS B* 67(2), 301–320 | https://doi.org/10.1111/j.1467-9868.2005.00503.x | Elastic net |
| S10 | Clark, T. E., McCracken, M. W. (2009). Combining forecasts from nested models. *Oxford Bulletin of Economics and Statistics* 71(3), 303–329 | https://www.federalreserve.gov/pubs/feds/2007/200743/index.html | §1: combining a restricted and an unrestricted forecast "could be seen as a form of shrinkage" |
| S11 | Bates, J. M., Granger, C. W. J. (1969). The combination of forecasts. *Operational Research Quarterly* 20(4), 451–468 | https://doi.org/10.1057/jors.1969.103 | Two forecasts weighted by their past errors |
| S12 | James, G., Witten, D., Hastie, T., Tibshirani, R. (2023). *An Introduction to Statistical Learning*, 2nd ed. | https://www.statlearning.com/ | §6.5.2 p. 275: a log grid "covering the full range of scenarios from the null model … to the least squares fit" |
| S13 | Bergstra, J., Bardenet, R., Bengio, Y., Kégl, B. (2011). Algorithms for hyper-parameter optimization. *NeurIPS 24* | https://papers.nips.cc/paper_files/paper/2011/hash/86e8f7ab32cfd12577bc2619bc635690-Abstract.html | TPE, Optuna's sampler |
| S14 | Optuna's LightGBM tuner, `optuna-integration`, `optimize.py` at commit `d91f451` | https://github.com/optuna/optuna-integration/blob/d91f451eedaff48c40e4d4a85477990e05435f98/optuna_integration/lightgbm/_lightgbm_tuner/optimize.py | L212–214: `lambda_l1`, `lambda_l2` 1e-8 to 10, log; L222–227: `feature_fraction`, `bagging_fraction` 0.4 to 1; L580–585: `min_child_samples` grid 5, 10, 25, 50, 100 |

## Acceptance

**All met, 2026-12-21.** A3 is covered by the test suite; A9 was checked
2026-12-19. The evidence for each is in section 3 of the results note.

| # | Check |
|---|---|
| A1 | The three registered models have records for both protocols, four targets, h = 1 to 4 and every H, with no missing prediction |
| A2 | UNH and UNP have training rows and forecasts in every model |
| A3 | The look-ahead checks pass with the naive anchor, and fail for a tuning step that sees a row past the origin or the held-out company |
| A4 | T1 and T2 are reported for the four targets with Holm's correction, and a stated verdict each |
| A5 | Every R7 variant is reported, whatever its result |
| A6 | R8's reports exist, ETS comparison included |
| A7 | Two runs are identical: all of Protocol A, and revenue h = 1 under Protocol B |
| A8 | The NB02 and NB03 records are unchanged |
| A9 | The production image builds and `GET /health` answers in it |
| A10 | R11's first condition is reported as met or not met |
| A11 | R12's check is reported for the four targets, with its verdict, and is dated before the first test error. **Met 2026-12-19:** grid holds (R12) |
| A12 | The models read their values from `config/models.yaml`; a run with that file uncommitted is refused; W&B shows the file's values and the chosen settings |

## Out of scope

- Running CatBoost (closed 2026-12-21, reasons in R11).
- The Model Confidence Set and the choice of a final model (NB08).
- Quantile regression and bootstrap intervals (decision 1 below).
- Own-history features of the other lines (growth of opex, EBITDA
  and free cash flow as inputs), listed in the master plan's group M but never
  built.

## Decisions

Decisions 1 to 7 confirmed 2026-12-15, each at its default. Decision 8 added
2026-12-16 at the author's request, decision 9 on 2026-12-18.

| # | Decision | Why | Alternative not taken |
|---|---|---|---|
| 1 | **Conformal intervals only.** LightGBM's quantile regression and the 50-resample bootstrap wait for NB08, and only for the models still in contention | NB03 did the same, so every model is judged by one rule. The bootstrap costs at least 23 h under Protocol B, and the results store has no field for a second interval. **Departs from D8 and the master plan's NB04 text** | Bootstrap under Protocol A only: about 40 minutes or more, plus a store and harness change (a new harness version) |
| 2 | **Protocol A's interval scale stays the full history.** Closes NB02 R8's open question | The case for a shorter window came from test results, and a change would refit every NB02 and NB03 model | A 20-quarter window, chosen on pre-test origins, with all earlier models rerun |
| 3 | **The naive anchor is added** to the features | Pre-2018 evidence above | Keep NB01's features exactly; the models then cannot reproduce the baseline to beat on two targets |
| 4 | **`seasonality_regime` is dropped** | It sees the test quarters | Recompute it at every origin |
| 5 | **Two registered tests with Holm's correction** | NB03 ran 90 tests per target and horizon, with one planned | No correction, as in NB03 R8 |
| 6 | **Variants under Protocol A only** | About 20 variants at 5.5 h each would take days under Protocol B | Add the macro variant to Protocol B: 5.5 h |
| 7 | **CatBoost is left out, with a fixed rule for adding it** (R11) | The three registered models are judged first. A fourth model needs evidence that does not come from the test rows | Run it now under Protocol A as a robustness check |
| 8 | **A fixed grid, checked once against Optuna on pre-2018 rows** (R12) | Four validation quarters are little evidence, so a long search can pick a setting by luck; and it would take about 80 h under Protocol B | Optuna at every fit of the full run |
| 9 | **The values live in `config/models.yaml`, and this spec keeps them with their reasons** (R13) | The author can change a grid without touching code, and git records each change. The spec stays the record of what was decided before any result | Values in code (each change edits Python); W&B Sweeps setting the values (they would live outside git) |

## Documents this changes

- `nb02-evaluation-harness.md`: the two questions left to NB04 (R3, R8) are
  closed.
- `pre-listing-and-training-rows.md`, R5: amended by R4.
- `CFO_COPILOT_MASTER_PLAN.md`, NB04 and D8: decision 1.
- `docs/notes/validation-set-rationale.md` and the thesis's paragraph "Sin
  conjunto de validación": both say linear regression has nothing to tune.
  Ridge and ElasticNet choose a penalty, so they belong with LightGBM.
