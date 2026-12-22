# NB04 results: does one model for 60 companies help?

Run `run-5a974f3077d44be4b470fc4f7446a8f7`, commit `81b7e7e`, data freeze
`thesis_2026-10-30`, harness `nb02-v1.3.0`; finished 2026-12-21. Spec
[`nb04-ml-models.md`](../specs/nb04-ml-models.md), plan
[`nb04-ml-models.md`](../plans/nb04-ml-models.md). Numbers come from the
stored records (`data/results/`) and the notebook's outputs. Four analyses
were run on the same records outside the notebook (2026-12-21): LightGBM
against ETS by history (4.6), the per-company counts (4.2), the grid's edge
(5.3) and the restatement check (5.5). ETS is NB03's, from run `run-d1f95425707e453584aaae0c96ce01d0`.

Sections 2.1 to 2.7 of the [NB03 note](nb03-results-and-model-comparison.md)
explain the data, the error scale, both protocols, the intervals and the
significance test. They apply here unchanged.

## 1. The answer in six lines

1. **LightGBM is the best of the three new models.** At h = 1 it has the
   lowest MAE on all four targets, and significantly beats both linear models
   on revenue, operating income and EBITDA.
2. **With a company's full history, LightGBM and ETS are tied.** ETS is one
   simple model per company, and LightGBM does not improve on it.
3. **With 8 or 12 quarters of history, LightGBM is better than ETS** in all 32
   target × horizon × history cells, by 3 to 34 %. This is what pooling buys:
   a forecast for a company with little history.
4. **T1 holds: pooling helps.** One LightGBM for 60 companies beats one per
   company on all four targets (Holm p ≤ 0.0015).
5. **T2 does not hold: no gain from macro.** Ten macro series improve
   LightGBM on none of the four targets (every Holm p is 1.0). NB03 found the
   same with three series and per-company models.
6. **Revenue one year ahead is still unsolved.** At h = 4 none of the three
   models beats seasonal naive.

**Exit criterion: met.** Pooled LightGBM is compared with local LightGBM (T1),
and the macro group's contribution is measured again at 60 companies (T2).

## 2. What is new in this experiment

### 2.1 The models

| Model | What it does | What it tunes at each origin |
|---|---|---|
| LightGBM | Boosted trees, trained on absolute error | Trees, leaves, shrinkage λ |
| Ridge | Linear regression, penalty on large coefficients | Penalty |
| ElasticNet | As Ridge, and can set coefficients to zero | Penalty and its L1 share |

- **Pooled:** each model is fitted once per origin on every company's rows, not
  once per company as in NB03.
- **Direct:** each horizon has its own fit.
- **Tuned inside the training rows:** the last four training quarters choose
  the settings; the model is then fitted again on every training row.
- **The naive anchor is a feature:** the models see the naive forecast and can
  start from it.

### 2.2 Protocol B is a harder test for a pooled model

The held-out company takes no part in training or tuning. The model learned
from the other 59 companies and sees the new one's last H quarters only as
features. ETS, in contrast, is fitted on those H quarters.

### 2.3 What was fixed in advance

Before any test error was computed: the three models, their grids
(`config/models.yaml`), the two tests T1 and T2 with Holm's correction, the
variants, and the rule for CatBoost (R11). The Optuna check (R12) used only
quarters up to 2017 and found no reason to widen the grid.

**Every other p-value in this note is descriptive and not corrected.** With
hundreds of comparisons, some fall below 0.05 by chance.

## 3. Did the run do what it should? (acceptance)

| Check | Result |
|---|---|
| A1, every model, protocol, target, horizon and H | Yes: 45,888 Protocol A and 229,440 Protocol B records per registered model; no missing prediction |
| A2, UNH and UNP are forecast | Yes, by every model |
| A3, no look-ahead | Covered by the test suite, not checked again in the notebook |
| A4, T1 and T2 with Holm's correction | Reported (4.3, 4.4) |
| A5, every variant | Yes: 592 comparisons, none missing |
| A6, R8's reports | Reported (4.1, 4.2, 4.5 to 4.8) |
| A7, two runs identical | Yes: 1,786,800 records equal value for value |
| A8, NB02's and NB03's records unchanged | Yes, fingerprint equal before and after the store |
| A9, the production image starts | Yes, 2026-12-19: `GET /health` answers 200 |
| A10, R11's first condition | **Met** (4.9) |
| A11, the Optuna check | Grid holds, 2026-12-19 (spec R12) |
| A12, values from the file, and in W&B | Yes: the eight runs hold the file's values and the chosen settings |

