# NB05 results: does a neural network (LSTM) forecast better than LightGBM?

Run `run-8f0f8b139ae549a8b15cc4805229e570`, commit `52ae788`, data freeze
`thesis_2026-10-30`, harness `nb02-v1.3.0`; finished 2026-12-29. Spec
[`nb05-neural-models.md`](../specs/nb05-neural-models.md), plan
[`nb05-neural-models.md`](../plans/nb05-neural-models.md). Numbers come from the
stored records (`data/results/`) and the notebook's outputs. Three analyses were
made on the same records outside the notebook (2026-12-29): the errors by company
and by sector (4.2), and LightGBM with groups against ETS (4.4). LightGBM is NB04's
(`run-5a974f3077d44be4b470fc4f7446a8f7`), except in Protocol B, where it was run
again with groups. ETS is NB03's (`run-d1f95425707e453584aaae0c96ce01d0`).

Sections 2.1 to 2.7 of the [NB03 note](nb03-results-and-model-comparison.md)
explain the data, the error scale, both protocols, the intervals and the
significance test. They apply here unchanged.

## 1. The answer in six lines

1. **No. The LSTM is worse than LightGBM on all four targets**, one quarter ahead.
   Its error is 12 to 22 % higher, and the difference is too large to be luck
   (Holm p ≤ 0.0017).
2. **It is not bad luck of one seed.** In all 16 cases, the gap to LightGBM is
   larger than the range of five seeds.
3. **It also has a higher error than ETS** in all 16 cases, when the model knows
   the company.
4. **It is not clearly better than a simple rule.** It has the lower error in 6 of
   16 cases, and none of them is a clear difference.
5. **It does not solve the new-company case.** With 8 or 12 quarters, it has a lower
   error than ETS in 8 of 32 cases. LightGBM does in all 32.
6. **It costs more to run:** 2.2 times the memory and 2.3 times the disk space for
   libraries. It still fits in 2 GB.

**Exit criterion: met.** The LSTM's result is reported honestly, and it loses.

## 2. What is new in this experiment

### 2.1 The model

| | LightGBM (NB04) | LSTM (NB05) |
|---|---|---|
| What it reads | A table of features that we designed | The company's own past, in order |
| Also | Sector, quarter, margins, macro | Sector and target quarter |
| Trained on | All companies at once | All companies at once |
| Its settings | Chosen again at every origin | **Chosen once, on data up to 2015, and frozen** |

There is one fit per horizon, as in NB04.

### 2.2 Protocol B hides six companies at a time

NB04 hid one company at a time. For an LSTM that needs 28,320 fits, so NB05 hides
10 groups of 6. No group has two companies of the same sector, and no company is
forecast by a model that was trained on it. LightGBM was run again in the same way,
and only that run is compared with the LSTM.

### 2.3 What was fixed in advance

Before any test error was read: the grid, the 16 chosen settings, the scored seed,
the one official test with its correction, and the rules for NHITS and for the
checks against ETS.

**Every p-value outside 4.1 is descriptive and not corrected.** With hundreds of
comparisons, some fall below 0.05 by chance.

## 3. Did the run do what it should? (acceptance)

| Check | Result |
|---|---|
| A1, same rows as LightGBM | Yes, in all 16 target × horizon cells |
| A2, A3, A6, no look-ahead, no forbidden input | Covered by the test suite |
| A4, every row has a forecast | Yes: 716,955 records, none without a forecast |
| A5, the groups | Yes: 10 groups of 6, none with two companies of one sector |
| A7, only the allowed comparisons | Yes |
| A8, settings committed before any test error | Yes, commit `52ae788` |
| A9, the official test | Reported, all four targets (4.1) |
| A10, same seed, same forecast | Yes, on the GPU: the largest difference is 0 |
| A11, five seeds, one scored | Reported (4.3) |
| A12, the NHITS decision | NHITS does not join (spec R9) |
| A13, R10's reports | Reported (section 4) |
| A14, stop and continue | Covered by the test suite. The author also stopped and continued the full run |
| A15, earlier records unchanged | Yes, the 53 earlier files have the same fingerprint |
| A16, the app without torch | Yes: the app's image starts without it (`GET /health` answers 200, 2026-12-29), and `poe check` passes |
| A17, close losses to ETS checked | Yes, 2 checks (4.4) |
| A18, memory, size and time | Reported (4.6) |
| A19, the Optuna check | The grid holds (spec R5) |
| A20, everything in W&B | Yes: 10 runs, nothing missing |

