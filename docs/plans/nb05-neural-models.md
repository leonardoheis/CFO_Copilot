# NB05 Neural models (LSTM) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (or superpowers:subagent-driven-development) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Score one LSTM, trained on all the companies, through the frozen NB02
harness, and report the result even if it loses.

**Architecture:** A new package, `src/app/services/neural/`, holds one
`Forecaster` that reads each company's own past from its panel. A small wrapper
in `services/evaluation/` holds out six companies at a time, for the LSTM and
for LightGBM, without changing the harness. The notebook runs and reports, and
reuses NB04's pieces.

**Tech Stack:** neuralforecast 3.4.1, torch 2.11.0, LightGBM 4.7, statsmodels
(Holm), the NB02 harness at `nb02-v1.3.0`, Docker for the server measurements.

**Spec:** [`docs/specs/nb05-neural-models.md`](../specs/nb05-neural-models.md),
accepted 2026-12-25, amended 2026-12-27 (the Optuna check, and stopping any day).

**Status:** accepted by the author, 2026-12-26. Tasks 1 to 10 and Checkpoints 1 to 3
are done (2026-12-29); the pull request and the thesis round are left.
Tasks 6b and 6c were added on 2026-12-27, for the author's review.

## The plan in one minute

| Step | What happens | Who |
|---|---|---|
| Tasks 1–8 | Build and test the parts | Agent |
| Task 9 | Write the notebook | Agent |
| Checkpoint 1 | Choose the settings on old data, check the grid with Optuna, decide on NHITS, commit all | Author runs, about 4.3 h, up to 6.5 h |
| Checkpoint 2 | The full run, then the checks against ETS | Author runs, about 9 h, plus the checks |
| Checkpoint 3 | Measure memory, disk and time | Author runs, under 1 h |
| Task 10 | Write the results | Agent |

**No checkpoint has to be finished in one day.** Stop whenever you want. To
continue, restart the notebook and run the same cells again (spec R11).

**Do not let the laptop sleep during a run.** The timer also counts the hours of sleep,
so the measured times would be wrong (seen in the trial of Task 9). To pause, stop the
notebook's kernel first; then the laptop can sleep or be turned off.

## Global Constraints

- `harness_version` stays `nb02-v1.3.0`. No file that scores a forecast changes:
  `harness.py`, `splits.py`, `leakage.py`, `scale.py`, `metrics.py`,
  `conformal.py`, `baselines.py`.
- Inputs come from the freeze `data/backups/thesis_2026-10-30/` only.
- **No LSTM error on a calibration or test quarter is read before the settings
  are committed.** Until Checkpoint 2, every run uses targets up to 2017-12-31.
- Ticker, `seasonality_regime` and macro series are never inputs of the LSTM.
- Seed 1 is scored. Seeds 2 to 5 run on Protocol A only.
- The app starts, and the image builds, without `torch` and `neuralforecast`.
- `CLAUDE.md` applies: red, green, refactor; given / when / then; mypy strict; no
  `# noqa`, `@staticmethod` or needless helpers. Each task ends with
  `uv run poe check` green.
- **The author runs every notebook cell and makes every commit and push.**
  "Propose the commit" means: summarize, give the message, then wait.

## Choices the spec leaves open

These are the only design choices this plan adds. **Please check them.**

| Question | Choice | Why |
|---|---|---|
| What to do with a missing quarter inside a sequence? There are 10 to 14 for each target and horizon, over all 60 companies | Repeat the last reported value, and mark it as not reported. The model never trains to predict it | The library refuses missing values. Repeating uses only the past; a line between two quarters would use the next one |
| What does "hidden size" change? | The LSTM layers only. The small layer after them keeps the library's 128 | It is what [N2] studied and what we timed |
| How does the model see the quarter of the year? | Four yes/no columns, like the sector | Quarter 4 is not "more" than quarter 1 |
| Where does the trained model make its forecasts? | Always on the CPU, even if it was trained on the GPU | The server has no GPU, and a file saved for the GPU would fail there |
| Where are the frozen settings? | `config/lstm_settings.yaml`, written by the notebook | The grid stays in `config/models.yaml`. The full run refuses to start if either file is not committed |

## Review Focus

Cases the spec implies that a first version would likely miss. Each is tested in
the task named.

1. **A model trained on the GPU and opened on a server without one.** It must
   load and forecast (Task 5).
2. **A new company with 8 quarters, forecast 4 ahead.** Only **one** value of its
   sequence can be calculated. It still gets a finite forecast (Tasks 4 and 5).
3. **A filled quarter used as if it were real.** It must never be a training
   target (Task 4).
4. **Two companies of a group sharing a fit that learned from one of them.** The
   whole group must be out, whichever company is scored first (Task 2).
5. **A full run with settings that are missing, not committed or outside the
   grid.** It must stop before the first fit (Task 3).

## Layout

| File | Holds |
|---|---|
| `src/app/services/evaluation/grouped.py` | R4's groups, and the wrapper that holds a whole group out |
| `src/app/services/evaluation/comparison.py` | Adds the two-sided test |
| `src/app/services/tabular/config.py`, `config/models.yaml` | Add the LSTM's grid beside the other models' |
| `src/app/services/neural/settings.py` | One setting, the grid, and the frozen settings file |
| `src/app/services/neural/sequences.py` | What the LSTM reads for one company (R3) |
| `src/app/services/neural/forecaster.py` | `LstmForecaster`: train and forecast |
| `src/app/services/neural/choosing.py` | R5's choice on targets up to 2015 |
| `src/app/services/neural/optuna_search.py` | R5's Optuna search, one saved try at a time |
| `src/app/data/provenance.py` | Adds the commit that last changed the code, which names the run's folder |
| `src/app/services/neural/decisions.py` | R9's NHITS rule and R4's "close loss" rule |
| `src/app/playground/nb05_pieces.py`, `nb05_reports.py`, `nb05_charts.py`, `nb05_wandb.py` | The runs, the tables, the charts and the W&B runs, on NB04's `Piece` and `run_pieces` |
| `src/app/playground/serving_cost.py`, `Dockerfile` | R13's server measurements |
| `src/app/playground/05_neural_models.ipynb` | Runs and reports |