Every ElasticNet fit converged. No forecast was more than 10 past ranges from
the company's last value, so nothing like NB03's three failed fits happened.

**Time:** run 1 took 3 h 37 min with 8 workers. Run 2 (A7) took 1 h 1 min for
Protocol A and 44 min for its Protocol B repeat. For revenue, Protocol A costs
4.2 min for LightGBM and 0.3 min for Ridge. Protocol B costs 248 and 17 min.

## 4. Results

Protocol A unless stated. Bold: the lowest MAE in the row.

### 4.1 MAE by target and horizon

The baseline to beat is the best NB02 baseline of each cell.

| Target | h | Baseline to beat | ETS | LightGBM | Ridge | ElasticNet |
|---|---|---|---|---|---|---|
| Revenue | 1 | 0.0574 | 0.0495 | **0.0477** | 0.0522 | 0.0517 |
| | 2 | 0.0806 | **0.0655** | 0.0688 | 0.0720 | 0.0685 |
| | 3 | 0.0906 | **0.0768** | 0.0823 | 0.0954 | 0.0879 |
| | 4 | 0.0906 | **0.0881** | 0.0934 | 0.1032 | 0.0952 |
| Operating income | 1 | 0.0150 | **0.0121** | **0.0121** | 0.0135 | 0.0133 |
| | 2 | 0.0165 | **0.0137** | 0.0139 | 0.0146 | 0.0144 |
| | 3 | 0.0167 | **0.0151** | **0.0151** | 0.0158 | 0.0157 |
| | 4 | 0.0170 | 0.0166 | **0.0161** | 0.0167 | 0.0167 |
| EBITDA | 1 | 0.0150 | 0.0123 | **0.0122** | 0.0135 | 0.0134 |
| | 2 | 0.0167 | 0.0141 | **0.0140** | 0.0147 | 0.0146 |
| | 3 | 0.0169 | 0.0155 | **0.0150** | 0.0160 | 0.0160 |
| | 4 | 0.0171 | 0.0168 | **0.0162** | 0.0169 | 0.0172 |
| Free cash flow | 1 | 0.0200 | **0.0176** | **0.0176** | 0.0180 | 0.0181 |
| | 2 | 0.0203 | **0.0188** | 0.0190 | 0.0190 | 0.0191 |
| | 3 | 0.0206 | 0.0198 | **0.0192** | 0.0194 | **0.0192** |
| | 4 | 0.0209 | 0.0207 | 0.0204 | **0.0200** | 0.0202 |

### 4.2 Against the baseline, and against ETS

One-sided p that the model is better:

| Target | h | LightGBM vs baseline | p | LightGBM vs ETS | p |
|---|---|---|---|---|---|
| Revenue | 1 | −16.9 % | **0.000** | −3.6 % | 0.133 |
| | 2 | −14.6 % | **0.002** | +5.1 % | 0.770 |
| | 3 | −9.1 % | 0.107 | +7.2 % | 0.822 |
| | 4 | +3.1 % | 0.630 | +5.9 % | 0.802 |
| Operating income | 1 | −19.3 % | **0.000** | −0.3 % | 0.478 |
| | 2 | −15.9 % | **0.000** | +1.0 % | 0.588 |
| | 3 | −9.9 % | **0.001** | −0.3 % | 0.472 |
| | 4 | −5.1 % | **0.010** | −3.1 % | 0.167 |
| EBITDA | 1 | −18.4 % | **0.000** | −0.5 % | 0.452 |
| | 2 | −16.0 % | **0.000** | −1.0 % | 0.404 |
| | 3 | −11.5 % | **0.001** | −3.0 % | 0.234 |
| | 4 | −5.2 % | **0.017** | −3.9 % | 0.049 |
| Free cash flow | 1 | −12.2 % | **0.000** | 0.0 % | 0.497 |
| | 2 | −6.5 % | **0.001** | +0.9 % | 0.612 |
| | 3 | −6.6 % | **0.000** | −2.9 % | 0.125 |
| | 4 | −2.7 % | 0.082 | −1.6 % | 0.257 |

- **Against the baseline: 13 of 16 cells** are significant. The other three
  are revenue at h = 3 and 4, and free cash flow at h = 4.