## 4. Results

All numbers are MAE (the average error), so lower is better. A percentage is how
much higher (+) or lower (−) the LSTM's MAE is.

### 4.1 The official test

LSTM against LightGBM, Protocol A, h = 1. The test looks in both directions.

| Target | LSTM | LightGBM | Change | Holm p | Verdict |
|---|---|---|---|---|---|
| Revenue | 0.0560 | 0.0477 | +17 % | 0.0017 | **Worse** |
| Operating income | 0.0140 | 0.0121 | +16 % | 0.0001 | **Worse** |
| EBITDA | 0.0149 | 0.0122 | +22 % | 0.0001 | **Worse** |
| Free cash flow | 0.0197 | 0.0176 | +12 % | 0.0001 | **Worse** |

### 4.2 Companies the model has seen (Protocol A)

Bold: the lowest MAE in the row. The baseline to beat is the best simple rule.

| Target | h | Baseline to beat | ETS | LightGBM | LSTM | LSTM vs LightGBM | vs ETS | vs baseline |
|---|---|---|---|---|---|---|---|---|
| Revenue | 1 | 0.0574 | 0.0495 | **0.0477** | 0.0560 | +17 % | +13 % | −3 % |
| | 2 | 0.0806 | **0.0655** | 0.0688 | 0.0767 | +11 % | +17 % | −5 % |
| | 3 | 0.0906 | **0.0768** | 0.0823 | 0.0877 | +7 % | +14 % | −3 % |
| | 4 | 0.0906 | **0.0881** | 0.0934 | 0.0986 | +6 % | +12 % | +9 % |
| Operating income | 1 | 0.0150 | **0.0121** | **0.0121** | 0.0140 | +16 % | +15 % | −7 % |
| | 2 | 0.0165 | **0.0137** | 0.0139 | 0.0177 | +27 % | +29 % | +7 % |
| | 3 | 0.0167 | **0.0151** | **0.0151** | 0.0200 | +33 % | +32 % | +20 % |
| | 4 | 0.0170 | 0.0166 | **0.0161** | 0.0232 | +44 % | +39 % | +37 % |
| EBITDA | 1 | 0.0150 | 0.0123 | **0.0122** | 0.0149 | +22 % | +22 % | 0 % |
| | 2 | 0.0167 | 0.0141 | **0.0140** | 0.0170 | +22 % | +20 % | +2 % |
| | 3 | 0.0169 | 0.0155 | **0.0150** | 0.0198 | +32 % | +28 % | +17 % |
| | 4 | 0.0171 | 0.0168 | **0.0162** | 0.0223 | +37 % | +32 % | +30 % |
| Free cash flow | 1 | 0.0200 | **0.0176** | **0.0176** | 0.0197 | +12 % | +12 % | −2 % |
| | 2 | 0.0203 | **0.0188** | 0.0190 | 0.0215 | +13 % | +14 % | +6 % |
| | 3 | 0.0206 | 0.0198 | **0.0192** | 0.0218 | +13 % | +10 % | +6 % |
| | 4 | 0.0209 | 0.0207 | **0.0204** | 0.0234 | +15 % | +13 % | +12 % |

- **Against LightGBM: higher in 16 of 16 cells**, 13 of them with p < 0.05. The
  other three are revenue at h = 2, 3 and 4.
- **Against ETS: higher in 16 of 16 cells**, all with p < 0.05.
- **Against the simple rule: lower in 6 of 16 cells**, none with p < 0.05: the four
  targets at h = 1, and revenue at h = 2 and 3. At h = 4 it is higher on all four.
- **Operating income and EBITDA get worse with the horizon.** The gap to LightGBM
  grows from 16 and 22 % at h = 1 to 44 and 37 % at h = 4.

