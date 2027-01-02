# NB06 — Foundation models

Status: **accepted by the author on 2027-01-02.** Written 2027-01-01 after an
interview. The author agreed the models (R2), what they read (R3), their settings
(R4), the official test (R5), the rivals (R6) and the check for seen answers (R7).
The last three points were agreed on 2027-01-02: see [Decided last](#decided-last).

Each requirement has two parts. **In plain words** says what we do and why.
**The rule** is what the code must satisfy.

## The idea in one minute

LightGBM and the LSTM learned from our 60 companies. A foundation model arrives
already trained by someone else, on other data. It reads a company's past quarters
and forecasts the next ones, with no training from us.

That could help most where we have little data: a **new company with 8 quarters**.

**NB06 asks: for a new company with little history, does a foundation model
forecast better than LightGBM?**

"No" is also an answer. NB06 is complete with either one, if the evidence is shown.

### Words used here

The words of the [NB05 spec](nb05-neural-models.md#words-used-here) apply: origin,
horizon (h), MAE, Protocol A and B, history (H). New ones:

| Word | Meaning |
|---|---|
| **Foundation model** | A model already trained on a very large amount of other data |
| **Zero-shot** | Used as it comes, with no training on our companies |
| **Synthetic data** | Data invented by a program, not measured in the real world |
| **Weights** | The file with everything the model learned |
| **Contamination** | The model saw the answers, or something close to them, while it was trained |
| **Crossover** | The length of history at which another model starts to be better |

## Problem

1. **For a new company with 8 quarters, does TabPFN-3.5 beat pooled LightGBM?**
2. **How does each model's error change with the length of history,** and where is
   the crossover?

Exit criterion (master plan, NB06): at least one foundation model beats pooled
LightGBM at H = 8 in Protocol B, or the hypothesis is rejected and documented.

## Facts

Measured on 2027-01-01 on the author's laptop (RTX A4000, 8 GB), with data up to
2016-12-31. No error of any of these models was calculated, on any quarter.

- **The errors to beat** (NB04's LightGBM, Protocol B, H = 8, h = 1, MAE): revenue
  0.0502, operating income 0.0125, EBITDA 0.0126, free cash flow 0.0179.
- **All seven models run offline,** with no missing forecast, for revenue and for
  free cash flow, which has negative values (TabICLv2: revenue only).
- **Results repeat.** The same call twice gave identical forecasts for all seven.
- **A company's forecast does not depend on the others.** Sent alone or with the
  other 59, it changed by 0.00008 at most, on log revenue.
- **Time,** for 60 companies and the four horizons in one call:

  | Model | 8 quarters | All history | GPU memory |
  |---|---|---|---|
  | Chronos-3-Synth | 0.2 s | 0.2 s | 1.0 GB |
  | Chronos-3 | 0.1 s | 0.1 s | 1.0 GB |
  | TimesFM 3.0 | 0.3 s | 0.4 s | 1.3 GB |
  | TabPFN-2, one at a time | 27 s | 28 s | 0.1 GB |
  | TabPFN-2, four at once | 9 s | 10 s | not measured |
  | TabPFN-TS-3, one at a time | 24 s | 26 s | 0.3 GB |
  | TabPFN-3.5, one at a time | 32 s | 33 s | 1.0 GB |
  | TabPFN-3.5, four at once | 15 s | 16 s | not measured |

- **TabICLv2** needs about 1 s per origin with 2,032 training rows, and 1.5 s with
  4,064, for one horizon.
- **TabPFN's compile option does not work here.** It needs `triton`, which was not
  found on Windows. It only makes the model faster, so it is off.
- **The libraries install with the project's torch 2.11.0:** `tabpfn-time-series`
  1.4.0, `tabpfn` 10.5.0, `chronos-forecasting` 3.0.0, `timesfm` 3.0.2 and `tabicl`
  2.2.1.

## Requirements

### R1 — Same exam as every other model

**In plain words.** The same companies, quarters and way of measuring errors as in
NB03, NB04 and NB05.

**The rule.**
- The harness stays at `nb02-v1.3.0`, unchanged.
- Four targets, each in its default arm, h = 1 to 4, Protocols A and B, and the
  five histories: 8, 12, 20, 40 and all.
- Every model is scored on the same rows as LightGBM.

### R2 — Seven models, all local

**In plain words.** A model enters only if it passes four rules: we can download
it, we know what it was trained on, its version is fixed, and our data never leaves
the computer.

| Model | Trained on | Licence | Role |
|---|---|---|---|
| **TabPFN-3.5** | Synthetic only | Non-commercial | **Main model** |
| TabPFN-TS-3 | Synthetic only, then synthetic series | Non-commercial | The only TabPFN made for time series |
| TabPFN-2 | Synthetic only | Apache 2.0 with attribution | Older; free for any use |
| Chronos-3-Synth (base) | Synthetic only | Apache 2.0 | Another type of model |
| Chronos-3 (base) | Real, up to 2025-01-15, and synthetic | Apache 2.0 | Shows if real data helps (R7) |
| TimesFM 3.0 | Real and synthetic | Non-commercial | Another type of model |
| TabICLv2 | Synthetic only | BSD-3 | Reads LightGBM's table instead of the series |

**How TabPFN reads a series.** TabPFN is made for tables. `tabpfn-time-series` turns
the series into one: a row per quarter, with its position, its date and its seasonal
pattern. The next quarters are rows with the value missing, and TabPFN fills them in.

**What changed since 2026-11-17,** before any result was seen:

| Before | Now | Why |
|---|---|---|
| Chronos-2 | Chronos-3, both versions | Released in December 2026. Its authors recommend it over Chronos-2, and there is a synthetic-only version |
| TimesFM-2.5 | TimesFM 3.0 | The newest. The author will not build a commercial app, so its licence is acceptable |
| TabPFN-TS-3 excluded | Included | It was excluded because its extra training data was not stated. Its model card now says it is synthetic |
| TabPFN-2 as a fallback | Scored | Small and local; the author wants to see both |

**Not used.** TabPFN-4 and TimeGPT run only in their owners' clouds. TabPFN-2.5 and
2.6 are steps between the versions we use. Moirai-2 was trained partly on private
data.

**The rule.**
- Weights load from `models/`, with the network option off. `models/README.md` holds
  each file's version and SHA-256, and a file with another hash is refused.
- TabPFN runs in its local mode, set explicitly, with telemetry off.
- The thesis and the results note state the licence of each model, and that
  TabPFN-3.5, TabPFN-TS-3 and TimesFM 3.0 cannot be used commercially or in a product
  with real users.

### R3 — What the models read

**In plain words.** They read the company's real values, as ETS does. The LSTM read
changes against a year earlier, and calculating them uses up quarters: with 8
quarters and h = 4, only one value was left, and it failed on three targets. Now the
models read all 8.

**The rule.**
- **The six time series models** read only the target's own past, prepared as for
  ETS: revenue in logs, the other three in dollars, and gaps filled in the same way.
- One call at an origin gives h = 1 to 4. The harness's own formulas turn each
  forecast into the scored target, so the errors can be compared.
- A company cut to H quarters is forecast from those H quarters only.
- **No macro data for these six.** It did not help on any target in NB04
  (its T2). The thesis says so in the NB06 section.
- **TabICLv2** reads the same table as LightGBM, one fit per horizon.

### R4 — The authors' settings, with one change

**In plain words.** We test the models as they come. These settings do not change
what a model learned, only how it prepares the numbers and combines its forecasts.

| Model | Default behaviour |
|---|---|
| TabPFN (three) | 8 forecasts with small variations of the table, combined; the median is the forecast |
| Chronos-3 (both) | Averages the forecast of the series and of the series with its sign changed. Stretches short series 4 times |
| TimesFM 3.0 | Averages the two signs, as Chronos-3 |
| TabICLv2 | 8 forecasts with small variations of the table, combined |

**The change: Chronos-3's `cross_learning` is off.** By default, the series sent
together share information. Then a 2022 forecast sent with series that reach 2025
could see the future, and a company with 8 quarters would be helped by the others.
Its authors say that turning it off makes it "somewhat less accurate", so the report
says that Chronos-3 may do better with it.

**The rule.**
- Every other setting that affects a forecast keeps its default. The number of
  workers and the compile option may change, because they only affect the time.
- No setting is chosen with our data, and no model is trained further.
- The same call twice gives the same forecast, within 1e-6.
- A company's forecast does not change by more than 0.001 when other companies are
  sent with it.

### R5 — One official test

**In plain words.** Seven models on four targets are 28 comparisons. If no model
were really different, about 1.4 of them would still look different by luck. So one
comparison is chosen now, and only that one counts as proof.

**The rule.**
- **TabPFN-3.5 against NB04's pooled LightGBM, Protocol B, H = 8, h = 1,** for each
  target.
- Two-sided Diebold–Mariano test with the HLN correction, and Holm's correction over
  the four targets, at 5 % (as NB05's R6).
- Every other comparison is descriptive. If another model has a lower error, the
  report says "had a lower error in our data", never "is better".
- **The exit criterion is met with proof** if TabPFN-3.5 is significantly better on at
  least one target. If only another model has a lower error, the report says that the
  criterion was met descriptively, and that a new test should confirm it.

### R6 — Who is compared with whom

**In plain words.** The six time series models never learn from our companies, so
hiding companies does not affect them. They face the strongest LightGBM. TabICLv2
does read the other companies' rows, so it must hide the same ones as its rival.

**The rule.**

| Model | LightGBM it faces in Protocol B | Other comparisons |
|---|---|---|
| The six time series models | NB04's, which learned from 59 companies | ETS and the baselines, stored results |
| TabICLv2 | NB05's, with the same 10 groups (54 companies) | ETS and the baselines, stored results |

- With all its history, a company's forecast by the six models is the same in both
  protocols. It is calculated once.
- In Protocol A, every model faces NB04's stored LightGBM.
- TabICLv2 is never compared, in Protocol B, with the LightGBM of 59 companies.

### R7 — Had the model already seen the answers?

**In plain words.** Chronos-3 learned from real data up to 15 January 2025, and our
test goes from the third quarter of 2022 to the second of 2026. Chronos-3-Synth is the same type
of model with no real data. If the normal one is better only in the quarters it could
have seen, that is a warning sign.

- **Where to cut.** Results for the last quarter of 2024 were published after 15
  January 2025, except for a few companies with another fiscal calendar. So the test
  has **9 quarters that the model could have seen** (up to the third quarter of 2024)
  and **7 that it could not**.
- **What we know of its data.** Its published list of sources names no source of
  company accounts. So direct contamination is unlikely, but the list cannot rule out
  related series.

**The rule.**
- The report gives the MAE of both versions in the two periods, for h = 1, at H = 8
  and with all history.
- It is a description, never a proof: 7 quarters are few, and the two periods also
  differ in other ways.
- For TimesFM 3.0, which has no synthetic-only version, the report lists its sources
  and says that this check is not possible.

### R8 — Error against history, and the crossover

**In plain words.** This chart is the main result of NB06 for the thesis: who is
better with 8, 12, 20, 40 and all quarters?

**The rule.**
- One chart per target, for h = 1 and h = 4: the MAE of every model against H, with
  LightGBM and ETS.
- **The crossover** between two models is the shortest history from which the second
  one has the lower MAE at every longer history too. If there is none, the report
  says so.
- TabICLv2's line carries a note: it learned from 54 companies.

### R9 — The range around each forecast

**In plain words.** These models can give their own ranges. We do not use them yet,
so that every model's range is built in the same way.

**The rule.** The harness's conformal intervals only, as in NB03 to NB05.

### R10 — What each model costs to run

**In plain words.** Same measures as NB05's R13, so that NB08 can compare them.

**The rule.**
- Peak memory, start time, time for one forecast and disk space, in a container with
  1 CPU, 2 GB of memory and no GPU.
- **All seven models are measured.** One that does not fit in 2 GB is reported as not
  fitting, and stays in the accuracy results.
- No model is dropped or preferred in NB06 because of its cost.

### R11 — A run that can stop and continue

**The rule.** NB05's R11 applies: finished parts are saved and never repeated, and
work is reused only if the code has not changed.

| Part | Estimate |
|---|---|
| Chronos-3 (both) and TimesFM | About 10 minutes together |
| TabPFN-2, four at once | 1.8 h |
| TabPFN-TS-3, four at once | About 2 h (only one at a time was measured) |
| TabPFN-3.5, four at once | 2.9 h |
| TabICLv2, Protocol A | 0.2 h |
| TabICLv2, Protocol B with groups | 2 h |
| **Full run** | **About 9 h** |

The six time series models need at most 680 calls each: 34 origins, 4 targets and 5
histories. TabICLv2 needs 472 fits for Protocol A and 4,720 for Protocol B.

**Before the full run, a rehearsal** on targets up to 2017 checks that every part
works. Its errors decide nothing.

### R12 — Records, W&B, and an app that stays small

**The rule.**
- Records go to NB02's store under one run ID. Earlier records do not change.
- W&B gets the same kinds of runs as in NB05: one per target and protocol, and one
  for memory, size and time. Each names the run ID, commit, data freeze and the
  SHA-256 of the weights.
- The libraries are in the `foundation` group, inside `dev`. The app starts, and its
  Docker image builds, without them.

## Decided last

The author agreed these three on 2027-01-02, and kept all seven models.

| # | Question | Decision | Why |
|---|---|---|---|
| C1 | **11 of the 30 columns** of LightGBM's table are macro. Does TabICLv2 get them too? | **Yes** | The two must read the same table, or the comparison is not fair. "No macro" then applies to the six time series models only |
| C2 | The ranges: the harness's only, or the models' own too? | **The harness's only** (R9) | The same rule for every model. The models' own can be studied in NB08 for the finalists |
| C3 | Measure the running cost of all seven? | **Yes** (R10) | NB08 needs it, and each takes only minutes |

## Acceptance

| # | Passes when | From |
|---|---|---|
| A1 | The harness is unchanged, and every model is scored on the same rows as LightGBM | R1 |
| A2 | Every row has a forecast | R1 |
| A3 | Every weights file matches its recorded SHA-256, and the run works with the network off | R2 |
| A4 | Changing any value after an origin does not change that origin's forecast | R3 |
| A5 | Changing a quarter older than H does not change a forecast at history H | R3 |
| A6 | The time series models receive only the target's own values and dates | R3 |
| A7 | The same call twice agrees within 1e-6; other companies change a forecast by 0.001 at most | R4 |
| A8 | This spec is committed before any calibration or test error is read | R5 |
| A9 | The official test is reported for all four targets, win or lose | R5 |
| A10 | Protocol B compares each model only as R6's table allows | R6 |
| A11 | No TabICLv2 fit contains a company from the scored company's group | R6 |
| A12 | R7's table of the two Chronos-3 versions is reported | R7 |
| A13 | The history charts and the crossovers are reported | R8 |
| A14 | Every model has R10's measures, or is reported as not fitting | R10 |
| A15 | A stopped run continues without repeating finished parts, and gives the same result | R11 |
| A16 | Earlier records are unchanged, and W&B has every run | R12 |
| A17 | The app starts and its image builds without these libraries, and `uv run poe check` passes | R12 |

## Out of scope

- Training any of these models on our companies, or choosing their settings.
- Text with Chronos-3, and sharing information between companies.
- Kumo Tabular, Toto, Sundial, FlowState, VisionTS and TiRex.
- Choosing the model to deploy. NB08 does that.

## Sources

All read on 2027-01-01.

| ID | Source | Used for |
|---|---|---|
| F1 | TabPFN-3.5 card and licence, https://huggingface.co/Prior-Labs/tabpfn_3_5 | Training data, licence |
| F2 | TabPFN-3 card, https://huggingface.co/Prior-Labs/tabpfn_3 | The time series file's training data |
| F3 | TabPFN-2 card, https://huggingface.co/Prior-Labs/TabPFN-v2-reg; Hollmann et al. (2025), *Nature* 637, https://doi.org/10.1038/s41586-024-08328-6 | Licence, training data |
| F4 | `tabpfn-time-series` 1.4.0, https://github.com/PriorLabs/tabpfn-time-series; Hoo et al. (2025), https://arxiv.org/abs/2501.02945 | How a series becomes a table; defaults, read from the code |
| F5 | Chronos-3 card and `TRAINING_DATA.md`, https://huggingface.co/amazon/chronos-3-base | Training data and its end date |
| F6 | Chronos-3-Synth card, https://huggingface.co/amazon/chronos-3-synth-base | Trained on synthetic data only |
| F7 | `chronos-forecasting` 3.0.0, https://github.com/amazon-science/chronos-forecasting | Defaults and `cross_learning`, read from the code |
| F8 | TimesFM 3.0 card and licence, https://huggingface.co/google/timesfm-3.0-pytorch | Training data, licence, defaults |
| F9 | TabICLv2, https://github.com/soda-inria/tabicl; https://arxiv.org/abs/2602.11139 | Licence, defaults |

## Documents this changes

To edit when the author accepts this spec:
- `CFO_COPILOT_MASTER_PLAN.md`: D20, D26 and the NB06 section (models and packages).
- `foundation-model-selection-rationale.md`: the four changes of R2.
- `local-models.md`: steps 2 and 4. `models/README.md` already has the new files.
- The thesis, when NB06 is written: the criteria section names the old versions.