**How groups work without changing the harness.** The harness removes one company
and calls `fit`, but it does not say which company it removed. It says so later,
in `predict`. So the wrapper waits: `fit` only keeps the rows. `predict` sees the
company, removes its whole group, trains once, and keeps that fit for the other
five. The harness still checks that the scored company is not in the rows.

**Checked before writing (2026-12-26, row counts only, no error read):**
- Every scored row has at least one value in its sequence, at every history, and
  its last quarter is never missing. So no row needs a special rule.
- Adding the libraries, tried on a copy of the lock file, changes no version of
  LightGBM, scikit-learn, statsmodels or numpy. **pandas moves from 2.3.1 to
  2.3.3.** Task 1 checks that NB04's numbers stay the same.

## Estimated machine time

From the spec's timings: LSTM three at once on the GPU, LightGBM eight at once
on the CPU. Checkpoint 1 replaces these estimates.

| Run | Pieces | Time |
|---|---|---|
| Choosing the settings | 384 (24 settings × 16 targets and horizons) | about 2 h |
| Optuna check, search | 200 tries (50 × 4 targets), 1,600 fits | about 1.6 h, up to 3.8 h if every try takes 2,000 steps |
| Optuna check, comparison on 2016–2017 | 4; the grid's side is the NHITS decision's pieces | under 10 min |
| NHITS decision, and one Protocol B rehearsal | 5 | under 30 min |
| LSTM, Protocol A, 5 seeds | 80 | 2.8 h |
| LSTM, Protocol B with groups | 16 | 5.6 h |
| LightGBM, Protocol B with groups | 16 | under 1 h |
| Each check against ETS | 1 | about 2 h with three at once; about 3.5 h if there is only one |

**Measured in Checkpoint 1, 2026-12-28,** three at once, without the time asleep:

| Run | Time |
|---|---|
| Choosing the settings, 384 | about 3.7 h |
| Optuna check, search, 200 tries | 2.9 h |
| Comparisons on 2016–2017, 8 pieces | 7 min |
| Protocol B rehearsal, 120 fits, in two sessions | about 14 min |

**New estimate of the full run:** 4.8 h for the LSTM (Protocol A 1.6 h, Protocol B
3.2 h), from the chosen settings' time per fit up to 2015. Later fits have more rows,
so it can take longer. It is under two nights.

A stopped run loses only what was running at that moment. A Protocol B piece takes
about 1 h, and a check against ETS up to 3.5 h, so there each **fit** is saved, not
only the finished piece (Task 6b).

---

### Task 1: The libraries, kept out of the app

**Files:**
- Modify: `pyproject.toml`, `uv.lock`
- Test: `tests/api/test_app_imports.py`

**Interfaces:**
- Produces: the dependency group `neural`, included in `dev`.

- [x] **Step 1: Ask the author before downloading.** The Windows version of torch
  brings the GPU files: several GB.
- [x] **Step 2: Extend the guard test.** It passes today; it exists to fail if a
  later task makes the app import these libraries. Parametrize the existing test
  as `test_the_api_starts_without_a_research_library`, over `lightgbm`, `torch`
  and `neuralforecast`.
- [x] **Step 3: Add the libraries:**

  ```toml
  [dependency-groups]
  neural = ["neuralforecast==3.4.1", "torch==2.11.0"]
  # dev gains: { include-group = "neural" }

  [tool.uv.sources]
  torch = [
      { index = "pytorch-cpu", marker = "sys_platform == 'linux'" },
      { index = "pytorch-cu128", marker = "sys_platform == 'win32'" },
  ]

  [[tool.uv.index]]
  name = "pytorch-cpu"
  url = "https://download.pytorch.org/whl/cpu"
  explicit = true

  [[tool.uv.index]]
  name = "pytorch-cu128"
  url = "https://download.pytorch.org/whl/cu128"
  explicit = true
  ```

  The separate group lets Task 8 install these two without the other `dev` tools.
- [x] **Step 4: Tell the linters the libraries exist,** without installing several
  GB in their environments: `neuralforecast.*` and `torch.*` join mypy's
  `ignore_missing_imports` list, and `ignored-modules = ["neuralforecast", "torch"]`
  goes in `[tool.pylint.typecheck]`.
- [x] **Step 5: Run** `uv lock`, then `git diff uv.lock`. Expected: new packages,
  and version changes in pandas, tornado and yarl only. If LightGBM, numpy,
  scikit-learn, scipy or statsmodels change, stop and tell the author.
- [x] **Step 6: Check that pandas 2.3.3 does not move NB04.** After `uv sync`,
  evaluate NB04's LightGBM on revenue, h = 1, Protocol A, in a scratch script, and
  compare with the stored piece in `data/sweeps/nb04/full-81b7e7e2b529/run1`
  using `assert_frame_equal(check_exact=True)`. Expected: equal. If not, stop:
  LightGBM's grouped results could not be read beside NB04's. **Equal,
  2026-12-26:** 956 forecasts and 2,868 intervals.
- [x] **Step 7: Check the GPU:**
  `uv run python -c "import torch; print(torch.cuda.is_available())"`; expect
  `True`. Then `uv run poe docker-build`; expect success, and
  `docker run --rm app python -c "import torch"` to fail (A16).
  **Result, 2026-12-26:** the GPU is available; the image builds without torch and
  `/health` answers HTTP 200.
- [x] **Added: update `vcrpy` from 7.0.0 to 10.0.0** in `uv.lock`. neuralforecast
  brings aiohttp 3.14, which the old `vcrpy` cannot patch: 10 tests that replay
  recorded SEC answers failed. Only the tests use `vcrpy`. The other fix, holding
  aiohttp back, would block its updates.
- [x] **Step 8: Run** `uv run poe check`. Propose the commit
  `build(nb05): add neuralforecast and torch to the dev group`.

### Task 2: Hold out a whole group

