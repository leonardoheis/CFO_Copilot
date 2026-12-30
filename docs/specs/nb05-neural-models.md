# NB05 — A neural model (LSTM)

Status: accepted by the author, 2026-12-25. Written 2026-12-23 after an
interview. The author then confirmed what the revenue model reads (R3) and the
grid (R5), kept the LSTM as the only network (R2), and agreed how to read
Protocol B against ETS (R4). Amended 2026-12-27, before any LSTM error was read:
the grid is checked once with Optuna (R5), and every long step can stop and
continue on another day (R11). **Done 2026-12-29: see
[Results](#results).**

Each requirement has two parts. **In plain words** says what we do and why.
**The rule** is what the code must satisfy.

## The idea in one minute

NB04 found a good model: LightGBM, trained on all 60 companies at once. We
describe each company to it with a table of features that we designed, such as
"growth one quarter ago".

An LSTM is a neural network that reads a sequence in order, one quarter after
another. It gets no table of designed features. It must find the useful
patterns itself.

**NB05 asks: does the LSTM forecast better than LightGBM?**

It may well lose. Neural networks usually need a lot of data, and 60 companies
with at most about 75 quarters each is little. The master plan accepts that
result: a negative answer, with its evidence, also completes NB05.

### Words used here

| Word | Meaning |
|---|---|
| **Origin** | The quarter in which we stand when we make a forecast. We know nothing after it |
| **Horizon (h)** | How many quarters ahead we forecast: 1, 2, 3 or 4 |
| **MAE** | The average size of the error. Lower is better |
| **Protocol A** | The model has seen the company before, and forecasts its next quarters |
| **Protocol B** | The model has never seen the company. This is the "new customer" case, also called cold start |
| **History (H)** | In Protocol B, how many past quarters of the new company we show: 8, 12, 20, 40 or all |
| **Fit** | Training the model once |
| **Lookback** | How many past quarters the LSTM reads to make one forecast |
| **Training step** | One small update of the network. More steps mean a longer fit |
| **Seed** | The number that fixes the network's random start. Another seed gives a slightly different model |
| **Setting, grid** | One combination of values for the model, and all the combinations it may choose from (`CONTEXT.md`) |
| **Baseline to beat** | The best simple rule for a target, such as "the same as last year" |
| **ETS** | A statistical model from NB03. It is fitted to one company at a time |
| **Rehearsal** | A trial on quarters up to 2017. None of them is used to score or calibrate the final results |

## Problem

1. **Does the LSTM beat pooled LightGBM** when it knows the companies
   (Protocol A)?
2. **Does the LSTM do better with a new company** that has little history
   (Protocol B)? With 8 or 12 quarters, LightGBM's MAE was below ETS's in all
   32 cases (4 targets × 4 horizons × 2 histories).

Exit criterion (master plan, NB05): **the LSTM's result is reported honestly,
even if it loses.**

## Facts

Measured on 2026-12-23, on targets up to 2017-12-31 only. The one exception is
NB04's published results, which are the errors to beat. No LSTM error was read,
on any quarter.

- **The errors to beat** (NB04, Protocol A, h = 1, MAE): revenue 0.0477,
  operating income 0.0121, EBITDA 0.0122, free cash flow 0.0176.
- **Number of fits.** Protocol A needs 472. Protocol B with one company held
  out at a time needs 60 × 472 = 28,320.
- **Time per LSTM fit.** Revenue, 2,496 rows, 1,000 steps, lookback 8,
  neuralforecast 3.4.1, torch 2.11.0:

  | | One at a time | Best with several in parallel |
  |---|---|---|
  | GPU (RTX A4000 Laptop) | 7.0 s | 4.3 s per fit (3 at once) |
  | CPU | 10.8 s | 4.3 s per fit (12 at once) |

- **Extra predictions are cheap:** about 0.02 s for 6 companies.
- **Cheaper models.** Same data on CPU, library default sizes: DLinear 3.9 s,
  LSTM 12.9 s, MLP 21.5 s, TiDE 27.3 s, NHITS 48.7 s. MLP and DLinear ran
  without the sector. Only DLinear is faster, and it is a linear model.
- **Other recurrent networks.** Same data, 1,000 steps, lookback 8, one fit at a
  time. Each network ran next to an LSTM of the same size, because times move a
  little between sessions:

  | Network, size 128 | GPU | LSTM beside it | CPU | LSTM beside it | Weights |
  |---|---|---|---|---|---|
  | GRU | 9.6 s | 9.5 s | 18.7 s | 14.8 s | 169,985 |
  | xLSTM (`mLSTM`) | 21.4 s | 8.4 s | 64.2 s | 12.1 s | 240,154 |

  The LSTM has 221,057 weights. An xLSTM of size 32 took 21.3 s on GPU and
  24.9 s on CPU. xLSTM's other type, `sLSTM`, did not run: it compiles extra
  code first, and the build tool was not found.
- **Results repeat.** The same seed gave identical forecasts twice, on GPU and
  on CPU (24 forecasts, h = 4, 300 steps).
- **A new company works.** The library forecast 6 companies left out of
  training from 8 quarters of history each, with no missing forecast.
- **Rehearsal size** (revenue, h = 1): 2,016 rows with targets up to 2015, and
  480 rows, 8 quarters, in 2016–2017.

## Requirements

### R1 — Same exam as every other model

**In plain words.** All models take the same exam: the same companies, quarters
and way of measuring errors. Otherwise a lower error could just mean an easier
exam.

**The rule.**
- The harness stays at `nb02-v1.3.0`, unchanged.
- Four targets (revenue, operating income, EBITDA, free cash flow), each in its
  default arm, h = 1 to 4, Protocols A and B.
- The LSTM is scored on the same rows as NB04's LightGBM.

### R2 — One model: the LSTM

**In plain words.** The thesis commits to an LSTM (D26). We use a library
instead of writing our own, because it already does the difficult parts:
cutting the sequences, scaling them and handling short ones. We stay with one
model because every extra model costs hours and another set of values to defend.

**The rule.**
- `neuralforecast`'s `LSTM`, one model trained on all the companies.
- One fit per horizon (D5). The training error counts only quarter h.
- NHITS may join under R9. No other neural model does.

**Two relatives of the LSTM that we left out.** The reasons are time and value.
We did not measure their accuracy.

| Network | What it is | Why not |
|---|---|---|
| **GRU** | A simpler LSTM, with one memory instead of two and 23 % fewer weights | Too similar. It takes the same GPU time and needs the same groups, so it would add about 10 h to compare two close relatives. Fewer weights can help with little data, but that is only a possibility |
| **xLSTM** | A new design of the LSTM, from 2024 [N4] | 2.5 times slower on GPU and 5.3 times on CPU, and it needs extra packages. Future work |

### R3 — What the model reads

**In plain words.** The LSTM reads the company's own past, which quarter of the
year it must forecast, and the company's sector. We leave out:
- **the company's name**, because a new company has a name the model has never
  seen;
- **the seasonality label**, because NB01 calculates it with the test quarters,
  so the model would see part of the future;
- **the macro data**, because it did not help on any target in NB04.

**The rule.**
- Inputs: the last quarters of the sequence below, up to the lookback, plus the
  target quarter and the sector.
- Ticker, `seasonality_regime` and macro series are never inputs.
- The sequence holds only values reported at the origin:
  - **Operating income, EBITDA, free cash flow:** the target's own past values.
  - **Revenue:** past year-over-year log growth. The forecast is turned into
    the target by subtracting the growth at the origin.
- A sequence shorter than the lookback is padded. **No row is skipped**, because
  skipping the hard rows would make the LSTM look better than it is.

**Why revenue is different.** Its target is "how much will growth change from
today?". A sequence of changes would hide today's growth from the model, while
LightGBM can see it. The scored target does not change, and neither does the
error of a given forecast.

### R4 — Why Protocol B holds out groups of companies

**In plain words.** Protocol B asks: "how good is the forecast for a company the
model has never seen?" To test it, we hide a company, train on the others, and
forecast the hidden one.

NB04 hid **one** company at a time: 60 companies, 60 rounds. NB05 hides **six**
at a time: 10 groups, 10 rounds. Every company still gets its turn.

**Why we do it:**

1. **The test is still honest.** The company we score is never in the training
   data. Hiding five more only removes information. It cannot leak any.
2. **One at a time is too slow for an LSTM.** It needs 28,320 fits, about 34 h
   with several in parallel. Ten groups need 4,720 fits, about 5.6 h.
3. **We still test everything.** Every company, origin, horizon and history is
   scored. The other ways to save time were to test only h = 1, or to drop
   Protocol B and lose question 2.
4. **It hardly changed LightGBM.** We ran LightGBM both ways on the rehearsal.
   This is how much its MAE changed with groups (plus is worse):

   | Target | h = 1, H = 8 | h = 1, H ≥ 12 | h = 4, H = 8 | h = 4, H ≥ 12 |
   |---|---|---|---|---|
   | Revenue | +4.5 % (p = 0.04) | +3.0 % (p = 0.09) | −1.5 % | −1.8 % |
   | Operating income | −1.2 % | −1.1 % | −0.1 % | +0.2 % |
   | EBITDA | −0.6 % | −0.9 % | +1.2 % | +2.0 % (p = 0.09) |
   | Free cash flow | +0.2 % | −0.5 % | +0.6 % | −0.3 % |

   The p-values are two-sided and not corrected for the 16 comparisons.

**Why exactly 10 groups?** Because 10 is the smallest number that passes two
tests, and it is also the usual choice.

1. **No group may have two companies of the same sector.** If two hidden
   companies share a sector, the model loses two of that sector's examples at
   once. That hurts most in the small sectors. Our largest sectors have 9
   companies, so we need **at least 9 groups**.

   | Sector | Companies |
   |---|---|
   | Consumer Cyclical, Technology, Healthcare | 9 each |
   | Industrials, Consumer Defensive | 8 each |
   | Communication Services | 6 |
   | Energy | 5 |
   | Materials, Utilities | 3 each |

2. **All groups must have the same size.** Then every forecast comes from a model
   trained on the same number of companies. 60 does not divide evenly by 9, but
   it does by 10: **10 groups of 6**.
3. **More groups cost more and add little.** The time grows with the number of
   groups, but the model gains few training companies:

   | Groups | Hidden at a time | Learns from | Two of one sector in a group? | Fits | Time |
   |---|---|---|---|---|---|
   | 5 | 12 | 48 | Yes | 2,360 | 2.8 h |
   | 6 | 10 | 50 | Yes | 2,832 | 3.4 h |
   | 9 | 6 or 7 | 53 or 54 | No | 4,248 | 5.1 h |
   | **10** | **6** | **54** | **No** | **4,720** | **5.6 h** |
   | 12 | 5 | 55 | No | 5,664 | 6.8 h |
   | 20 | 3 | 57 | No | 9,440 | 11.3 h |
   | 60 | 1 | 59 | No | 28,320 | 33.8 h |

   From 10 groups to 60, the time is 6 times longer, for 5 more companies.
4. **It is the usual choice.** Kohavi compared numbers of folds and recommended
   ten, stratified, for choosing between models, even when there is time for
   more [N5]. The scikit-learn guide says that most authors prefer 5 or 10 folds
   to one at a time [N6]. Neither source studied company forecasts, so they
   support the choice but do not prove it. Points 1 to 3 are our own reasons.

**How a company gets its group.** Sort the companies by sector, then by ticker,
and deal them out like cards: the first to group 1, the second to group 2, and
after group 10 start again. A sector has at most 9 companies in a row, so it
never reaches the same group twice. No random draw is involved, so anyone gets
the same groups.

**Didn't NB02 reject groups?** Yes, on 2026-11-12, for 12 groups of 5, for a good
reason. Its groups were drawn at random, without looking at the sector, so a
small sector could lose most of its companies at once. Dealing by sector removes
that problem: every sector loses at most one company, exactly as with one at a
time. NB02 had a second reason: one at a time trains on 59 companies, the
closest to the 60 of the real model. That is still true, and it is the cost we
accept.

**For the thesis, in one paragraph.**

> Under the cold-start protocol, the LSTM is evaluated by grouped 10-fold
> cross-validation, with the company as the unit. The 60 companies are sorted by
> sector and dealt into ten groups of six, so that no group holds two companies
> of the same sector. At each origin the model is trained on the 54 companies
> outside a group and forecasts the six inside it, so no company is ever forecast
> by a model that was trained on it. Ten is the smallest number of equal groups
> that allows this, because the largest sectors have nine companies. Holding out
> one company at a time would train on 59 companies instead of 54, but would need
> six times as many fits (28,320 instead of 4,720). LightGBM is evaluated again
> with the same groups, so that both models learn from the same companies. The
> statistical models use only the history of the company they forecast, so the
> groups do not change their forecasts.

**What it costs us:**
- Protocol B results with groups cannot be compared with NB04's LightGBM.
  LightGBM is therefore run again with the same groups.
- The LSTM learns from 54 companies instead of 59. ETS and the baselines lose
  nothing. "Is it fair to compare with ETS?" below says how we handle this.
- We measured the effect on LightGBM, not on the LSTM, and not at h = 2 or 3.
  The LSTM may suffer more from losing companies.

**The rule.**
- 10 groups of 6: companies sorted by sector, then ticker, dealt in turn. The
  groups are recorded with the run.
- No fit contains a company from the scored company's group. One fit serves the
  whole group at an origin.
- A company cut to H quarters is forecast from those H quarters only.
- LightGBM is run again with the same groups and NB04's grid, and stored under
  its own model name. NB04's records do not change.
- **Close losses to ETS are checked.** The check applies to a target and horizon
  where the LSTM's grouped MAE is above ETS's by less than 5 %, at H = 8 or
  H = 12. That target and horizon run again with one company held out at a time,
  same setting and seed. Both results are reported, and the second one decides
  what we say about ETS.

**Who is compared with whom:**

| Comparison | Protocol A | Protocol B |
|---|---|---|
| LSTM and LightGBM | NB04's stored results | LightGBM run again with the same groups |
| LSTM and ETS, the other statistical models or the baselines | Stored results | Stored results |
| LSTM and NB04's one-at-a-time LightGBM | — | **Never** |
| LSTM and NB04's other trained models, such as Ridge and ElasticNet | Stored results | **Never**: they learned from 59 companies |

**Amended 2026-12-30, after the results were read.** The thesis's cumulative
comparison (`sec:comparacion-acumulada`) shows the LSTM beside every model in
Protocol B too. This table still governs NB05's own tests and conclusions.

- **Why it is allowed there.** That section only describes; it tests nothing. The
  LSTM's position among the 14 models is the same beside LightGBM trained on 59
  companies or on 54: 10th, 10th, 8th, 10th and 10th, for 8, 12, 20, 40 and all
  quarters of history.
- **What we cannot check.** Ridge and ElasticNet were not run with groups.
- **The condition.** Both charts and the text say that the LSTM learned from 54
  companies and the others from 59.

**Is it fair to compare with ETS?** Yes. ETS, SARIMAX and the simple rules use
only the past of the company they forecast. Hiding one company or six gives
**exactly the same forecast**, so running them in groups would only repeat the
same numbers.

| Model | What it uses | One hidden | Six hidden |
|---|---|---|---|
| ETS, SARIMAX, simple rules | The company's own past | Same forecast | Same forecast |
| LightGBM, LSTM | Its own past, and what the other companies taught the model | Learns from 59 | Learns from 54 |

A fair exam needs the same companies, quarters, horizons, history and error
measure, and no future data. It does not need the same training companies here,
because that difference is the question: *does learning from other companies help
more than a company's own past?*

The groups are a small disadvantage for the LSTM only, so we read the result
with care:

| Protocol B, LSTM against ETS | What we can say |
|---|---|
| The LSTM has the lower MAE | The groups do not explain it: it is lower in spite of them |
| The LSTM's MAE is higher by 5 % or more | The groups are unlikely to explain it |
| The LSTM's MAE is higher by less than 5 % | Not clear. Check it with one company at a time, as the rule says |

**Why 5 %?** The largest change that groups made to LightGBM was 4.5 %. The
limit is fixed now, before any LSTM error is read. We only check losses, because
the groups can only be an excuse for a loss.

### R5 — Choose the setting once, on old data

**In plain words.** The LSTM has values to choose, such as the size of the
network. We try each combination on old quarters, keep the one with the lowest
error, and never change it again.

LightGBM chose its setting again at every origin. Doing that with the LSTM would
multiply the hours by the number of combinations. This is a **disadvantage for
the LSTM**, and the report must say so. The model itself still trains on all the
past data at each origin. Only the setting is frozen.

**The rule.**
- Each target and horizon gets the setting with the lowest MAE over the 8
  origins whose targets fall last before 2016.
- The settings are frozen and committed before any calibration or test error is
  read.

**The grid** (2 × 2 × 2 × 3 = 24 settings, about 2 h):

| Value | Choices | In plain words | Reason |
|---|---|---|---|
| Lookback | 8, 16 quarters | How far back it reads | 8 is the shortest history in Protocol B. 16 tests whether two more years help |
| Hidden size | 32, 128 | How big the network is | 128 is the library default [N1]. 32 suits little data. Size is the second most important value [N2] |
| Learning rate | 0.001, 0.01 | How big each update is | 0.001 is the library default [N1]. 0.01 is the top of the range studied in [N2], where it is the most important value |
| Training steps | 250, 500, 1,000 | How long it trains | 1,000 is the library default [N1]. Fewer steps reduce the risk of memorizing little data |

Everything else keeps the library's default: 2 layers, no dropout, `robust`
scaling and MAE as the training error, the same error we score.

**Why fixed lengths?** Early stopping, which ends training when the error stops
falling, needs extra validation rows. Three fixed lengths need none and are
simpler to explain.

| ID | Source | Link | Used for |
|---|---|---|---|
| N1 | neuralforecast 3.4.1, `LSTM` | https://nixtlaverse.nixtla.io/neuralforecast/models.lstm.html | Defaults, read from the installed class |
| N2 | Greff, K., Srivastava, R. K., Koutník, J., Steunebrink, B. R., Schmidhuber, J. (2017). LSTM: a search space odyssey. *IEEE Transactions on Neural Networks and Learning Systems* 28(10), 2222–2232 | https://arxiv.org/abs/1503.04069 | The learning rate matters most, then the hidden size |
| N3 | Hewamalage, H., Bergmeir, C., Bandara, K. (2021). Recurrent neural networks for time series forecasting: current status and future directions. *International Journal of Forecasting* 37(1), 388–427 | https://doi.org/10.1016/j.ijforecast.2020.06.008 | One network trained on many related series, compared with ETS and ARIMA |
| N4 | Beck, M. et al. (2024). xLSTM: extended long short-term memory | https://arxiv.org/abs/2405.04517 | The xLSTM network, left out in R2 |
| N5 | Kohavi, R. (1995). A study of cross-validation and bootstrap for accuracy estimation and model selection. *IJCAI-95*, 1137–1145 | https://ijcai.org/proceedings/1995/147 | Ten stratified folds (R4) |
| N6 | scikit-learn user guide, "Cross-validation: evaluating estimator performance" | https://scikit-learn.org/stable/modules/cross_validation.html | 5 or 10 folds preferred to one at a time (R4) |
| N7 | neuralforecast 3.4.1, `AutoLSTM.default_config` | https://nixtlaverse.nixtla.io/neuralforecast/models.html | The ranges of the library's own tuner, read from the installed class |
| N8 | Bergstra, J., Bardenet, R., Bengio, Y., Kégl, B. (2011). Algorithms for hyper-parameter optimization. *NeurIPS 24* | https://papers.nips.cc/paper_files/paper/2011/hash/86e8f7ab32cfd12577bc2619bc635690-Abstract.html | TPE, Optuna's search method; the same source as NB04's S13 |

#### The grid is checked once with Optuna

**In plain words.** Our grid has only 24 settings. Did we miss a clearly better
one? Optuna is a tool that searches more freely: it tries a setting, looks at the
error, and uses it to pick the next one. We let it try 50 settings, and compare
its best one with the grid's best one. NB04 did the same for LightGBM (its R12).

**The rule.**
- **Search:** the four targets at h = 1, 50 tries each, on the same 8 origins up to
  2015 as the grid.
- **Comparison:** the grid's best setting against Optuna's best, on **2016–2017**.
  Neither search has seen those quarters. On the quarters used to choose, Optuna
  could look better by luck alone, because it has more tries.
- **The grid is too small** if Optuna's setting has a lower MAE on at least 3 of the
  4 targets, and significantly lower on at least one (one-sided, Holm's
  correction over the four, 5 %). This is NB04's rule.
- **If the grid holds,** it is kept.
- **If it is too small,** it is widened once. This spec first lists the new values
  and their reasons. The wider grid replaces the first only if its MAE on
  2016–2017 is lower on at least 3 of the 4 targets.
- **Optuna never gives a final setting.** The scored LSTM always uses a setting from
  the grid, like LightGBM.

| Value | Optuna's range | Reason |
|---|---|---|
| Lookback | 4 to 24 quarters | Our design: from one year to six years, so it goes past both ends of the grid |
| Hidden size | 16 to 128, log scale | The range of the library's own tuner [N7] |
| Learning rate | 0.0001 to 0.1, log scale | The range of the library's own tuner [N7]. The grid has only two rates, and this is the most important value [N2] |
| Training steps | 250 to 2,000, log scale | From the grid's shortest to twice its longest. In NB04, LightGBM often chose the grid's largest number of trees, and Optuna could not show that more would help, because it had the same limit |
| Number of tries | 50 | The same as NB04. The search method is Optuna's default, TPE [N8] |

**What it cannot show.** Eight quarters detect only large differences, and h = 2 to
4 are not checked. A grid that holds means "no clear loss was found", not "the
grid is the best possible".

**The decision (A19), 2026-12-28: the grid holds.** MAE at h = 1 on 2016–2017,
480 forecasts per target:

| Target | Grid's best | Optuna's best | p (one-sided, Holm) |
|---|---|---|---|
| Revenue | 0.0464 | 0.0528 | 1.00 |
| Operating income | 0.0102 | 0.0102 | 1.00 |
| EBITDA | 0.0110 | 0.0106 | 0.39 |
| Free cash flow | 0.0166 | 0.0163 | 0.45 |

Optuna's setting is lower on 2 targets, not 3, and on none significantly
(operating income: 0.01020 against the grid's 0.01015). Up to 2015, the quarters
of the search, Optuna was lower on all four, by 2 to 4 %.

**Two limits to report.** 12 of the 16 chosen settings use 250 steps, the fewest in
the grid and also in Optuna's range, so neither search shows if fewer would be
better. And Optuna's best learning rates, 0.0001 to 0.0006, are all below the grid's
lowest, 0.001.

### R6 — One official test

**In plain words.** The LSTM's error can be lower by luck. A statistical test
tells us if the difference is too large to be luck. We choose **one** official
question before we see any result. Testing many things and reporting only the
good ones would be cheating.

The test looks in both directions, because "LightGBM is clearly better" is also
a useful answer.

**The rule.**
- LSTM against NB04's pooled LightGBM, Protocol A, h = 1, for each target.
- Two-sided Diebold–Mariano test with the HLN correction (NB02 R9). Holm's
  correction over the four targets, at 5 %.
- Every other comparison is descriptive: its p-value is shown, but it supports
  no claim alone.

### R7 — Is the result just luck of the seed?

**In plain words.** Train the same network twice with different seeds and you
get slightly different forecasts. So we score one seed, chosen now, and run four
more only to see how much the error moves. If it moves more than the gap to
LightGBM, the result is not solid, and we say so. We cannot pick the best seed
afterwards.

**The rule.**
- Seed 1 is scored, in both protocols.
- Seeds 2 to 5 run on Protocol A only. Each one's MAE is reported, never
  averaged into the scored forecast.
- The same seed, data and device give the same forecast within 1e-6. If the GPU
  fails this check, the full run uses the CPU.

### R8 — The range around each forecast

**In plain words.** Each forecast comes with a range, such as "between 95 and
105". The harness builds it from the model's past errors, in the same way for
every model, so the ranges can be compared.

**The rule.** The harness's conformal intervals only, as in NB03 and NB04. The
LSTM's own ranges can wait for NB08, if it is still a candidate.

### R9 — When a second neural model joins

**In plain words.** If the LSTM is weak, we will not know why: is the LSTM the
wrong network, or do neural networks not work on this data? A second, different
network, NHITS, helps to tell. We run it only in that case, because it was 3.8
times slower at its default size.

We decide this on **2016–2017**, not on the quarters that chose the setting. A
student who has seen the exam questions gets a mark that is too good. In the
same way, the LSTM would look too good on the quarters used to choose it.

| Target quarters | Used for |
|---|---|
| Up to 2015 | Choosing the LSTM's setting |
| 2016–2017 | Checking the grid with Optuna (R5), then deciding whether NHITS joins |
| After 2017 | Neither decision. The final test is here |

These quarters serve two decisions. If the Optuna check widens the grid, the LSTM
will look slightly too good in the NHITS decision, and the report says so.

**The rule.**
- NHITS joins if the LSTM's MAE is not below the baseline to beat, at h = 1 on
  2016–2017, for 2 or more of the 4 targets.
- It runs on Protocol A only, and its comparisons are descriptive.
- The decision is recorded before the full run, whichever way it goes. If NHITS
  joins, this spec first lists its values and their reasons.

**The decision (A12), 2026-12-28: NHITS does not join.** The LSTM's MAE is not
below the baseline to beat on only 1 of the 4 targets (h = 1, 2016–2017):

| Target | LSTM | Baseline to beat | Change |
|---|---|---|---|
| Revenue | 0.0464 | 0.0505 | −8.1 % |
| Operating income | 0.0102 | 0.0124 | −17.8 % |
| EBITDA | 0.0110 | 0.0127 | −13.6 % |
| Free cash flow | 0.0166 | 0.0160 | +3.2 % |

### R10 — What the report shows

**In plain words.** A reader must see the answer to both questions, and every
reason to doubt it.

**The rule.** The notebook reports:
- the official test, for all four targets, win or lose;
- MAE against LightGBM, ETS and the baseline to beat, for every horizon;
- Protocol B's MAE by history, compared as R4 allows;
- R4's reading of the LSTM against ETS, and both results of every check;
- the reasons for the groups, their costs, and LightGBM's change with groups
  against NB04;
- the MAE of each of the five seeds;
- the frozen settings, the LSTM's disadvantage in tuning, and the Optuna check with
  its limits (R5);
- R13's table of memory, size and time.

### R11 — A long run that can stop and continue

**In plain words.** The author will not run everything in one day. Every step can
be stopped at any moment, on purpose or because the computer restarts, and
continued on another day. Finished work is saved and never repeated.

| Part | Estimate |
|---|---|
| LSTM, Protocol B with groups | 5.6 h |
| LSTM, Protocol A, 5 seeds | 2.8 h |
| LightGBM, Protocol B with groups | under 1 h |
| **Full run** | **about 9 h** |
| Before it: choosing the settings | about 2 h |
| Before it: the Optuna check (R5) | about 1.8 h, up to 4 h |
| After it: each target and horizon checked against ETS (R4) | about 2 h |

There may be no checks at all. If all 16 were needed, they would take about 34 h.

These assume 1,000 steps, a lookback of 8 and 128 units. The frozen settings can
make them shorter or longer.

**The rule.**
- **To continue,** the author restarts the notebook and runs the same cells again.
  Nothing has to be remembered or typed.
- **What a stop can lose** is only the work running at that moment:

  | Step | Saved after each | Lost at most |
  |---|---|---|
  | Choosing the settings | Setting, target and horizon | About 2 minutes |
  | Optuna check | Try | About 3 minutes |
  | LSTM, Protocol A | Seed, target and horizon | About 7 minutes |
  | Protocol B with groups, and the checks against ETS | Fit | The fits running then, and some forecasts to repeat |
  | Records, W&B and final fits | Record set, W&B run and fit | The one being written |
  | Server measurements | Measurement | One measurement |

- **The result is the same** as in a run that never stopped, within R7's 1e-6.
- **Work is reused only if the code and the models' values have not changed.** A
  commit of the notebook's outputs or of a document does not discard it. A change
  of code does, because the results would mix two versions.
- **All the records of one run have one run ID and one commit,** even if it took
  several days.
- The notebook shows, for each step, how many parts are finished and how many are
  left.
- This opens Task 2 of `playground-reorganisation.md`. It ships in its own pull
  request, before NB05 is built.

### R12 — Records, and an app that stays small

**In plain words.** We store the results so that anyone can check them. The
neural library is large and only needed for research, so the deployed app must
not include it.

**The rule.**
- Records go to NB02's store under one run ID. Earlier records do not change.
  Saved final fits follow NB04's layout.
- **The notebook ends by sending everything to W&B,** the results and how they were
  made, so that the whole experiment can be read there without the notebook:

  | W&B run | What it shows |
  |---|---|
  | One per target and protocol, as in NB04 | The metric tables, tests and charts; the frozen settings and `config/models.yaml`; the five seeds (A) or the groups and the checks against ETS (B); the minutes and fits of each part |
  | Choosing the settings | The error of each grid setting, every Optuna try and the decision, the NHITS decision, and the minutes |
  | Memory, size and time | R13's table and every measurement |

- Every W&B run names the run ID, the commit and the data freeze.
- `torch` and `neuralforecast` join the `dev` group, as Optuna did, so CI tests
  the code. torch comes from the CPU index on Linux and the CUDA index on
  Windows.
- The app starts, and the Docker image builds, without either.

### R13 — What each model costs to run

**In plain words.** The most accurate model is not the best one to deploy if it
needs a big server. So we also measure how much memory, disk and time the LSTM
and LightGBM need. NB05 only measures. NB08 uses the numbers to choose.

Deploying and training are different jobs. The server only makes forecasts, so
its memory and forecast time matter most. Training happens on the laptop.

| Measure | In plain words | Where |
|---|---|---|
| Peak memory | The most memory used to load the model and make forecasts, libraries included | Server conditions |
| Forecast time | One company, one quarter ahead, with the model already loaded | Server conditions |
| Start time | From starting the program to the first forecast | Server conditions |
| Disk space | The saved model, and separately the libraries it needs | Server conditions |
| Training time | One final fit on all 60 companies | The laptop, on the device of the full run |
| Evaluation time | All of Protocol A and all of Protocol B | The laptop, on the device of the full run |

**Server conditions** means a Linux container limited to 1 CPU and 2 GB of
memory, without a GPU, and with the CPU version of torch. This is the plan's
reference size (D11), whichever host is chosen later. The laptop's own numbers would mislead: on Windows
the project uses the GPU version of torch, which is much larger.

**The rule.**
- The LSTM and LightGBM are measured in the same way, on their saved final fits
  for h = 1, and NHITS too if it joins.
- Each time under server conditions is the median of 5 runs, each in a new
  process. Peak memory is the highest of the 5.
- A model that does not fit in 2 GB is reported as not fitting. It stays in the
  accuracy results.
- **Added 2026-12-30:** ETS is measured in the same way, so that NB08 can compare
  the cost of all three. ETS must be fitted again when a company reports a new
  quarter, so that time is measured too.
- These numbers do not change R5, R6 or R9. No model is dropped or preferred in
  NB05 because of its cost.

## Acceptance

| # | Passes when | From |
|---|---|---|
| A1 | The harness is unchanged, and the LSTM is scored on the same rows as LightGBM | R1 |
| A2 | Changing any value after an origin does not change that origin's forecast | R3 |
| A3 | Ticker, `seasonality_regime` and macro series are not inputs | R3 |
| A4 | Every row has a forecast, including those with a short history | R3 |
| A5 | No fit contains a company from the scored company's group, and no group has two companies of one sector | R4 |
| A6 | Changing a quarter older than H does not change a forecast at history H | R4 |
| A7 | Protocol B compares the LSTM only as R4's table allows | R4 |
| A8 | The settings are committed before any calibration or test error is read | R5 |
| A9 | The official test is reported for all four targets | R6 |
| A10 | Two fits with the same seed agree within 1e-6 on the device of the full run | R7 |
| A11 | Five seeds are reported, and only seed 1 is scored | R7 |
| A12 | The NHITS decision is recorded before the full run | R9 |
| A13 | The report has every item of R10 | R10 |
| A14 | Every step of R11's table, stopped halfway, continues in a new session without repeating finished parts, and gives the same result | R11 |
| A15 | Earlier records are unchanged | R12 |
| A16 | The app starts and the image builds without torch, and `uv run poe check` passes | R12 |
| A17 | Every target and horizon that meets R4's under-5 % rule was run again one company at a time, and both results are reported | R4 |
| A18 | The LSTM and LightGBM have every measure of R13, taken under the same conditions | R13 |
| A19 | The Optuna check and its decision are recorded before the settings are frozen, and no setting comes from Optuna | R5 |
| A20 | W&B has every run and item of R12's table, and they equal the notebook's | R12 |

## Results

2026-12-29, run `run-8f0f8b139ae549a8b15cc4805229e570`, commit `52ae788`. Full
report: [`nb05-results.md`](../notes/nb05-results.md).

**The answers to the two questions:**

1. **No, the LSTM does not beat LightGBM.** It is significantly worse on all four
   targets (Protocol A, h = 1, two-sided, Holm):

   | Target | LSTM | LightGBM | Change | Holm p |
   |---|---|---|---|---|
   | Revenue | 0.0560 | 0.0477 | +17 % | 0.0017 |
   | Operating income | 0.0140 | 0.0121 | +16 % | 0.0001 |
   | EBITDA | 0.0149 | 0.0122 | +22 % | 0.0001 |
   | Free cash flow | 0.0197 | 0.0176 | +12 % | 0.0001 |

2. **No, it is not better with a new company.** With 8 or 12 quarters it is never
   below LightGBM, and it is below ETS in 8 of 32 cases. Both checks of a close loss
   to ETS (R4) ended in a loss too.

**It is not luck of the seed (R7):** in all 16 cases, the gap to LightGBM is larger
than the range of the five seeds.

**It costs more (R13):** 614 MB of memory against 281 MB, and 2.00 GB of libraries
against 0.85 GB. Both fit in 2 GB.

**A limit found after the run:** with 8 quarters of history and h = 4, the LSTM's
error is 7 to 17 times LightGBM's on operating income, EBITDA and free cash flow.
Only one value is left to read, and the library cannot scale a single value. It does
not touch the official test, and nothing was changed after seeing it.

**Acceptance:** A1 to A20 pass. The note's section 3 has the evidence for each.

## Out of scope

- GRU and xLSTM (R2), N-BEATS, TFT, PatchTST, TiDE, MLP and DLinear.
- ADL and VAR. They are statistical models, not neural networks.
- Macro inputs, the LSTM's own intervals, and averaging several seeds.
- Choosing the setting again at every origin.
- Running Ridge or ElasticNet again with groups.
- Serving the LSTM in the app.
- Choosing the model to deploy, and where to host it. NB08 and NB09 do that.

## Decisions

Decisions 1 to 10 are from 2026-12-23, 11 to 13 from 2026-12-25, and 14 to 16
from 2026-12-27.

| # | Decision | Main reason | Not chosen |
|---|---|---|---|
| 1 | LSTM only, NHITS under a condition | Each model costs hours and values to defend | Several neural models from the start |
| 2 | Read the company's own past | Tests whether a sequence beats designed features | The same features as LightGBM |
| 3 | One fit per horizon | Same as NB04 (D5) | One network for all four horizons |
| 4 | `neuralforecast` | Does the difficult parts; starting it costs 0.06 s per fit | Our own PyTorch code |
| 5 | 10 groups in Protocol B | The smallest number of equal groups with no sector repeated; 5.6 h instead of 34 h | One at a time; h = 1 only; no Protocol B |
| 6 | One setting, frozen | Choosing at every origin multiplies the hours | Choosing at every origin; library defaults |
| 7 | Choose up to 2015, decide on NHITS in 2016–2017 | The same quarters would flatter the LSTM | All data up to 2017 for both |
| 8 | One scored seed, four to check it | Both protocols score the same model | Averaging 10 seeds, about 56 h for Protocol B |
| 9 | The harness's intervals only | One rule for every model | The LSTM's own intervals |
| 10 | One official test, both directions | A clear loss is also an answer | A second family of tests against ETS |
| 11 | No GRU and no xLSTM | GRU is too similar to the LSTM; xLSTM trains 2.5 times slower on GPU | GRU in both protocols, about 10 h more; xLSTM on Protocol A, about 12 h more |
| 12 | Check a close loss to ETS one company at a time | Only the LSTM loses training companies to the groups | Running ETS in groups, which changes nothing; no check |
| 13 | Measure memory, disk and time in NB05 | NB08 needs them to choose a model that can be deployed | Waiting for NB10, after NB08 has chosen |
| 14 | A grid, checked once with Optuna | The same treatment as LightGBM, and an answer to "was the LSTM tuned enough?" | The grid alone, about 2 h less; Optuna instead of the grid, 4.5 to 7.6 h |
| 15 | Every step can stop and continue on another day | The author cannot run it all at once | Saving only whole parts: a stop could lose 1 h, or 3.5 h in a check against ETS |
| 16 | W&B gets the choosing, the times and the memory too, at the end of the notebook | The experiment can be read in one place, as in the earlier notebooks | The final evaluation only |

## Documents this changes

Edited on 2026-12-25, when this spec was accepted.

- `CFO_COPILOT_MASTER_PLAN.md`: NB05's inputs, seeds and groups; §4's Protocol B;
  §5.2's intervals for the LSTM family; D8, D11, D26 and O3. The author also
  agreed that the host is chosen in NB09 (O5), and kept a proposal for how NB08
  chooses the model to deploy, to be reviewed when NB08 starts.
- `nb02-evaluation-harness.md`, R3: grouped folds are allowed in NB05, one fit
  may serve a whole group, and why the 2026-11-12 objection does not apply.
- `playground-reorganisation.md`: Task 2's condition is met (R11).