- **Against ETS: a tie.** One of 16 cells has p < 0.05 (EBITDA, h = 4, 0.049),
  about what chance alone would give.
- **One year ahead, there is progress.** NB03 found no model that beats
  seasonal naive at h = 4. LightGBM does on operating income and EBITDA. Its
  gain over ETS there is small.
- **Ridge and ElasticNet are worse than ETS** at h = 1 on revenue (+5.6 and
  +4.5 %), operating income (+11.7 and +9.9 %) and EBITDA (+10.3 and +9.1 %).

**The gain is broad.** Companies (of 60) with an h = 1 MAE worse than seasonal
naive's:

| Model | Revenue | Op. income | EBITDA | FCF |
|---|---|---|---|---|
| LightGBM | 3 | 6 | 6 | 6 |
| ETS | 4 | 8 | 10 | 15 |
| ElasticNet | 7 | 17 | 17 | 19 |
| Ridge | 5 | 15 | 14 | 18 |

LightGBM is worse than ETS on 27, 27, 26 and 32 of the 60 companies: neither
wins across the board. On free cash flow LightGBM fails on far fewer companies
than ETS (6 against 15), although their MAEs are equal.

### 4.3 T1: pooling helps

LightGBM, Protocol A, h = 1:

| Target | Pooled | Local | Local is worse by | Holm p | Verdict |
|---|---|---|---|---|---|
| Revenue | 0.0477 | 0.0522 | 9.3 % | 0.0015 | **Beats** |
| Operating income | 0.0121 | 0.0136 | 12.6 % | 0.0015 | **Beats** |
| EBITDA | 0.0122 | 0.0135 | 10.8 % | 0.0015 | **Beats** |
| Free cash flow | 0.0176 | 0.0192 | 9.3 % | 0.0012 | **Beats** |

The local model was given an advantage: it could also use smaller leaves, and
its settings were chosen on all 60 companies' validation rows. Local is worse
at h = 2 to 4 too (3 to 19 %).

**Which companies to pool (D21).** Change in LightGBM's MAE against pooling all
60, over the 16 cells:

| Grouping | Change | Reading |
|---|---|---|
| Within sector | +0.7 to +7.3 % | Worse in every cell |
| Within three volatility groups | −1.5 to +2.3 % | No clear difference |
| One model per company | +3.4 to +19.1 % | Worse in every cell |

More companies is better than more similar companies. Whether to adopt a
grouping is decided in NB08.

### 4.4 T2: macro adds nothing

LightGBM, Protocol A, h = 1:

| Target | With macro | Without | Holm p | Verdict |
|---|---|---|---|---|
| Revenue | 0.0477 | 0.0479 | 1.0 | Does not beat |
| Operating income | 0.0121 | 0.0120 | 1.0 | Does not beat |
| EBITDA | 0.0122 | 0.0121 | 1.0 | Does not beat |
| Free cash flow | 0.0176 | 0.0177 | 1.0 | Does not beat |

- **The placebo agrees.** With the macro quarters in a random order, the MAE at
  h = 1 changes by −0.3 to +0.9 % (mean of five orders). Real macro is worth no
  more than shuffled macro.
- **On revenue at longer horizons, macro seems to hurt.** Without it,
  LightGBM's MAE falls 7.0 % at h = 3 and 6.9 % at h = 4 (p = 0.043 and 0.006,
  descriptive); Ridge's falls 15.3 and 11.1 %. A likely reason, not checked:
  macro has one value per quarter, so 60 rows share it, and the models fit
  patterns of past periods that do not repeat.

### 4.5 What each feature group is worth

Change in LightGBM's MAE without the group (positive: the group helps):

| Without | Revenue, h = 1 | Op. income | EBITDA | FCF | Range over h = 1 to 4 |
|---|---|---|---|---|---|
| Own history | +6.7 % | +5.7 % | +5.1 % | +5.5 % | +0.2 to +10.8 % |
| Naive anchor | +9.4 % | +4.3 % | +3.6 % | +0.8 % | −0.8 to +9.4 % |
| Sector | +0.6 % | +0.6 % | +1.0 % | +1.5 % | −1.0 to +1.6 % |
| Margins | −0.8 % | +0.8 % | +0.3 % | +0.2 % | −0.8 to +1.1 % |
| Target quarter | −0.3 % | 0.0 % | +0.5 % | +1.1 % | −1.2 to +1.1 % |
| Flags | −0.5 % | −0.8 % | −0.4 % | +0.1 % | −2.5 to +1.1 % |
| Macro | +0.3 % | −0.5 % | −1.1 % | +0.5 % | −7.0 to +0.6 % |