**Files:**
- Create: `src/app/services/evaluation/grouped.py`
- Modify: `src/app/services/evaluation/__init__.py`
- Test: `tests/services/evaluation/test_grouped.py`

**Interfaces:**
- Produces:
  - `HELD_OUT_GROUPS: Final = 10`
  - `held_out_groups(panels: Mapping[str, pd.DataFrame], *, n_groups: int = HELD_OUT_GROUPS) -> pd.Series`:
    the group number (1 to 10), indexed by ticker
  - `GroupedForecaster(factory: Callable[[], Forecaster], *, groups: pd.Series, fits: SweepStore)`,
    a `Forecaster`. One `fits` per model, target and horizon. (A dictionary until
    Task 6b.)

- [x] **Step 1: Write the failing tests:**
  - `test_no_group_has_two_companies_of_one_sector`: 60 companies with the spec's
    sector sizes (9, 9, 9, 8, 8, 6, 5, 3, 3): ten groups of six, each with six
    different sectors.
  - `test_companies_are_dealt_by_sector_then_ticker`: the same groups whatever the
    order of `panels`; the first company in that order is in group 1, the 11th
    too.
  - `test_a_fit_never_sees_the_scored_company_s_group`: through
    `harness.evaluate_new_companies`, with a forecaster that records its training
    tickers. For every scored company, none of its group is there (A5, Review
    Focus 4).
  - `test_a_group_shares_one_fit_at_each_origin`: the number of fits is groups ×
    origins, not companies × origins.
  - `test_the_history_reaches_the_model`: the inner forecaster receives 8, 12, 20,
    40 and `None`.
- [x] **Step 2: Run** `uv run pytest tests/services/evaluation/test_grouped.py`.
  Create the signatures first, so the failures are assertions.
- [x] **Step 3: Implement** as "How groups work" describes. `predict` receives one
  company at one origin, as the harness sends it.
- [x] **Step 4: Run; expect PASS.**
- [x] **Step 5: Propose the commit** `feat(nb05): hold out groups of companies`.

### Task 3: The grid and the frozen settings

**Files:**
- Create: `src/app/services/neural/__init__.py`, `src/app/services/neural/settings.py`
- Modify: `config/models.yaml`, `src/app/services/tabular/config.py`,
  `src/app/services/tabular/__init__.py`, `src/app/settings.py`,
  `src/app/data/provenance.py`
- Test: `tests/services/neural/test_settings.py`,
  `tests/services/tabular/test_config.py`, `tests/data/test_provenance.py`

**Interfaces:**
- Produces:
  - `LstmConfig` in `tabular/config.py`: `lookbacks`, `hidden_sizes`,
    `learning_rates`, `steps`; `ModelsConfig.lstm: LstmConfig`
  - `LstmSetting(BaseModel, frozen)`: `lookback: int`, `hidden_size: int`,
    `learning_rate: float`, `steps: int`
  - `lstm_grid(config: LstmConfig) -> tuple[LstmSetting, ...]`
  - `ChosenSetting(BaseModel, frozen)`: `variable: TargetVariable`,
    `horizon: int`, `setting: LstmSetting`, `mae: float`
  - `FrozenSettings(BaseModel, frozen)`: `git_commit: str`, `data_freeze: str`,
    `chosen: tuple[ChosenSetting, ...]`; method
    `setting_for(task: ForecastTask) -> LstmSetting`
  - `save_frozen_settings(frozen: FrozenSettings, path: Path) -> None`
  - `load_frozen_settings(path: Path, *, grid: tuple[LstmSetting, ...]) -> FrozenSettings`,
    raising `ConfigError`
  - `Settings.LSTM_SETTINGS_PATH` → `config/lstm_settings.yaml`

**Values** (spec R5), in `config/models.yaml`:

```yaml
# Why each value: docs/specs/nb05-neural-models.md, R5.
lstm:
  lookbacks: [8, 16]
  hidden_sizes: [32, 128]
  learning_rates: [0.001, 0.01]
  steps: [250, 500, 1000]
```

- [x] **Step 1: Write the failing tests:**
  - `test_the_shipped_grid_has_24_settings`, with the four lists above.
  - `test_a_value_that_cannot_run_is_refused`: a lookback, size or number of steps
    of 0; a learning rate of 0.
  - `test_frozen_settings_survive_a_round_trip`: saved, loaded, equal.
  - `test_incomplete_settings_are_refused`: 15 of the 16 targets and horizons, or
    one of them twice (Review Focus 5).
  - `test_a_setting_outside_the_grid_is_refused` and
    `test_missing_settings_say_how_to_make_them`: `ConfigError` names the target
    and horizon, or the missing file.
  - `test_edited_or_new_code_and_the_lockfile_are_uncommitted_source` gains
    `config/lstm_settings.yaml`.
- [x] **Step 2: Run; expect assertion failures.**
- [x] **Step 3: Implement.** The grid uses `config.py`'s existing `_Choices` type,
  which already refuses empty lists and repeated values.
- [x] **Step 4: Run; expect PASS.**
- [x] **Step 5: Propose the commit** `feat(nb05): add the LSTM's grid and frozen settings`.

### Task 4: What the LSTM reads

**Files:**
- Create: `src/app/services/neural/sequences.py`
- Test: `tests/services/neural/conftest.py`, `tests/services/neural/test_sequences.py`

**Interfaces:**
- Consumes: `TargetTransformer`, `yoy_log_growth`, `target_family`.
- Produces:
  - `company_sequence(panel: pd.DataFrame, *, task: ForecastTask, origin: pd.Timestamp, history: int | None = None) -> pd.DataFrame`:
    columns `ds` (quarter), `y` (value) and `available_mask` (1 if reported, 0 if
    filled), from the first value to the origin; empty if there is none.

**Rules:**
- Cut the panel first (up to the origin, then its last `history` quarters), and
  calculate the sequence after. Then nothing older or newer can enter.
- Revenue: year-over-year log growth, the same for every horizon.
- The other targets: the target in its arm, placed at its **target** quarter:
  `(v[s] − v[s−4]) / (revenue of quarters s−h−3 to s−h)`. This way the value h
  quarters after the origin is exactly the `y` that the harness scores.