**The loss is broad.** At h = 1 the LSTM is worse than LightGBM in all nine sectors,
on all four targets. It is better on 13, 14, 14 and 7 of the 60 companies (revenue,
operating income, EBITDA, free cash flow).

### 4.3 Is it luck of the seed?

MAE of five seeds, Protocol A, h = 1. Only seed 1 is scored.

| Target | Seed 1 | 2 | 3 | 4 | 5 | LightGBM |
|---|---|---|---|---|---|---|
| Revenue | 0.0560 | 0.0560 | 0.0554 | 0.0528 | 0.0527 | **0.0477** |
| Operating income | 0.0140 | 0.0142 | 0.0141 | 0.0144 | 0.0142 | **0.0121** |
| EBITDA | 0.0149 | 0.0148 | 0.0148 | 0.0151 | 0.0145 | **0.0122** |
| Free cash flow | 0.0197 | 0.0198 | 0.0200 | 0.0200 | 0.0198 | **0.0176** |

**No.** Even the best of the five seeds is worse than LightGBM. The same is true at
h = 2, 3 and 4. Revenue moves the most between seeds: seed 1 is one of its worst at
h = 1. The average of the five is 14 % above LightGBM, against 17 % for seed 1.

### 4.4 New companies (Protocol B)

**MAE at h = 1 by quarters of history.** LightGBM learned from the same 54 companies.

| Target | Model | H = 8 | 12 | 20 | 40 | All |
|---|---|---|---|---|---|---|
| Revenue | LSTM | 0.0678 | 0.0588 | 0.0534 | 0.0534 | 0.0534 |
| | LightGBM | **0.0516** | **0.0490** | **0.0490** | **0.0490** | **0.0490** |
| | ETS | 0.0755 | 0.0667 | 0.0536 | 0.0504 | 0.0495 |
| Free cash flow | LSTM | 0.0223 | 0.0210 | 0.0201 | 0.0201 | 0.0201 |
| | LightGBM | **0.0179** | **0.0178** | **0.0178** | **0.0178** | 0.0178 |
| | ETS | 0.0220 | 0.0217 | 0.0195 | 0.0182 | **0.0176** |

Operating income and EBITDA are not shown: there the LSTM is above both models at
every history.

**Over the four targets and four horizons (16 cells per H):**

| H | LSTM below LightGBM | LSTM below ETS | LightGBM below ETS |
|---|---|---|---|
| 8 | 0 | 3 | 16 |
| 12 | 0 | 5 | 16 |
| 20 | 1 (a tie) | 1 | 13 |
| 40 | 1 (a tie) | 0 | 9 |
| All | 1 (a tie) | 0 | 5 |

- **LightGBM is still the best choice for a new company.** The LSTM never clearly
  has the lower error. The tie is revenue at h = 4, from 20 quarters.
- **The LSTM's best cases against ETS** are revenue at h = 1 with 8 and 12 quarters:
  −10 and −12 %. The groups cannot explain them, because they are a disadvantage for
  the LSTM only.
- **NB04's short-history finding holds again.** With 54 training companies instead
  of 59, LightGBM still has a lower error than ETS in all 32 cells with 8 or 12
  quarters.

**The two checks.** Two losses to ETS were under 5 %, so those cases ran again with
one company hidden at a time. **Both are still losses:**

| Case | LSTM, groups | LSTM, one at a time | ETS |
|---|---|---|---|
| Revenue, h = 2, 12 quarters | 0.0840 | 0.0906 | **0.0809** |
| Free cash flow, h = 1, 8 quarters | 0.0223 | 0.0222 | **0.0220** |

**What the groups cost.** On LightGBM, very little: its MAE is 0.5 % higher on
average, and 2.7 % at most. The LSTM's cost was measured only in the two checks.

### 4.5 The ranges around the forecasts

- **Coverage is close to nominal at h = 1:** the 80 % ranges hold 80 to 81 % of the
  values, the 90 % ranges 90 %, and the 95 % ranges 94 to 96 %.
- **They cover a little too much at longer horizons:** the 80 % ranges hold 81 to
  84 %. NB03 and NB04 found the same for revenue.