Two groups carry the forecast: **the company's own history and the naive
anchor**. Everything else moves the MAE by 2.5 % or less, except macro on revenue.

**The revenue target.** Expressed as growth over the same quarter last year
(`log_diff4`), revenue's MAE is 5.0, 5.6 and 9.5 % lower at h = 2, 3 and 4, and
2.2 % higher at h = 1. At h = 4 that is 0.0845, below seasonal naive's 0.0906
and ETS's 0.0881. **This is not NB04's result:** it was seen on the test rows,
so adopting it now would select on them. NB08 may consider it, with that
warning.

### 4.6 Short histories (Protocol B)

**LightGBM against ETS, MAE at h = 1:**

| Target | Model | H = 8 | 12 | 20 | 40 | All |
|---|---|---|---|---|---|---|
| Revenue | LightGBM | **0.0502** | **0.0486** | **0.0486** | **0.0486** | **0.0486** |
| | ETS | 0.0755 | 0.0667 | 0.0536 | 0.0504 | 0.0495 |
| Operating income | LightGBM | **0.0125** | **0.0124** | **0.0124** | 0.0124 | 0.0124 |
| | ETS | 0.0134 | 0.0134 | 0.0126 | **0.0123** | **0.0121** |
| EBITDA | LightGBM | **0.0126** | **0.0125** | **0.0125** | **0.0125** | 0.0125 |
| | ETS | 0.0136 | 0.0136 | 0.0128 | 0.0127 | **0.0123** |
| Free cash flow | LightGBM | **0.0179** | **0.0177** | **0.0177** | **0.0177** | 0.0177 |
| | ETS | 0.0220 | 0.0217 | 0.0195 | 0.0182 | **0.0176** |

**Over the four targets and four horizons (16 cells per H, descriptive):**

| H | LightGBM has the lower MAE | With p < 0.05 | Change against ETS |
|---|---|---|---|
| 8 | 16 | 15 | −33.5 to −3.5 % |
| 12 | 16 | 14 | −27.0 to −5.8 % |
| 20 | 13 | 6 | −9.3 to +2.7 % |
| 40 | 12 | 1 | −4.5 to +3.1 % |
| All | 6 | 0 | −2.8 to +7.8 % |

- **This is the clearest advantage of a pooled model.** ETS must learn a
  company from its own few quarters. LightGBM already learned from 59 others.
- **12 quarters are enough.** LightGBM's forecasts are identical from H = 12 on:
  12 quarters fill every feature. At H = 8 it is at most 6 % worse.
- **A company the model never saw costs little.** With full history, its h = 1
  MAE is 1 to 3 % higher than under Protocol A (revenue 0.0486 against 0.0477).
- **On revenue, LightGBM beats the hardest baseline with 8 quarters:** 0.0502
  against 0.0574 for seasonal naive with growth. No NB03 model did so before
  H = 20.

**Minimum viable H** (NB03 R7: no worse than seasonal naive at every horizon):

| Model | Revenue | Op. income | EBITDA | FCF |
|---|---|---|---|---|
| LightGBM, Ridge, ElasticNet | none | 8 | 8 | 8 |
| ETS (NB03) | none | 20 | 40 | none |

Revenue is "none" because of h = 4 alone.

### 4.7 Prediction intervals

- **At h = 1 coverage is close to nominal** for the three models: 80 % intervals
  hold 80 to 81 %, 90 % hold 89 to 91 %, 95 % hold 95 to 96 %.
- **Revenue covers too much from h = 2:** the 80 % intervals hold 83 to 87 %.
  NB03 found the same at h = 4, with the same likely cause, not checked: the
  calibration origins (2019-Q2 to 2022-Q1) include 2020.
- **Widths follow the errors.** Mean width of the 80 % interval at h = 1,
  LightGBM against ETS: revenue 0.182 and 0.177, operating income 0.036 and
  0.037, EBITDA 0.036 and 0.038, free cash flow 0.058 and 0.057.