- [x] **Step 1: Write the failing tests:**
  - `test_revenue_is_read_as_growth`: the last value is log revenue at the origin
    minus log revenue four quarters before.
  - `test_the_value_h_quarters_ahead_is_the_scored_target`: for operating income at
    h = 1 and h = 4, the sequence at `target_date` equals the dataset's `y`; for
    revenue, growth at `target_date` minus growth at the origin does.
  - `test_nothing_after_the_origin_is_read`: multiplying every later panel value
    by 10 changes nothing (A2).
  - `test_nothing_older_than_the_history_is_read`: the same for quarters older
    than H = 8 (A6).
  - `test_eight_quarters_leave_one_value_four_ahead`: operating income, H = 8,
    h = 4: exactly one row, at the origin (Review Focus 2).
  - `test_a_gap_repeats_the_last_value_and_is_marked`: `y` repeats the quarter
    before, and `available_mask` is 0 there and 1 elsewhere (Review Focus 3).
- [x] **Step 2: Run; expect assertion failures.**
- [x] **Step 3: Implement.**
- [x] **Step 4: Run; expect PASS.** On the 60 real companies, targets up to
  2017: each value h quarters ahead equals the scored `y`, for all 16 targets and
  horizons. With 8 quarters of history, the shortest sequence has 1 value (h = 4).
- [x] **Step 5: Propose the commit** `feat(nb05): build each company's sequence`.

### Task 5: The LSTM forecaster

**Files:**
- Create: `src/app/services/neural/forecaster.py`
- Test: `tests/services/neural/test_forecaster.py`

**Interfaces:**
- Consumes: `company_sequence`, `LstmSetting`.
- Produces:
  - `type Device = Literal["gpu", "cpu"]`
  - `lstm_options(setting: LstmSetting, *, horizon: int, sectors: tuple[str, ...], seed: int, device: Device) -> dict[str, object]`,
    the arguments of the library's `LSTM`: it has no types, so strict mypy refuses to return one
  - `LstmForecaster(setting: LstmSetting, *, panels: Mapping[str, pd.DataFrame], task: ForecastTask, seed: int, device: Device)`,
    a `Forecaster`

**Rules:**
- `fit(train)` uses the companies in `train` and its latest `target_date` as the
  origin. It keeps from `panels` only the columns it reads, so a saved fit is
  small and holds no macro data.
- The network: `h=horizon`, `input_size=lookback`,
  `encoder_hidden_size=hidden_size`, `learning_rate`, `max_steps=steps`,
  `random_seed=seed`, `start_padding_enabled=True`,
  `loss=MAE(horizon_weight=...)` with 1 at quarter h and 0 before it,
  `devices=1`, and no logger, progress bar or model summary. The rest is the
  library's default.
- Inputs besides the sequence: sector columns (fixed, one per sector in `panels`)
  and four target-quarter columns (known for the future quarters too).
- After `fit`, set the network's accelerator to `cpu`: every forecast is made
  there.
- `predict` reads step h only. For revenue it subtracts the growth at the origin.
  A company without a sequence gets NaN, and the harness reports it.

- [x] **Step 1: Write the failing tests,** on the CPU with a tiny setting (lookback
  8, size 8, 5 steps) unless noted:
  - `test_only_quarter_h_counts_in_the_training_error`: at h = 3, `network.loss` is
    0 when only quarters 1 and 2 are wrong, and above 0 when quarter 3 is.
  - `test_it_learns_a_pattern`: with 200 steps, on sequences that alternate
    between two values, its MAE is under half that of forecasting zero.
  - `test_a_revenue_forecast_is_the_change_of_growth`: with growth always 0.2, the
    forecast is near 0, not near 0.2.
  - `test_the_network_takes_the_setting_s_values`.
  - `test_every_row_gets_a_forecast`: through both harness protocols, at every
    history and at h = 1 and h = 4; no value is missing (A4, Review Focus 2).
  - `test_later_quarters_do_not_change_a_forecast` and
    `test_older_quarters_do_not_change_a_short_history` (A2, A6).
  - `test_the_ticker_the_regime_and_the_macro_data_are_not_read`: renaming the
    company, and changing the regime and every macro column, leaves the forecast
    equal (A3).
  - `test_a_filled_quarter_is_never_a_training_target`: the frame given to the
    library has `available_mask` 0 there (Review Focus 3).
  - `test_the_same_seed_repeats_and_another_does_not`: within 1e-6 for one seed;
    different for two (A10, on the CPU).
  - `test_a_saved_fit_forecasts_the_same_on_the_cpu`: fit, predict, `joblib` dump
    and load, predict: equal, and every weight is on the CPU (Review Focus 1).
- [x] **Step 2: Run; expect assertion failures.**
- [x] **Step 3: Implement.**
- [x] **Step 4: Run; expect PASS.** Then, on the GPU, in a scratch script on
  targets up to 2015 and without printing any error: two fits with seed 1 agree
  within 1e-6 (A10), and a saved GPU fit loads and forecasts with
  `CUDA_VISIBLE_DEVICES=""` (Review Focus 1). If the first check fails, the full
  run uses the CPU (R7). Record both results here.

  Results, 2026-12-27, revenue h = 1 and operating income h = 4, 1,000 steps and
  128 units:

  | Check | Result |
  |---|---|
  | Two GPU fits with seed 1 | Identical forecasts, so the full run uses the GPU |
  | A GPU fit opened without a GPU | Identical forecasts |
  | Size of a saved fit, and time to open it | 2.0 MB, 0.03 s |
  | One company's forecast on the CPU | 0.019 s: about 15 min in all of Protocol B with groups, three at once |
- [x] **Step 5: Propose the commit** `feat(nb05): add the LSTM forecaster`.

### Task 6: Choose a setting on old data

**Files:**
- Create: `src/app/services/neural/choosing.py`
- Test: `tests/services/neural/test_choosing.py`