- **The ranges are wider than LightGBM's**, because the errors are larger. Mean width
  of the 80 % range at h = 1:

  | | Revenue | Operating income | EBITDA | Free cash flow |
  |---|---|---|---|---|
  | LSTM | 0.199 | 0.040 | 0.041 | 0.067 |
  | LightGBM | 0.182 | 0.036 | 0.036 | 0.058 |

### 4.6 What each model costs to run

On a small server: 1 CPU, 2 GB of memory, no GPU. Final fits for h = 1.

| | ETS | LightGBM | LSTM | LSTM / LightGBM |
|---|---|---|---|---|
| Peak memory | 217 MB | 281 MB | 614 MB | 2.2 |
| Start time | 2.8 to 2.9 s | 3.6 to 4.0 s | 6.5 to 7.2 s | 1.8 |
| Time for one forecast | under 0.1 ms | 3 to 4 ms | 24 to 28 ms | about 7 |
| Fit again for a new quarter, on the server | 12 to 45 ms per company | — | — | |
| Saved model | 0.3 to 0.4 MB | 0.2 to 1.2 MB | 0.5 to 2.1 MB | |
| Libraries on disk | 0.85 GB (shared) | 0.85 GB (shared) | 2.00 GB | 2.3 |

ETS was added on 2026-12-30, with the same image and script, 5 runs per target. In
the same session LightGBM was measured again and gave the same numbers (281 MB,
3.7 to 3.9 s, 3 to 4 ms). Three things to know:

- ETS is one small model per company. The memory and times are for one company
  (AAPL); the saved model is the file with all 60.
- Its forecast only reads the fitted values, so the fair time for ETS with new data
  is the fit: the median of 60 companies, 45 ms for revenue and 12 to 13 ms for the
  others.
- ETS and LightGBM run in the same image, which holds the libraries of the whole
  app. Their real sizes alone were not measured.

On the laptop, LightGBM on the CPU and the LSTM on the GPU:

| | LightGBM | LSTM |
|---|---|---|
| One final fit | 1.2 to 1.9 s | 2.4 to 5.4 s |
| All of Protocol A, one seed | 0.27 h | 0.95 h |
| All of Protocol B, with groups | 3.81 h | 11.04 h |

The hours add up all the parts. Several ran at once (8 for LightGBM, 3 for the LSTM),
so the wait was shorter. The hardware is different too, so do not read the hours as
an exact ratio.

**Both fit in 2 GB.** Almost all the memory is the libraries, so a smaller LSTM would
not need a smaller server.

## 5. Points to disclose

### 5.1 The LSTM had two disadvantages

- **Its setting was frozen.** LightGBM chose its own again at every origin. Doing
  that with the LSTM would multiply the hours by 24 (spec R5).
- **With groups, it learned from 54 companies instead of 59.** This affects Protocol
  B only. LightGBM had the same disadvantage there; ETS did not (spec R4).

The official test uses Protocol A, so only the first one applies to it. **We did not
measure how much it costs.** The result is about this LSTM, tuned in this way.

### 5.2 The search for settings has limits

12 of the 16 settings use 250 steps, the fewest in the grid. Optuna preferred
learning rates below the grid's lowest. So shorter or slower training might help. The
Optuna check found no clear loss at h = 1, with only eight quarters to look at (spec
R5).

### 5.3 With 8 quarters and h = 4, the LSTM fails on three targets

*Found on 2026-12-29, after the test results were read. Nothing was changed.*

| Target, h = 4, H = 8 | LSTM | LightGBM | LSTM / LightGBM |
|---|---|---|---|
| Operating income | 0.2954 | 0.0169 | 17.5 |
| EBITDA | 0.2440 | 0.0167 | 14.6 |
| Free cash flow | 0.1352 | 0.0204 | 6.6 |

**Why.** Preparing the sequence uses up quarters: some to calculate the yearly
revenue, and h more to line up each value with its quarter. From 8 quarters, only
**one value** is left. The library then scales the sequence by how much its values
vary. One value does not vary, so it is not scaled, and the network reads and
returns numbers of the wrong size.