- **Intervals do not narrow with more history** (NB02 A6's open question). From
  H = 8 to full history, the median width falls in only 59 of 144 cells.
- **Technology revenue, 2025 to 2026** (NB02 R8's open question): growth
  features help, but do not solve it. LightGBM's 80 % intervals held 56 % of
  the values at each of the last two origins (seasonal naive 44 %). With nine
  companies per origin, one company is 11 points.

### 4.8 By sector, and what moves the forecast

LightGBM's h = 1 MAE against ETS's, the largest differences:

| LightGBM is better | | LightGBM is worse | |
|---|---|---|---|
| Revenue, Consumer Cyclical | −22 % | Revenue, Energy | +24 % |
| Revenue, Communication Services | −21 % | EBITDA, Materials | +23 % |
| Revenue, Materials | −14 % | Operating income, Materials | +20 % |
| Free cash flow, Utilities | −13 % | Free cash flow, Materials | +15 % |

Sectors hold few companies, so these are hints for NB08, not findings.
Energy is the hardest sector for revenue at every horizon, but it is not why
h = 4 fails: without Energy, LightGBM has 0.0839 and seasonal naive 0.0853
(p = 0.42).

**SHAP values** (LightGBM's final fit, h = 1, training rows; the notebook's
sections 6.5 and 6.6):

- The naive anchor leads on revenue, operating income and EBITDA. On free cash
  flow, growth four quarters ago leads.
- High growth four quarters ago lowers the forecast on every target.
- Macro is 13 to 21 % of the total on revenue and 4 to 8 % on the others. **It
  moves the revenue forecast without improving it (4.4)**: influence is not
  accuracy.
- S&P 500 (D24): on revenue its mean effect is 0.0028 in Energy, 0.0022 in
  Consumer Cyclical and Industrials, 0.0018 in Consumer Defensive and 0.0016 in
  Healthcare. The order is as expected; the differences are very small.

SHAP values describe the model, not cause and effect.

### 4.9 R11: the first condition for CatBoost is met

LightGBM against each linear model, h = 1, one-sided p:

| Target | vs Ridge | p | vs ElasticNet | p | Both? |
|---|---|---|---|---|---|
| Revenue | −8.6 % | 0.000 | −7.7 % | 0.000 | **Yes** |
| Operating income | −10.7 % | 0.000 | −9.3 % | 0.001 | **Yes** |
| EBITDA | −9.8 % | 0.000 | −8.8 % | 0.001 | **Yes** |
| Free cash flow | −2.1 % | 0.088 | −2.5 % | 0.081 | No |

One target was enough. Trees are what helps, so a second tree model is a fair
question. The author decided not to pursue it (section 9).

## 5. Points to disclose

### 5.1 One period

The 16 test origins run from 2022 to 2026: inflation and rate rises. The
ranking could differ in another period. The test has 15 degrees of freedom, so
"tied with ETS" means "no difference found", not "proven equal".

### 5.2 Macro values are final revised ones

A real forecaster would have had first releases. This makes T2 conservative:
the models had better macro data than was available, and still did not gain.

### 5.3 LightGBM often chose the largest number of trees

At the scored origins it chose 400 trees, the grid's maximum, in 49 % of its
Protocol A fits (31 to 75 % by cell). More trees might lower its error a
little. The Optuna check could not show it, because it used the same tree
values (spec R12, R13). The grid was fixed before the run, so the result
stands. A wider grid would be a new experiment with its own run ID (R13).

### 5.4 The shrinkage λ did not matter much

λ = 1 keeps LightGBM's forecast as it is; a lower λ pulls it towards the
baseline. The master plan expected λ to rise towards 1 as training rows grow.
With 60 companies it is already there: the mean λ was 0.90 to 0.99 in every
cell, with no consistent relation to the number of rows (Spearman −0.31 to
+0.30).

### 5.5 SEC values are latest-filed, so some history is restated

*Checked 2026-12-21 on the stored records, without refitting any model.*

**What happens.** SEC's companyfacts API returns every value a company filed
for a period, once per filing: the
[EDGAR API page](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
says `companyconcept` returns "all the XBRL disclosures from a single company
(CIK) and concept", and each fact in the JSON carries its `accn`, `filed`,
`form`, `fy` and `fp`. Ingestion keeps the latest one:

- `src/app/data/sources/sec_edgar/xbrl_facts.py:88-89`: `_latest_filed`
  keeps the fact with the greatest `filed` date.
- `src/app/data/sources/sec_edgar/xbrl.py:117, 125`: a native quarter comes
  from `latest_fact_per_period`.
- `xbrl.py:172-200`: a quarter derived as a total minus earlier quarters takes
  the first-reported value when both agree, else the one nearer the previous
  quarter.

So a quarter's history can hold a restatement filed after a forecast origin:
a real forecaster at that origin saw the original value.

**Examples** (revenue, USD millions; SEC companyfacts, fetched 2026-12-21):

| Quarter | First reported | Latest, in the panel |
|---|---|---|
| KO Q2 2018 | 8,927 — 10-Q filed 2018-07-26, accn 0000021344-18-000032 | 9,421 — 10-Q filed 2019-07-25, accn 0000021344-19-000034 |
| KO Q4 2017 (year minus 9 months, 27,898) | 7,512 — year 35,410, 10-K filed 2018-02-23, accn 0000021344-18-000008 | 8,314 — year 36,212, 8-K filed 2019-09-20, accn 0000021344-19-000039 |
| IBM Q1 2021 | 17,730 — 10-Q filed 2021-04-27, accn 0001558370-21-004922 | 13,187 — 10-Q filed 2022-04-26, accn 0001558370-22-005983 (after the Kyndryl spin-off) |
| AT&T Q1 2022 | 38,105 — 10-Q filed 2022-05-03, accn 0000732717-22-000042 | 29,712 — 10-K filed 2023-02-13, accn 0000732717-23-000011 (after the WarnerMedia spin-off) |

The two KO quarters were already recorded in
[`sec-companyfacts-coverage.md`](../specs/sec-companyfacts-coverage.md).

**How much.** For each native quarterly fact, first-filed against latest-filed
value, keeping only quarters whose latest value matches the frozen panel.
Revenue and operating income only, so this is a lower bound.

| Target | Quarters checked | Moved by more than 0.5 % of revenue | Companies | Median move |
|---|---|---|---|---|
| Revenue | 3,030 | 134 (4.4 %) | 32 | 7.8 % of revenue |
| Operating income | 2,665 | 130 (4.9 %) | 27 | 1.3 % of revenue |

The largest are spin-off and discontinued-operations recasts (IBM 2021, AT&T
2021–22, APD 2016, ABT 2012). 46 of the operating-income cases are 2017
quarters, recast for the pension-cost reclassification adopted in 2018
(ASU 2017-07).

**Effect on the results.** A test row is *affected* if a restated quarter
falls between 8 quarters before its origin (the longest lag a feature reads)
and its target quarter: 13.6 % of Protocol A test rows, 14 companies. The
stored LightGBM, ETS and baseline records were re-scored on the other rows.
Each cell shows the mean difference in MAE across the 16 origins, as a share
of the other model's MAE, with a 95 % interval: Student's t on 15 degrees of
freedom, with the Harvey–Leybourne–Newbold correction and Newey–West
variance up to lag h − 1, the same construction as the Diebold–Mariano test
(NB02 R9). Where that variance estimate came out negative, the plain standard
error of the 16 origins was used. An interval that excludes zero corresponds
to a significant two-sided test at 5 %.

| Target | h | LightGBM vs baseline to beat, all rows | Without affected rows | LightGBM vs ETS, all rows | Without affected rows |
|---|---|---|---|---|---|
| Revenue | 1 | −16.9 [−21.8, −12.0] | −15.2 [−20.4, −10.0] | −3.6 [−10.4, +3.2] | −4.0 [−11.5, +3.5] |
| | 2 | −14.6 [−24.7, −4.4] | −12.2 [−21.1, −3.3] | +5.0 [−11.0, +20.9] | +4.5 [−11.5, +20.5] |
| | 3 | −9.2 [−27.3, +8.9] | −12.6 [−30.3, +5.1] | +7.1 [−11.9, +26.1] | +4.9 [−14.0, +23.7] |
| | 4 | +3.0 [−20.2, +26.3] | −1.2 [−21.1, +18.6] | +5.9 [−10.7, +22.5] | +2.5 [−11.0, +16.1] |
| Operating income | 1 | −19.3 [−27.8, −10.7] | −18.8 [−27.7, −9.9] | −0.2 [−8.4, +8.0] | +1.0 [−7.0, +9.0] |
| | 2 | −15.9 [−20.1, −11.6] | −15.1 [−18.6, −11.7] | +1.1 [−8.6, +10.7] | +4.3 [−5.6, +14.2] |
| | 3 | −9.9 [−16.2, −3.7] | −10.0 [−16.7, −3.3] | −0.3 [−12.0, +11.3] | +1.6 [−9.4, +12.7] |
| | 4 | −5.1 [−6.8, −3.4] | −4.5 [−9.5, +0.5] | −3.1 [−9.1, +2.9] | −2.4 [−3.8, −0.9] |
| EBITDA | 1 | −18.4 [−26.5, −10.4] | −17.9 [−26.1, −9.7] | −0.4 [−7.7, +6.9] | +0.6 [−6.7, +7.8] |
| | 2 | −16.0 [−22.4, −9.6] | −15.9 [−21.2, −10.6] | −0.9 [−8.8, +6.9] | +1.4 [−5.9, +8.6] |
| | 3 | −11.5 [−18.6, −4.4] | −11.4 [−19.2, −3.7] | −3.0 [−12.8, +6.9] | −0.9 [−10.8, +9.0] |
| | 4 | −5.2 [−9.3, −1.0] | −3.2 [−9.9, +3.6] | −3.9 [−7.0, −0.7] | −2.4 [−7.7, +3.0] |
| Free cash flow | 1 | −12.2 [−17.8, −6.5] | −11.5 [−16.3, −6.7] | −0.0 [−4.6, +4.6] | +1.1 [−4.3, +6.5] |
| | 2 | −6.5 [−9.9, −3.2] | −7.0 [−9.1, −4.9] | +0.9 [−6.2, +8.0] | +1.3 [−6.6, +9.3] |
| | 3 | −6.6 [−10.5, −2.8] | −7.2 [−11.4, −2.9] | −2.9 [−8.2, +2.5] | −2.6 [−7.9, +2.7] |
| | 4 | −2.7 [−5.4, +0.1] | −3.9 [−6.0, −1.7] | −1.6 [−7.4, +4.2] | −2.3 [−8.1, +3.4] |

- **Every conclusion at h = 1 to 3 holds** without the affected rows: the same
  cells beat the baseline, and LightGBM stays tied with ETS.
- **At h = 4 the gains are small and fragile.** Against the baseline,
  operating income and EBITDA lose significance without the affected rows,
  and free cash flow gains it. Read h = 4 as "about as good as seasonal
  naive", not as a win.
- **Why not re-run.** A first-reported panel would mean a new data freeze and
  re-running NB00 to NB04 (more than 18 hours of computing for NB03 and NB04
  alone), and new run IDs beside the registered ones. The check above shows
  the registered conclusions do not depend on the restated rows, so the
  issue is disclosed rather than re-run.

**Reproduced 2026-12-21** from SEC companyfacts and the stored records, with
the one-sided Diebold–Mariano test the thesis uses everywhere. Repeat it with
`uv run python -m app.playground.restatement_check` (reads SEC; ignores
filings after the 2026-10-30 freeze):

- Restated quarters: 5.0 % of operating income (133 of 2,668, 27 companies);
  5.1 to 5.7 % of revenue, depending on whether a change of tag counts. The
  higher revenue share includes scale typos in filings (KMB 2009, MDT 2010).
- Affected Protocol A rows: 13.3 %, 14 companies.
- h = 1 to 3: every conclusion holds.
- h = 4 against the baseline, without affected rows: **operating income keeps
  its advantage** (−5.2 %, p = 0.015), EBITDA loses it (−3.9 %, p = 0.081) and
  free cash flow gains it (−3.8 %, p = 0.013). The table above says operating
  income loses it because its intervals are two-sided. The thesis reports
  these one-sided results.

**For the thesis (limitations), first draft; the thesis's text is
`sec:limites-nb04`:**

> SEC financial values are taken from each period's most recent filing, so
> part of the history reflects restatements filed after the forecast origin,
> mainly spin-off recasts (IBM 2021, AT&T 2021–22) and the 2018
> reclassification of pension costs. Comparing first-filed with latest-filed
> XBRL facts, 4.4 % of revenue quarters and 4.9 % of operating-income quarters
> differ by more than 0.5 % of revenue; they touch 13.6 % of Protocol A test
> rows. Baselines and models read the same panel, so comparisons between them
> are fair, but absolute errors may be slightly optimistic. Excluding the
> affected rows leaves every conclusion at h = 1 to 3 unchanged; one year
> ahead, the small gains over the baseline are not robust.

## 6. Pros and cons of each model

| Model | Pros | Cons | Verdict |
|---|---|---|---|
| **LightGBM** | Best of the three at h = 1; beats the baseline in 13 of 16 cells; beats ETS clearly with 12 quarters or fewer; needs no history of the company in training; accepts missing features | Only ties ETS with full history; revenue h = 4 unsolved; slowest (4 h of computing for revenue under Protocol B); needs SHAP to explain it | **Carry into NB08**, beside ETS |
| **ElasticNet** | Fast; every fit converged; ties LightGBM on free cash flow, and on revenue at h = 2 | Worse than ETS at h = 1 on three targets | The linear reference |
| **Ridge** | Fastest; best free cash flow MAE at h = 4 | Worst of the three on revenue at every horizon; most harmed by macro there | A diagnostic model |
| ETS (NB03) | As good as LightGBM with full history; fast; simple to explain | Weak below 20 quarters | **Carry into NB08** |

## 7. What you can and cannot claim

**You can claim:**

- One pooled LightGBM forecasts better than one LightGBM per company, on all
  four targets, one quarter ahead (T1, corrected for four tests).
- No evidence that macro data improves the forecast, in per-company ARIMA
  (NB03) or in a pooled LightGBM (T2). The placebo supports it.
- LightGBM beats the hardest naive baseline one quarter ahead on all four
  targets.

**Be careful with:**

1. **"Machine learning beats the classical models."** It does not here: with
   full history, LightGBM and ETS are tied. Say *"LightGBM matches the best
   statistical model with full history, and has a lower error when the company
   has 12 quarters or fewer."*
2. **The short-history result (4.6).** It is strong and consistent, but it was
   not a registered test. Call it descriptive evidence.
3. **"Macro does not matter."** Say *"these macro series, used this way, did
   not improve the forecasts."* Margins and growth may already hold the effect.
4. **"Macro hurts."** Only on revenue at h = 3 and 4, and only descriptively.
5. **`log_diff4` at h = 4 (4.5).** Do not present it as solving revenue one
   year ahead.
6. **The variants.** None replaces a registered model.
7. **Gains one year ahead.** At h = 4 they are small and change with the
   restated rows: EBITDA's does not survive removing them, and operating
   income's does only on the one-sided test (5.5). Call them *"indications."*

## 8. Questions a committee is likely to ask

- *Why use LightGBM if ETS ties it?* For companies with little history, where
  ETS is weak, and because one model serves every company, new ones included.
- *Why does pooling help if companies are so different?* A company has 27 to 75
  training rows, too few for trees. The targets are growth or shares of
  revenue, so companies of any size are comparable.
- *Why is the sector model worse, if its companies are more alike?* It has
  fewer rows, and the pooled model already sees the sector as a feature.
- *Did you tune enough?* The grid was checked against a 50-trial Optuna search
  on data up to 2017: no clear loss. The tree count is the exception (5.3).
- *Why not a neural network or CatBoost?* Foundation models come in a later
  notebook. CatBoost is the same family as LightGBM, which already ties ETS, so
  it would not change the conclusion's question (R11). It was not run.
- *How do you know the test data did not guide the choices?* The grids, tests
  and variants were committed before the first test error, and every record
  names its commit.
- *Did the models see restated data?* Yes, the SEC values are latest-filed.
  Without the 13.6 % of test rows a restatement touches, every conclusion at
  h = 1 to 3 holds (5.5).

## 9. Decisions and open items

- **CatBoost is not used** (the author's decision, 2026-12-21; reasons in spec
  R11). It would compare two tree libraries, not two approaches. It was never
  run, so do not say it is worse.
- **NB08:** ETS and LightGBM in the Model Confidence Set; whether to adopt
  volatility groups; whether to consider `log_diff4` for revenue, knowing it
  was seen on the test rows; whether combining ETS and LightGBM helps, since
  each wins on about half of the companies.
- **NB09:** the production image needs `libgomp1` before it can serve LightGBM.
- **Thesis:** use sections 1, 4, 5 and 7 of this note.
- **Charts:** section 6 of `04_ml_models.ipynb`, and the eight W&B runs
  `nb04-tabular-{target}-{A|B}`. To redraw them, run cell 1 and section 6. They
  read `data/sweeps/nb04/full-81b7e7e2b529`, which git ignores: keep that
  folder.