**Interfaces:**
- Consumes: `protocol_a_splits`, `LstmSetting`, `ChosenSetting`.
- Produces:
  - `CHOOSING_ORIGINS: Final = 8`, `LAST_CHOOSING_TARGET: Final = pd.Timestamp("2015-12-31")`
  - `choosing_error(forecaster: Forecaster, dataset: pd.DataFrame) -> float`
  - `lowest_error(task: ForecastTask, errors: Mapping[LstmSetting, float]) -> ChosenSetting`

- [x] **Step 1: Write the failing tests:**
  - `test_only_targets_up_to_2015_are_used`: changing every later `y` does not
    change the error, and a recording forecaster never receives a later
    `target_date`.
  - `test_the_last_eight_origins_are_scored`: 8 fits; the last target is 2015-Q4.
  - `test_the_error_is_the_mean_over_all_rows`: a forecaster of zeros gives the
    mean of `|y|` over those rows.
  - `test_a_missing_forecast_is_refused`: `EvaluationError`, so a setting cannot
    win by skipping hard rows.
  - `test_the_lowest_error_wins_and_a_tie_goes_to_the_first`.
- [x] **Step 2: Run; expect assertion failures.**
- [x] **Step 3: Implement.** The rows shown to `predict` have no label columns, as
  in the harness.
- [x] **Step 4: Run; expect PASS.**
- [x] **Step 5: Propose the commit** `feat(nb05): choose the LSTM's setting on old data`.

### Task 6b: Stop on any day, continue on another

**Why.** `run_pieces` already saves each finished piece, but two things would still
lose work over several days:

| Problem | Fix |
|---|---|
| NB04 named the run's folder after the last commit. Any commit between two days, even of a document, would start again from zero | Name it after the last commit that changed the **code** |
| A Protocol B piece is about 1 h, and a check against ETS up to 3.5 h | Save each fit |

**Files:**
- Modify: `src/app/data/provenance.py`, its `__init__.py`,
  `src/app/services/evaluation/grouped.py`, its `__init__.py`
- Test: `tests/data/test_provenance.py`, `tests/services/evaluation/test_grouped.py`

**Interfaces:**
- Produces:
  - `source_commit(repository: Path) -> str`: the full hash of the last commit that
    changed what `uncommitted_source` watches
  - `GroupedForecaster(factory, *, groups: pd.Series, fits: SweepStore)`: the store
    replaces the dictionary, and `GroupFits` is removed. Each fit is saved as
    `group_<number>_<origin>`

The checks against ETS use the same class with 60 groups of one company, so their
fits are saved too. Saved fits also solve the memory question of Checkpoint 1:
they are read from disk, not kept in memory.

- [x] **Step 1: Write the failing tests:**
  - `test_a_commit_of_docs_or_outputs_keeps_the_source_commit`, and
    `test_a_commit_of_code_or_of_the_models_values_changes_it`.
  - `test_a_stopped_evaluation_continues_from_its_saved_fits`: a factory that fails
    at its fourth fit; a second evaluation with the same folder does not repeat
    the first three, and its forecasts equal those of an evaluation that never
    stopped (A14).
  - Task 2's five tests, with a store in a temporary folder.
- [x] **Step 2: Run; expect assertion failures.**
- [x] **Step 3: Implement.** `git log -1` limited to the watched paths, through
  GitPython as in `uncommitted_source`.
- [x] **Step 4: Run; expect PASS.** Measured on 2026-12-27, revenue h = 1, targets up to
  2015; the forecasts read back are identical:

  | One saved fit | Size | Load and forecast | All fits with groups (4,720) |
  |---|---|---|---|
  | LSTM, 32 units | 0.37 MB | 0.07 s | 1.7 GB |
  | LSTM, 128 units | 2.00 MB | 0.07 s | 9.4 GB |
  | LightGBM | 0.17 MB | 0.02 s | 0.8 GB |

  One check against ETS has 1,770 fits: up to 3.5 GB. The disk had 161 GB free.
- [x] **Step 5: Propose the commit** `feat(nb05): save each fit so a run can stop any day`.

### Task 6c: Check the grid with Optuna

**Files:**
- Create: `src/app/services/neural/optuna_search.py`
- Test: `tests/services/neural/test_optuna_search.py`

**Interfaces:**
- Consumes: `LstmSetting`, `lowest_error`, `SweepStore`, and `LstmOptunaConfig`
  (`ModelsConfig.lstm_optuna_check`), already added with Task 3.
- Produces:
  - `optuna_errors(error_of: Callable[[LstmSetting], float], *, search: LstmOptunaConfig, tries: SweepStore) -> dict[LstmSetting, float]`

**Values** (spec R5), already in `config/models.yaml`:

```yaml
# The check of the LSTM's grid only, never a final setting (NB05 R5).
lstm_optuna_check:
  trials: 50
  lookback: [4, 24]
  hidden_size: [16, 128]
  learning_rate: [0.0001, 0.1]
  steps: [250, 2000]
```

**How it continues.** Optuna picks each try from the ones before it, with a fixed
seed. So each try is saved with its setting and error. After a stop, the search
starts again from the first try, reads the saved errors in seconds, and goes on
with the first try that is missing. No database is needed. Tried on 2026-12-27
with a made-up error: a search stopped twice gave the same 50 tries as one that
never stopped.

- [x] **Step 1: Write the failing tests:**
  - `test_every_try_is_inside_its_range`, and `test_the_search_makes_all_its_tries`.
  - `test_the_search_learns_from_the_errors`: with the opposite errors, every try
    after the ten random ones is different.
  - `test_a_stopped_search_continues_as_if_it_never_stopped`: stopped at try 12,
    then run again: 38 new tries, and all 50 equal those of a whole search (A14).
  - `test_a_saved_try_with_another_setting_is_refused`: saved tries from other
    ranges raise an error instead of being mixed in.
  - `test_the_neural_package_does_not_need_optuna` follows NB04's.
- [x] **Step 2: Run; expect assertion failures.**
- [x] **Step 3: Implement** with `TPESampler(seed=RANDOM_SEED)`, as in NB04's
  `optuna_learner.py`. Not exported by the package's `__init__.py`, so the app
  does not import Optuna.