- **It does not touch the official test**, which uses each company's full history.
- With h = 3 two values are left, and the error is already 50 % above LightGBM's on
  operating income and EBITDA.
- **It is not fixed here.** A fix chosen after reading the test results would not be
  honest. A new version could use another scaler, or refuse to forecast from so
  little data.
- It makes the other lines of these three Protocol B charts look flat.

### 5.4 One period, and restated values

As in NB04 (its sections 5.1 and 5.5): the 16 test origins run from 2022 to 2026, and
SEC values are the latest filed. Both affect every model compared here.

## 6. Pros and cons

| Model | Pros | Cons | Verdict |
|---|---|---|---|
| **LSTM** | Needs no designed features; lower error than ETS on revenue at h = 1 with 8 or 12 quarters; fits in 2 GB | Worse than LightGBM on all four targets; above ETS with full history; fails with 8 quarters and h = 4; twice the memory | **Reported in NB08, not a candidate to prefer** |
| **LightGBM** | Best or tied at h = 1; best with short histories; cheaper to run | Needs designed features | **Carry into NB08** |
| **ETS** | As good as LightGBM with full history | Weak below 20 quarters | **Carry into NB08** |

NB08 makes the final choice, with its own rule.

## 7. What you can and cannot claim

**You can claim:**

- One quarter ahead, this LSTM forecasts worse than a pooled LightGBM on all four
  targets (corrected for four tests).
- The result does not depend on the seed.
- With 60 companies and at most about 75 quarters each, reading the raw sequence did
  not beat features designed with knowledge of the problem.

**Be careful with:**

1. **"Neural networks do not work on financial data."** Only one network was tested.
   Say *"this LSTM, with this amount of data and this tuning, did not improve on
   LightGBM."*
2. **"There is too little data."** It is a likely reason, but it was not tested.
   Nobody trained the LSTM with more companies.
3. **"The LSTM equals the simple rule."** Say *"no clear difference was found at
   h = 1."* At h = 4 it is worse on three of the four targets.
4. **"The LSTM beats ETS for new companies."** Only in 8 of 32 cases with 8 or 12
   quarters, and it is descriptive.
5. **NHITS, GRU and xLSTM.** They were not scored. Never say they are worse.

## 8. Questions a committee is likely to ask

- *Why test an LSTM if it was likely to lose?* The thesis committed to it before any
  result. A negative answer with its evidence is a result.
- *Was the LSTM tuned enough?* It had 24 settings, checked against 50 Optuna tries
  per target on quarters that neither search had seen: no clear loss. The limits are
  in 5.2.
- *Was the comparison fair?* Same companies, quarters, scale and test. The LSTM had
  two disadvantages, which we report (5.1).
- *Why not NHITS?* The rule was fixed first: it joins if the LSTM does not beat the
  simple rule on two or more targets in 2016–2017. It failed on one only.
- *Why six companies at a time?* One at a time needs six times as many fits. On
  LightGBM, the groups changed the error by 0.5 % on average.
- *Was the failure in 5.3 hidden?* No. It is in every table and in the stored
  records.

## 9. Decisions and open items

- **NB08:** ETS and LightGBM are still the two models to beat. The costs in 4.6 are
  its first input for what can be deployed.
- **Possible future work:** another scaler for short histories (5.3), fewer training
  steps and lower learning rates (5.2), and choosing the setting again over time
  (5.1). Each is a new experiment with its own run ID.
- **Thesis:** use sections 1, 4, 5 and 7 of this note.
- **Charts:** section 5 of `05_neural_models.ipynb`, and the W&B runs
  `nb05-neural-{target}-{A|B}`, `nb05-lstm-choosing` and `nb05-serving-cost`.
- **To open the notebook again,** go to commit `3b8771e` first. It names its folder
  after the last commit that changed the code. On newer code it would look for a new,
  empty folder, and the long runs would start again.
- **Files to keep:** `data/sweeps/nb05/full-52ae788d269a` (the notebook reads it) and
  `models/trained/nb05`. Git ignores both, so they exist only on the author's laptop.