- [x] **Step 4: Run; expect PASS.**
- [x] **Step 5: Propose the commit** `feat(nb05): check the LSTM's grid with Optuna`.

### Task 7: The official test and the three rules

**Files:**
- Create: `src/app/services/neural/decisions.py`
- Modify: `src/app/services/evaluation/comparison.py`, its `__init__.py`
- Test: `tests/services/neural/test_decisions.py`,
  `tests/services/evaluation/test_comparison.py`

**Interfaces:**
- Produces:
  - `two_sided_verdicts(comparisons: Mapping[TargetVariable, ErrorComparison]) -> pd.DataFrame`:
    by target, `mae`, `against_mae`, `p_two_sided`, `p_holm`, and `verdict`:
    `better`, `worse`, `no clear difference`, or `not tested` when a forecast is
    missing
  - `grid_is_too_small(comparisons: Mapping[TargetVariable, ErrorComparison]) -> bool`
    (R5): Optuna's best setting against the grid's. NB04 had this rule in a cell; here
    it is tested
  - `nhits_joins(comparisons: Mapping[TargetVariable, ErrorComparison]) -> bool` (R9)
  - `is_close_loss(mae: float, ets_mae: float) -> bool` (R4)

- [x] **Step 1: Write the failing tests:**
  - `test_a_clear_loss_is_a_verdict_too`: a higher MAE with corrected p < 0.05 is
    `worse`, a lower one `better`.
  - `test_holm_corrects_the_two_sided_p`: p-values 0.01, 0.02, 0.03 and 0.04 become
    0.04, 0.06, 0.06 and 0.06, so only the first is significant.
  - `test_nhits_joins_when_two_targets_do_not_beat_the_baseline`: 1 of 4 → no; 2 of
    4 → yes; an equal MAE counts as not below.
  - `test_the_grid_is_too_small_when_optuna_wins_three_targets_and_one_clearly`.
  - `test_a_comparison_with_missing_forecasts_is_not_called_a_tie`.
  - `test_a_close_loss_is_above_ets_by_less_than_five_per_cent`: +4.9 % yes; +5 %
    no; equal no; −1 % no.
- [x] **Step 2: Run; expect assertion failures.**
- [x] **Step 3: Implement** with statsmodels' `multipletests(method="holm")`.
- [x] **Step 4: Run; expect PASS.**
- [x] **Step 5: Propose the commit** `feat(nb05): add the two-sided test and the decision rules`.

### Task 8: Measure what each model costs to run

**Files:**
- Create: `src/app/playground/serving_cost.py`
- Modify: `Dockerfile`, `src/app/services/neural/forecaster.py`
- Test: `tests/services/neural/test_forecaster.py`

**How it works.** The app's own `Dockerfile` makes two images: `app`, as deployed,
and `app-lstm`, with the `neural` group added by the build argument
`EXTRA_LIBRARIES`. A second Dockerfile was planned; the author preferred one, and it
measures the image that is really deployed.
`serving_cost.py <start moment> <model file> <row file>` runs once in a new process:
it loads a saved fit, forecasts one company one quarter ahead twice, and prints
one JSON line. The images do not hold the playground (`.dockerignore`), so the
command of Checkpoint 3 lends the script to the container.

| Measure (R13) | How |
|---|---|
| Start time | From just before `python` starts to the first forecast |
| Forecast time | The second forecast, with the model already loaded |
| Peak memory | `VmHWM` in `/proc/self/status`: the most this process ever used |
| Disk space | The model file, and `du -sb` of each image's `.venv` |

Peak memory includes library files that Linux can drop and read again. So a model
can run with a limit a little under its peak; only exit code 137 means "does not fit".

- [x] **Step 1: Extend the `Dockerfile`:** the empty `EXTRA_LIBRARIES`, and
  `libgomp1`. Without `libgomp1`, LightGBM could not be imported in the app's image.
- [x] **Step 2: Write the script.** The shell gives it the start moment, so Python's
  own start is counted. Like the rest of the playground, it has no unit test: Step 4
  is its check.
- [x] **Step 3, found by Step 4: a fit trained on the GPU could not be opened without
  one.** The library keeps the scales of its last batch on the GPU. `fit` now moves
  them to the CPU. The new test needs a GPU, so CI skips it.
- [x] **Step 4: Try it** with NB04's saved LightGBM and LSTM fits on targets up to
  2015, five times each. **Result, 2026-12-27,** 1 CPU, 2 GB, revenue h = 1:

  | | LightGBM | LSTM, 32 units | LSTM, 128 units |
  |---|---|---|---|
  | Start time, median | 3.4 s | 6.0 s | 6.2 s |
  | Forecast time, median | 0.003 s | 0.021 s | 0.021 s |
  | Peak memory, highest | 278 MB | 609 MB | 612 MB |
  | Model file | 1.2 MB | 0.4 MB | 2.0 MB |
  | Libraries | 0.85 GB | 2.00 GB | 2.00 GB |

  These try the method; the LSTM's settings are not chosen yet. With a limit of
  256 MB the LSTM stops with exit code 137, as expected.
- [x] **Step 5: Run** `uv run poe check`. Propose the commit
  `feat(nb05): measure what each model costs to run`.

### Task 9: The notebook

**Files:**
- Modify: `src/app/playground/05_neural_models.ipynb` (today only `TODO`s)
- Create: `src/app/playground/nb05_pieces.py`, `nb05_reports.py`, `nb05_charts.py`,
  `nb05_wandb.py`. The last two keep the notebook and the reports under the linter's
  600 lines.

Reuse from NB04: `Piece`, `run_pieces`, `run_records`, `incomplete_pieces`,
`protocol_a`, `evaluation_runs`, and the setup and records cells.

| Model name in the records | What it is | Protocol |
|---|---|---|
| `lstm` | Seed 1, the scored model | A and B (groups) |
| `lstm_seed_2` to `lstm_seed_5` | R7's other seeds | A |
| `lightgbm_grouped` | NB04's LightGBM and grid, with the groups | B |
| `lstm_one_out` | R4's check, one company at a time | B |

**A Protocol B piece that was stopped and continued** has the right forecasts, but
its `seconds` and `choices` cover only the last session: a saved fit is read, not
trained again. So the notebook marks these pieces as continued. Section 7 does not
use their time, and no report uses their choices.

Sections:

0. **Frozen inputs,** as in NB04, with `REHEARSAL`, `LSTM_DEVICE = "gpu"`,
   `LSTM_AT_ONCE = 3` and `LIGHTGBM_AT_ONCE = 8`. The full run loads the frozen
   settings here, so it stops at once if they are missing or not committed.
   The run's folder is `data/sweeps/nb05/{rehearsal|full}-<source_commit>/`. It also
   keeps the run's provenance, so every day uses the same run ID and commit. A cell
   shows how many parts of each section are finished and how many are left.
1. **Choose the settings (R5).** Rehearsal only. One piece per setting, target and
   horizon, with `SweepStore.run_all`. Shows the 24 errors for each target and
   horizon. **In the full run, sections 1 and 2 run too, but only read** the saved
   results: section 0 stops if one is missing, so nothing is chosen again.
   **Then the Optuna check:** the four searches, three at once; each search's tries;
   both best settings on 2016–2017 with `holm_verdicts`; and "grid holds" or "grid
   too small", from `grid_is_too_small`.
2. **Decide on NHITS (R9).** Rehearsal only. h = 1, targets up to 2017-12-31,
   `EvaluationSettings(n_origins=8, calibration_window=4)`: 8 origins, whose
   targets are 2016 and 2017. Shows the LSTM and the baseline to beat, and "joins"
   or "does not join".
   Then one Protocol B rehearsal, revenue h = 1, with the groups: minutes, memory,
   disk, and no missing forecast.
   **The last cell writes `config/lstm_settings.yaml`.** It comes last because the
   file counts as code: written earlier, an uncommitted file would stop the next
   day's session, and committing it would start a new folder.
3. **The full run,** 112 pieces in the run's folder. Seed 1 and
   LightGBM first, the other seeds last. Then the minutes of each model and
   protocol, and `incomplete_pieces` (A4).
4. **Checks against ETS (R4).** The list of close losses at H = 8 and H = 12, then
   one piece for each. An empty list is a result too, and is shown.
5. **Reports (R10),** one cell each: the official test; MAE against LightGBM, ETS
   and the baseline to beat, by horizon; Protocol B by history, against
   `lightgbm_grouped`, ETS and the baselines only; the reading of the LSTM against
   ETS, with both results of every check; LightGBM with groups against NB04's; the
   five seeds; the frozen settings and the tuning disadvantage.
6. **Records and final fits,** as in NB04 (A15). Final fits go to `models/trained/nb05/`: `lstm` for all
   16 targets and horizons, timed one at a time. **Each part is done once:** the
   records are written only if their run ID is not stored yet, and each finished fit
   is marked in the run's folder, so a second session does only the rest.
   LightGBM's are timed for h = 1 but not saved: NB04 has them. One row per target
   is saved for Checkpoint 3, `models/trained/nb05/row_{target}.joblib`, from
   `LIGHTGBM.rows`: both models can read it.
7. **Memory, size and time (R13),** from Checkpoint 3's JSON lines. Evaluation
   time is the sum of the pieces' own times, with the number run at once beside
   it; LightGBM's Protocol A comes from NB04's stored pieces.
8. **Everything to W&B (R12, A20),** the last section, from saved results only:
   nothing is trained again. Each finished W&B run is marked in the run's folder, so
   a second session sends only the rest.

   | W&B run | Tables and charts |
   |---|---|
   | `nb05-neural-{variable}-{A\|B}`, eight runs | `log_evaluation_run`, as in NB04; section 5's tables and charts for that target; the frozen settings; `held_out_groups` and the ETS checks (B); the five seeds and the final fits (A); minutes, fits, device and number at once of each piece |
   | `nb05-lstm-choosing`, one run | The 24 grid errors and the 50 Optuna tries of each target; the two comparisons on 2016–2017 and their decisions; the Protocol B rehearsal; minutes of each step |
   | `nb05-serving-cost`, one run | Section 7's table and Checkpoint 3's lines |

   The choosing results are read from the rehearsal's folder, which the frozen file's
   `git_commit` names. **Do not delete that folder.** A last cell compares the names of
   the tables sent with this list, so a missing one is seen.

- [x] **Step 1: Write the modules.** The function that compares Protocol B with
  stored records accepts ETS, SARIMAX and the baselines, and raises
  `EvaluationError` for any other model. This enforces R4's table (A7). It also
  checks that both have the same companies, origins and true values (A1).
- [x] **Step 2: Write the cells** while the author does not have the notebook open.
- [x] **Step 3: Try every cell without an LSTM error.** Copies of the cells ran in a
  temporary folder, with seasonal naive under the LSTM's name, W&B offline and a copy
  of the results store. The full run used h = 1 and 4. The Protocol B rehearsal and
  the final fits were also tried with real LSTMs, showing only their cost.
- [x] **Step 4: Run** `uv run poe check`; expect exit 0.
- [x] **Step 5: Propose the commit** `feat(nb05): add the runs and reports`.

### Checkpoint 1 — the author chooses the settings

- [x] Run sections 0 to 2 with `REHEARSAL = True`, about 4.3 h, up to 6.5 h. **Stop
  any day; to continue, restart the kernel and run the same cells again.** Until
  the settings file is written, do not change any code: that starts a new folder.
- [x] After the first pieces of each step, stop once on purpose and continue, to see
  that nothing finished is repeated (A14). The notebook was closed by accident during
  the rehearsal: the next session continued from 47 of 120 fits, and read the grid,
  Optuna's tries and the comparisons from disk. Four grid times that included the
  laptop's sleep were deleted and measured again.
- [x] Record the Optuna check and its decision in the spec (A19): the grid holds. **If the grid is too
  small, stop here:** the spec lists the new values and reasons first. The wider
  grid is a new folder, so the grid search starts again.
- [x] Check: every setting has an error; no forecast is missing; the Protocol B
  rehearsal fits in memory and on disk with three at once. If not, use fewer at once.
  Nothing is missing; three at once use 5.1 GB of memory and 0.22 GB of the GPU's,
  and each fit 2 MB of disk. The same seed gave the same forecasts (difference 0).
- [x] Record the times here, and the new estimate of the full run. If it is over
  two nights, stop and decide together.
- [x] Record the NHITS decision in the spec, with its four numbers (A12): it does
  not join.
  **If NHITS joins, stop here:** the spec lists its values and reasons first, and
  this plan gains a task for it.
- [x] The author commits the settings file, the decision and the notebook's
  outputs: `feat(nb05): freeze the LSTM's settings`. This commit comes before any
  calibration or test error (A8).
- [x] **Last moment to change the design.** After Checkpoint 2, any change would be
  chosen on the test quarters.

### Checkpoint 2 — the author runs the full run

- [x] Restart the kernel, set `REHEARSAL = False`, run sections 0 to 3, about 9 h
  (sections 1 and 2 only read).
  Stop any day and run the same cells again: finished work is loaded (A14).
  Delete the saved Protocol B fits only when every piece is finished.
- [x] Run section 4. The number of checks is known only now (0 to 16).
- [x] Run section 5. Check A1, A4, A5, A7, A9, A11 and A17, and report the results
  together, win or lose.
- [x] With the author's explicit approval, run section 6: it writes the results
  store and the final fits. Record the run ID here. If it stops, run it again: it
  does only what is missing.

**Done on 2026-12-29.** Run ID: `run-8f0f8b139ae549a8b15cc4805229e570`, 716,955
records, no missing forecast. Section 3 took about 6 h; section 4 had two
checks (revenue h = 2, free cash flow h = 1) and took 3 h 32 min. The earlier 53
files of the results store are unchanged (A15).

### Checkpoint 3 — the author measures the server

- [x] Build both images from the code of the full run:

  ```bash
  docker build -t app .
  docker build -t app-lstm --build-arg EXTRA_LIBRARIES="--group neural" .
  ```
- [x] Measure the final fits for h = 1, both models, four targets, in Git Bash. Each
  measurement is one line added to a file, so the same command continues after a
  stop. "Does not fit" (137) is a line too; any other failure stops the loop.

  ```bash
  export MSYS_NO_PATHCONV=1
  lines=data/sweeps/nb05/full-52ae788d269a/serving_cost.jsonl
  touch "$lines"
  for target in revenue operating_income ebitda free_cash_flow; do
    for pair in "app nb04/model_lightgbm" "app-lstm nb05/model_lstm"; do
      read -r image family <<< "$pair"
      model="${family}_${target}_h1"
      while [ "$(grep -c "\"$(basename "$model")\"" "$lines")" -lt 5 ]; do
        docker run --rm --cpus 1 --memory 2g --memory-swap 2g \
          -v "$(pwd -W)/models/trained:/models:ro" \
          -v "$(pwd -W)/src/app/playground/serving_cost.py:/serving_cost.py:ro" "$image" \
          sh -c 'exec python /serving_cost.py "$(date +%s.%N)" "$0" "$1"' \
          "/models/$model.joblib" "/models/nb05/row_$target.joblib" >> "$lines"
        code=$?
        if [ $code = 137 ]; then
          echo "{\"model\": \"$(basename "$model")\", \"exit_code\": 137}" >> "$lines"
        elif [ $code != 0 ]; then
          break 3
        fi
      done
    done
  done
  for image in app app-lstm; do
    bytes=$(docker run --rm "$image" du -sb /app/.venv | cut -f1)
    echo "{\"image\": \"$image\", \"libraries_bytes\": $bytes}" >> "$lines"
  done
  ```
- [x] Run section 7. Check A18.
- [x] With the author's explicit approval, run section 8: it publishes to W&B. Check
  A20. If it stops, run it again: it sends only what is missing. A W&B run cut in the
  middle is left incomplete, and the author deletes it by hand.

Done on 2026-12-29. All 40 measurements finished and none ran out of memory (A18).
The highest memory was 281 MB for LightGBM and 614 MB for the LSTM, and the
libraries take 0.85 GB and 2.00 GB. Section 8 sent 10 runs to W&B. Read back, all 10
are finished and nothing is missing. The 15 tables compared with the rows the
notebook shows are equal (A20).

### Task 10: Results

**Files:**
- Create: `docs/notes/nb05-results.md`
- Modify: the NB05 spec (results), this plan (status),
  `docs/CFO_COPILOT_MASTER_PLAN.md` (NB05 done), `docs/plans/thesis-update.md`

- [x] **Step 1: Write the note** in NB04's order: exit criterion, comparisons, pros
  and cons, what can and cannot be claimed. It says that the LSTM's setting was
  frozen while LightGBM's was not (R5), and that the groups cost the LSTM five
  training companies (R4).
- [ ] **Step 2: Propose the commit** `docs(nb05): record the results`.
- [ ] **Step 3: Propose the pull request.** Merge with a merge commit, so the commit
  that the records cite stays in `master`.
- [ ] **Step 4: Thesis,** in its own round and with the author's approval.

## Spec coverage

| Spec | Acceptance | Where |
|---|---|---|
| R1 | A1 | 2, 5, 9, Checkpoint 2 |
| R2 | — | 5 |
| R3 | A2, A3, A4 | 4, 5 |
| R4 | A5, A6, A7, A17 | 2, 4, 5, 7, 9, Checkpoint 2 |
| R5 | A8, A19 | 3, 6, 6c, Checkpoint 1 |
| R6 | A9 | 7, 9 |
| R7 | A10, A11 | 5, 9 |
| R8 | — | The harness, unchanged |
| R9 | A12 | 7, 9, Checkpoint 1 |
| R10 | A13 | 9 |
| R11 | A14 | 6b, 6c, 9, Checkpoints 1 to 3 |
| R12 | A15, A16, A20 | 1, 9, Checkpoint 3 |
| R13 | A18 | 8, 9, Checkpoint 3 |
