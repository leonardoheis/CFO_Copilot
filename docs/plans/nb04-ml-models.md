# NB04 ML models — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Score pooled LightGBM, Ridge and ElasticNet through the frozen NB02
harness, with the variants that explain their results.

**Architecture:** A new package, `src/app/services/tabular/`, holds one
`Forecaster` that tunes and fits any of three learners inside the training rows
the harness gives it. Variants differ only in their data: the feature columns,
the company grouping, the target arm or the macro order. The notebook
orchestrates, as NB03's does.

**Tech Stack:** LightGBM 4.7, scikit-learn 1.7, statsmodels (Holm), Optuna 5.1
(development only), the NB02 harness at `nb02-v1.3.0`.

**Spec:** [`docs/specs/nb04-ml-models.md`](../specs/nb04-ml-models.md),
accepted 2026-12-15, amended 2026-12-16 with the Optuna check (R12) and
2026-12-18 with the values file (R13).

**Status:** done, 2026-12-21. Tasks 1 to 11 and both checkpoints are complete:
the full run, the [results note](../notes/nb04-results-and-model-comparison.md),
the thesis round (thesis repository `0badf32` and after) and
[pull request #23](https://github.com/leonardoheis/CFO_Copilot/pull/23).
Follow-up work is in [`playground-reorganisation.md`](playground-reorganisation.md).

## Global Constraints

- `harness_version` stays `nb02-v1.3.0`. Nothing that scores a forecast changes.
- Inputs come from the freeze `data/backups/thesis_2026-10-30/` only. The
  feature files are never rewritten.
- **No test error is looked at before Checkpoint 2.** Development runs use rows
  whose target date is on or before 2017-12-31.
- Seed 42 (`RANDOM_SEED`).
- No `# noqa`, `# nosec`, `# type: ignore[no-any-return]` or `@staticmethod`;
  mypy strict; names over comments (`CLAUDE.md`).
- Red, green, refactor, with the given / when / then layout. Each task ends
  with `uv run poe check` green.
- **The author runs every notebook cell and approves every commit and push.**
  "Propose the commit" means: summarize, then wait. Commits that contain the
  notebook use `SKIP=pre-commit-update,nbstripout`.
- CatBoost is not installed (spec R11).
- Optuna runs in the rehearsal only, and produces no registered result
  (spec R12).
- Every tuned or hand-fixed value comes from `config/models.yaml`, and matches
  spec R13's table (spec R13).

## Review Focus

Cases the spec implies that a first version would likely miss. Each is tested
in the task named.

1. **A company whose feature is missing in every row** (UNH, UNP: gross margin).
   In a local linear model the whole column is empty: the fit must still work
   and forecast (Task 3).
2. **A revenue arm defined on more rows than the default.** Every arm must train
   and score on the same rows (Task 1).
3. **A held-out company at H = 8**, with five features blank that its training
   rows have: every row still gets a finite forecast (Task 4).
4. **A sector absent from the training rows**, or a target quarter not seen
   there: a forecast, not an error (Task 3).
5. **An interrupted 5-hour run:** it resumes by piece, and never mixes pieces
   from two commits (Task 9).

## Layout

| File | Holds |
|---|---|
| `src/app/services/tabular/dataset.py` | The rows of one task: arm target, naive anchor, shuffled macro |
| `src/app/services/tabular/features.py` | Feature columns by ablation group |
| `config/models.yaml` | Each model's grid and fixed values (spec R13) |
| `src/app/services/tabular/config.py` | Loads and checks `config/models.yaml` |
| `src/app/services/tabular/learners.py` | `LightGbmLearner`, `RidgeLearner`, `ElasticNetLearner` and their settings |
| `src/app/services/tabular/grouping.py` | Which companies share a model |
| `src/app/services/tabular/forecaster.py` | `TabularForecaster`: tuning, fitting, predicting |
| `src/app/services/tabular/variants.py` | The registered models and R7's variants, by name |
| `src/app/services/tabular/optuna_learner.py` | The Optuna search that checks LightGBM's grid (spec R12) |
| `src/app/services/tabular/explanation.py` | SHAP values by feature group and sector |
| `src/app/services/evaluation/comparison.py` | Adds Holm's correction and the comparison with stored records |
| `src/app/playground/04_ml_models.ipynb` | The runs and the reports |

`app.injections` does not import `tabular`, so the API never loads LightGBM
(spec R10). The notebook builds the forecasters, as NB03 does.

## Estimated machine time

**Six evaluations run at once, each LightGBM fit on one thread.** Measured
2026-12-16 on the author's laptop (6 cores, 12 threads), one tuned LightGBM on
4,532 rows, times only:

| At once | Threads each | Time per tuned fit | Protocol B's 28,320 fits |
|---|---|---|---|
| 1 | 4 | 0.87 s | 6.8 h |
| **6** | **1** | **0.40 s** | **3.1 h** |
| 10 | 1 | 0.31 s | 2.4 h |
| 12 | 1 | 0.27 s | 2.1 h |

Six leaves half of the threads free for other work. One and four threads gave
identical forecasts. **The GPU is not used:** on these rows LightGBM 4.6.0 took
1.3 to 1.4 s for 400 trees on the RTX A4000 against 0.4 s on the CPU, and the
4.7.0 Windows package has no GPU support.

Measured 2026-12-15: a tuned pooled LightGBM takes about 0.6 s per origin, 60
local ones 12 s. Measured 2026-12-16: an Optuna search of 50 trials takes 6.5
to 15.8 s per fit on the rehearsal's rows.

The estimates below leave out the harness's own work and any slowdown from heat.
Checkpoint 1 replaces them.

| Run | Time, six at once |
|---|---|
| Optuna check, rehearsal only | under 25 min, its time one at a time on 4 threads (108 fits) |
| LightGBM, Protocol B | about 3 to 3.5 h |
| LightGBM variants, Protocol A | about 1 h |
| Ridge and ElasticNet | not measured with this tuning; Checkpoint 1 times them |
| A7's repeat | about 1 h for Protocol A again, plus about 40 min for one Protocol B horizon run alone |

---

### Task 1: The rows of one task

**Files:**
- Create: `src/app/services/tabular/__init__.py`, `src/app/services/tabular/dataset.py`
- Test: `tests/services/tabular/__init__.py`, `tests/services/tabular/test_dataset.py`

**Interfaces:**
- Consumes: `BaselineForecaster`, `Baseline.NAIVE`, `ForecastTask`,
  `TargetTransformer`, `MACRO_COLUMNS`.
- Produces:
  - `NAIVE_ANCHOR: Final = "naive_anchor"`
  - `task_rows(dataset: pd.DataFrame, *, panels: Mapping[str, pd.DataFrame], task: ForecastTask) -> pd.DataFrame`
  - `with_shuffled_macro(rows: pd.DataFrame, *, seed: int) -> pd.DataFrame`

- [x] **Step 1: Write the failing tests**, on two companies from `make_panel`
  and the real feature builder (the `panels` fixture has no macro columns):
  - `test_the_anchor_is_naive_s_forecast_in_the_arm`: for `log_diff4` at h = 1,
    `naive_anchor` equals log revenue at the origin minus log revenue three
    quarters earlier; for `log_diff1` it is 0.
  - `test_the_anchor_reads_nothing_after_the_origin`: `LookaheadGuard.check`
    passes on `task_rows(...)[["naive_anchor"]]` at origins 8, 12 and 15, in
    `log_diff4`: in the default arm the origin's revenue cancels out, so a leak
    would not show.
  - `test_every_arm_keeps_the_default_arm_s_rows`: with `log_diff1`,
    `y.notna()` equals the input's `y.notna()`, and `y` is log revenue at the
    target minus log revenue at the origin.
  - `test_the_default_arm_keeps_its_stored_target`: `y` is unchanged, exactly.
  - `test_the_regime_is_removed`: `seasonality_regime` is not a column.
  - `test_shuffled_macro_moves_whole_quarters`: every company has the same macro
    row at a given origin; the set of macro rows is the original one; the order
    differs; `real_rate` still equals `fed_funds − cpi_yoy`; the same seed gives
    the same order; no other column changes.
- [x] **Step 2: Run** `uv run pytest tests/services/tabular/test_dataset.py`.
  Create the functions with their signatures and `return dataset` first, so the
  failures are assertions and not import errors.
- [x] **Step 3: Implement.** The anchor is
  `BaselineForecaster(Baseline.NAIVE, panels=panels, task=task).predict(dataset)["y_hat"]`.
  The arm's target is `TargetTransformer.make` per panel, set to NaN where the
  stored `y` is NaN.
- [x] **Step 4: Run the tests; expect PASS.** Checked on the 16 frozen files too:
  the default arm's target equals the stored one exactly, every arm has the same
  labelled rows, and only EBITDA lacks anchors (1, 2 and 2 labelled rows at
  h = 1, 2 and 3).
- [x] **Step 5: Propose the commit** `feat(nb04): build the rows of one task`.

### Task 2: Feature columns by group

**Files:**
- Create: `src/app/services/tabular/features.py`
- Test: `tests/services/tabular/test_features.py`

**Interfaces:**
- Consumes: `feature_groups_by_column()`, `NAIVE_ANCHOR`.
- Produces:
  - `AblationGroup(StrEnum)`: `OWN_HISTORY`, `MARGINS`, `MACRO`, `REAL_RATE`,
    `ADDED_MACRO`, `TARGET_QUARTER`, `SECTOR`, `FLAGS`, `NAIVE_ANCHOR`
  - `ABLATION_COLUMNS: Final[Mapping[AblationGroup, tuple[str, ...]]]`
  - `model_features(without: AblationGroup | None = None) -> tuple[str, ...]`

- [x] **Step 1: Write the failing tests:**
  - `test_the_registered_models_use_every_feature_but_the_regime`: the columns
    are `feature_groups_by_column()` without `seasonality_regime`, plus
    `naive_anchor`.
  - `test_removing_macro_also_removes_the_real_rate`: none of `MACRO_COLUMNS`,
    nor `real_rate`, remains.
  - `test_the_added_macro_group_is_the_three_d24_series`:
    `("yield_spread_10y2y", "mfg_confidence", "sp500_return_lag1")`.
  - `test_every_feature_belongs_to_a_group`: the union of `ABLATION_COLUMNS`
    equals `model_features()`.
  - `test_removing_a_group_removes_its_columns_and_nothing_else`, for every group.
- [x] **Step 2: Run; expect assertion failures.**
- [x] **Step 3: Implement**, deriving the columns from
  `feature_groups_by_column()`.
- [x] **Step 4: Run; expect PASS.**
- [x] **Step 5: Propose the commit** `feat(nb04): name the feature groups`.

### Task 3: The three learners

**Files:**
- Create: `src/app/services/tabular/learners.py`,
  `src/app/services/tabular/config.py`, `config/models.yaml`
- Modify: `pyproject.toml` (`uv add lightgbm`), `uv.lock`,
  `.pre-commit-config.yaml` (the linters' own environments),
  `src/app/settings.py` (`MODELS_CONFIG_PATH`), `src/app/data/provenance.py`
- Test: `tests/services/tabular/test_learners.py`,
  `tests/services/tabular/test_config.py`, `tests/data/test_provenance.py`

**Interfaces:**
- Produces:
  - `FittedLearner(Protocol)`: `predict(rows: pd.DataFrame) -> np.ndarray` and
    `converged: bool`, always true except for an ElasticNet that used all its
    iterations
  - `Learner[SettingT: Hashable](Protocol)`:
    `trial_forecasts(training: pd.DataFrame, validation: pd.DataFrame) -> dict[SettingT, np.ndarray]`
    (each candidate setting's forecasts, in the order of `validation`; a frame
    would turn the named settings into plain tuples) and
    `fit(training: pd.DataFrame, setting: SettingT) -> FittedLearner`
  - `FittedLightGbm`, whose `model` is the `LGBMRegressor` Task 7 explains
  - `LightGbmSetting(NamedTuple)`: `leaves: int, minimum_leaf: int, trees: int, shrinkage: float`
  - `LightGbmLearner(features, config: LightGbmConfig)`
  - `RidgeLearner(features, config: RidgeConfig)`, setting `penalty: float`
  - `ElasticNetLearner(features, config: ElasticNetConfig)`, setting
    `ElasticNetSetting(NamedTuple)`: `l1_ratio: float, penalty_share: float`
  - `ModelsConfig` (frozen Pydantic, `extra="forbid"`), sections `lightgbm`,
    `ridge`, `elasticnet`; `load_models_config(path: Path) -> ModelsConfig`,
    raising `ConfigError`; `Settings.MODELS_CONFIG_PATH`
  - `uncommitted_source` also names `config/models.yaml`

**Values:**

The values themselves are spec R13's table, written in `config/models.yaml`
(`lightgbm`: `learning_rate`, `leaves`, `minimum_leaf`, `trees`, `shrinkage`;
`ridge`: `penalties`; `elasticnet`: `l1_ratios`, `penalty_shares`,
`max_iterations`). The code fixes only what defines the experiment:
`objective="regression_l1"`, `random_state=RANDOM_SEED`, `deterministic=True`,
`force_row_wise=True`, `verbosity=-1`, `n_jobs=1`.

- [x] **Step 1: Add the dependency:** `uv add lightgbm`. Run
  `uv run poe typecheck`. If LightGBM ships no types, add it to the existing
  `[[tool.mypy.overrides]]` list.
- [x] **Step 2: Write the failing tests:**
  - `test_lightgbm_learns_a_threshold_a_line_cannot` and
    `test_ridge_learns_a_linear_effect`, on 400 synthetic rows: each validation
    MAE is under half of predicting zero.
  - `test_a_smaller_shrinkage_scales_the_forecast`: at equal trees and leaves,
    the 0.5 column is exactly half the 1.0 column.
  - `test_a_trial_matches_a_fit_of_its_setting`, for all three learners: a
    trial's forecast equals that of a fit on the same rows (`approx`), so a
    50-tree trial equals a 50-tree fit.
  - `test_each_learner_tries_its_whole_grid`: as many settings as the product
    of its lists in the file.
  - `test_a_trial_never_sees_the_validation_targets`, for all three.
  - `test_the_linear_models_fill_with_the_training_median`: changing the rows
    being forecast does not change the value used to fill them.
  - `test_a_feature_missing_in_every_row_is_accepted`, for all three learners:
    finite forecasts (Review Focus 1).
  - `test_an_unseen_sector_is_forecast`, for all three (Review Focus 4).
  - `test_a_penalty_share_of_one_keeps_only_the_mean`: ElasticNet's forecast is
    the training mean.
  - `test_a_fit_that_runs_out_of_iterations_says_so`: ElasticNet with
    `max_iter` patched to 1 has `converged` False and a finite forecast.
- [x] **Step 3: Run; expect assertion failures** (stubs first, as in Task 1).
- [x] **Step 4: Implement.**
  - LightGBM fits 400 trees once per leaf setting and reads the smaller counts
    with `predict(num_iteration=...)`. It receives missing values as they are.
    `sector` stays a pandas category.
  - The linear learners share one scikit-learn `ColumnTransformer`:
    `SimpleImputer(strategy="median", keep_empty_features=True)` and
    `StandardScaler` for numbers;
    `OneHotEncoder(handle_unknown="ignore")` for `sector` and
    `target_quarter`. It keeps only the columns in `features`.
  - ElasticNet's trials use `enet_path`, its final fit `ElasticNet`.
- [x] **Step 5: Run; expect PASS.** On real pre-2018 rows every trial is finite,
  nothing warns, and 1 and 12 threads give identical forecasts for all three. One
  tuned linear fit takes about 0.04 s.
- [x] **Step 6: Write the failing tests for the values file** (spec R13):
  - `test_the_shipped_file_loads`.
  - `test_an_unknown_name_is_refused`: `leafs:` instead of `leaves:`.
  - `test_an_empty_list_is_refused` and `test_a_repeated_value_is_refused`.
  - `test_a_value_that_cannot_run_is_refused`, the message naming section and
    value: 1 leaf, 0 trees, a shrinkage of 1.5, a learning rate of 0, a negative
    penalty, an L1 share of 0 or 1.5, a penalty share of 0, 0 iterations.
  - `test_edited_or_new_code_and_the_lockfile_are_uncommitted_source` gains
    `config/models.yaml`; `test_notebooks_and_docs_are_not_source` gains
    `config/companies.yaml`.
  - The learners' tests build their learners from the shipped file, and the
    convergence test passes `max_iterations=1` instead of patching a constant.
- [x] **Step 7: Run; expect assertion failures.**
- [x] **Step 8: Implement**, and move the values from `learners.py` to the file.
- [x] **Step 9: Run** every hook on the changed and new files; expect exit 0. On real pre-2018 rows ElasticNet's 140 settings
  converge without a warning, 0.05 s per tuned fit.
- [x] **Step 10: Propose the commit** `feat(nb04): add the LightGBM, Ridge and ElasticNet learners`.

### Task 4: The forecaster

**Files:**
- Create: `src/app/services/tabular/grouping.py`, `src/app/services/tabular/forecaster.py`
- Test: `tests/services/tabular/test_grouping.py`, `tests/services/tabular/test_forecaster.py`

**Interfaces:**
- Consumes: `Learner`, `FittedLearner`.
- Produces:
  - `Grouping(StrEnum)`: `ALL`, `SECTOR`, `VOLATILITY`, `COMPANY`
  - `company_groups(training: pd.DataFrame, grouping: Grouping) -> pd.Series`
    (group label by ticker)
  - `Choice(NamedTuple)`: `origin: pd.Timestamp, training_rows: int, setting: Hashable, converged: bool`
  - `TabularForecaster[SettingT](learner: Learner[SettingT], *, choices: list[Choice], grouping: Grouping = Grouping.ALL)`,
    a `Forecaster`. `choices` is required: spec R5 keeps every choice, and a
    run's folds share one list, as NB03 shares `fits`.

**Rules:**
- Validation rows: those whose `target_date` is among the last four distinct
  target dates of `train`, whatever the company.
- One setting per fit, for every group: the lowest mean absolute error over all
  the groups' validation rows together. A tie goes to the first candidate.
- After choosing, each group refits on all its training rows.
- Volatility groups: three equal groups by the rank of each company's standard
  deviation of `growth_yoy_lag1` over the training rows.
- A non-finite forecast becomes NaN.
- A group with no rows before, or none inside, the last four quarters takes no
  part in the choice and is still refit. If no group can take part, `fit`
  raises `NothingToValidateError`, naming the origin: that happens only when
  the training rows span four quarters or fewer.
- A held-out company's group comes from its own rows under `ALL` and `SECTOR`;
  under `VOLATILITY` and `COMPANY` it has none, and its forecast is missing.
- `Choice.origin` is the latest target date of the training rows.

- [x] **Step 1: Write the failing tests**, with a recording learner where the
  test is about which rows are used:
  - `test_the_last_four_target_quarters_validate`: the trial's training rows
    contain none of them, and the refit contains them all.
  - `test_the_setting_with_the_lowest_pooled_error_wins`: two groups prefer
    different settings; the one with the lower joint error is used for both.
  - `test_a_tie_goes_to_the_first_candidate`.
  - `test_training_of_four_quarters_or_fewer_is_refused`.
  - In `test_grouping.py`: `test_companies_are_grouped_by_the_grouping` and
    `test_volatility_groups_pair_companies_by_their_training_spread`.
  - `test_each_company_is_forecast_by_its_own_group`.
  - `test_a_non_finite_forecast_is_missing`.
  - `test_each_fit_records_its_choice`: origin, row count, setting, and whether
    every group's fit converged.
  - `test_both_protocols_score_every_row`: through `harness.evaluate` and
    `harness.evaluate_new_companies` with a real Ridge learner; no row is
    missing at H = 8 (Review Focus 3).
  - `test_a_held_out_company_never_reaches_a_learner`: no call to the recording
    learner contains the ticker being scored (spec A3).
- [x] **Step 2: Run; expect assertion failures.**
- [x] **Step 3: Implement.** `sector` and `ticker` come from the rows.
- [x] **Step 4: Run; expect PASS.**
- [x] **Step 5: Propose the commit** `feat(nb04): tune and fit inside the training rows`.

### Task 5: Registered models and variants

**Files:**
- Create: `src/app/services/tabular/variants.py`,
  `tests/services/tabular/conftest.py` (Task 1's `panels` and `dataset`
  fixtures, moved to be shared)
- Modify: `config/models.yaml` and `config.py` (`local_minimum_leaf`)
- Test: `tests/services/tabular/test_variants.py`

**Interfaces:**
- Consumes: everything above.
- Produces:
  - `TabularModel(StrEnum)`: `LIGHTGBM`, `RIDGE`, `ELASTICNET`
  - `Change`: the one thing a variant changes, one of `Registered()`,
    `Grouped(grouping=...)` (refuses `ALL`), `Ablated(without=...)`,
    `MacroShuffled(seed=...)`, `InArm(arm=...)`; frozen Pydantic models, so a
    variant with two changes cannot be built
  - `Variant(BaseModel, frozen)`: `model: TabularModel`,
    `change: Change = Registered()`; property `name: str`; methods
    `config(shipped: ModelsConfig) -> ModelsConfig`,
    `task_for(task: ForecastTask) -> ForecastTask`,
    `rows(dataset, *, panels, task) -> pd.DataFrame` and
    `forecaster(config: ModelsConfig, *, choices: list[Choice]) -> ModelForecaster`
  - `ModelForecaster`: the union of the three `TabularForecaster[...]` types
  - The registered models are `Variant(model=model) for model in TabularModel`;
    no separate constant repeats them.
  - `explaining_variants(variable: TargetVariable) -> tuple[Variant, ...]`

**Names** (the `model` value in the records): the registered models are
`lightgbm`, `ridge`, `elasticnet`. A variant adds what it changes:
`lightgbm_by_sector`, `lightgbm_by_volatility`, `lightgbm_local`,
`lightgbm_without_macro`, `lightgbm_macro_shuffled_1` to `_5`,
`lightgbm_log_diff1`.

- [x] **Step 1: Write the failing tests:**
  - `test_three_models_are_registered_on_every_feature_and_company`.
  - `test_the_variants_explain_lightgbm_and_ridge`: per model, 3 groupings, 9
    ablations and 5 shuffles, plus 2 arms for revenue: 38 variants for revenue,
    34 for each other target.
  - `test_the_registered_grouping_is_not_a_change`: `Grouped(grouping=ALL)`
    is refused.
  - `test_names_are_unique_and_never_a_registered_name`.
  - `test_local_lightgbm_may_use_a_smaller_leaf`: its candidates include a
    minimum leaf of 5 beside 20; no other variant's do. The values come from a
    new `local_minimum_leaf` list in the file's `lightgbm` section (spec R13).
  - `test_an_arm_variant_is_scored_in_its_arm`,
    `test_a_variant_s_rows_are_its_task_s_rows`,
    `test_a_shuffled_variant_trains_on_its_shuffled_macro`.
  - `test_an_ablated_group_does_not_move_the_forecast`: Ridge without macro
    gives the same forecast when a macro feature changes; registered Ridge
    does not.
  - `test_each_model_tunes_over_its_own_settings` and
    `test_local_lightgbm_chooses_among_its_own_leaves`: every branch of
    `forecaster` is run, and local LightGBM's leaves reach its learner.
- [x] **Step 2: Run; expect assertion failures.**
- [x] **Step 3: Implement.**
- [x] **Step 4: Run; expect PASS.**
- [x] **Step 5: Propose the commit** `feat(nb04): register the models and their variants`.

### Task 6: The registered tests and ETS

**Files:**
- Modify: `src/app/services/evaluation/comparison.py`, `src/app/services/evaluation/__init__.py`
- Test: `tests/services/evaluation/test_comparison.py`

**Interfaces:**
- Produces:
  - `holm_verdicts(comparisons: Mapping[TargetVariable, ErrorComparison]) -> pd.DataFrame`:
    indexed by target, with `mae`, `against_mae`, `p_one_sided`, `p_holm` and
    `beats` (lower MAE and `p_holm` < 0.05)
  - `compare_with_records(evaluation: Evaluation, records: pd.DataFrame) -> ErrorComparison`:
    against one stored model's Protocol A records for the same task

- [x] **Step 1: Write the failing tests:**
  - `test_holm_s_correction_matches_the_hand_worked_values`: p of 0.01, 0.02,
    0.03 and 0.04 become 0.04, 0.06, 0.06 and 0.06, so only the first beats.
  - `test_a_lower_p_with_a_higher_error_does_not_beat`.
  - `test_a_comparison_with_records_equals_one_with_their_evaluation`: the
    records of an evaluation give the same `ErrorComparison` as
    `compare_errors` with that evaluation.
  - `test_records_of_another_horizon_are_refused`: `EvaluationError`. The
    target, the protocol (A) and a single model are checked the same way.
  - `test_a_voided_comparison_still_counts_among_the_four_targets`
    (characterization): a NaN p stays NaN, never beats, and still counts in
    Holm's family, so the other targets face the bar of four.
- [x] **Step 2: Run; expect assertion failures.**
- [x] **Step 3: Implement** with `statsmodels.stats.multitest.multipletests(method="holm")`.
  Records repeat each forecast once per interval level: keep one level.
  `compare_errors` and `compare_with_records` share one private comparison
  of a scored evaluation with another model's forecasts.
- [x] **Step 4: Run; expect PASS.**
- [x] **Step 5: Propose the commit** `feat(evaluation): correct registered tests and compare with stored records`.

### Task 7: SHAP values, and the image still starts

**Files:**
- Create: `src/app/services/tabular/explanation.py`
- Modify: `learners.py` (`FittedLightGbm.features` and `.shrinkage` public),
  `src/app/injections/bootstrap.py` (wire `app.api` only)
- Test: `tests/services/tabular/test_explanation.py`, `tests/api/test_app_imports.py`

**Interfaces:**
- Consumes: `LightGbmLearner.fit(rows, setting) -> FittedLightGbm` (Task 3),
  with the final fit's chosen setting.
- Produces:
  - `contributions(fitted: FittedLightGbm, rows: pd.DataFrame) -> pd.DataFrame`:
    one row per row of `rows`, one column per feature, then `base_value`;
    shrinkage included, so each row sums to the forecast. The notebook
    (Task 9) sums the columns of each NB01 `FeatureGroup` per row, then takes
    the mean absolute value by sector. Ablation groups overlap, so they cannot
    be summed.

- [x] **Step 1: Write the failing tests:**
  - `test_contributions_and_the_base_value_sum_to_the_forecast`.
  - `test_a_feature_the_model_ignores_contributes_nothing`.
  - `test_the_api_starts_without_lightgbm`: in a fresh interpreter
    (`multiprocessing`'s spawn context; bandit refuses `subprocess`),
    `sys.modules["lightgbm"] = None`, then `create_app()` succeeds, as uvicorn
    runs it. Importing `app.api.app` alone was not enough: Step 5 found that
    `configure_container()` wired the whole `app` package, which imports every
    module, `tabular` included, so the image's API crashed on `libgomp.so.1`
    from Task 3 on. The test failed on that, and wiring now covers `app.api`
    only, the one package that injects.
- [x] **Step 2: Run; expect assertion failures for the first two.**
- [x] **Step 3: Implement** with LightGBM's own `predict(pred_contrib=True)`
  (TreeSHAP). **Changed 2026-12-21:** `shap` is in the `research` group, only to
  draw section 6's charts. LightGBM still calculates the values.
- [x] **Step 4: Run; expect PASS.**
- [x] **Step 5: Build and start the image** (spec A9), with Docker Desktop
  running: `uv run poe docker-build`, then `uv run poe docker-run`, then
  `curl http://localhost:8000/health`. Expected: HTTP 200. Also run
  `docker run --rm app python -c "import lightgbm"` and record the result here:
  if it fails on `libgomp.so.1`, NB09 must install it before serving LightGBM.
  **Result, 2026-12-19:** after the wiring fix, HTTP 200
  (`{"status":"healthy",...}`), no traceback. `import lightgbm` in the image
  fails: `OSError: libgomp.so.1: cannot open shared object file`. **NB09 must
  install `libgomp1` in the image before it serves LightGBM.**
- [x] **Step 6: Propose the commit** `feat(nb04): explain LightGBM by sector`.

### Task 8: The Optuna check's learner

**Files:**
- Create: `src/app/services/tabular/optuna_learner.py`
- Modify: `pyproject.toml` (`uv add --group dev optuna`), `uv.lock`,
  `config/models.yaml` and `config.py` (`lightgbm_optuna_check`),
  `learners.py` (`SHARED_LIGHTGBM_VALUES`), the spec's R13 table
- Test: `tests/services/tabular/test_optuna_learner.py`,
  `test_package_imports.py`, `test_config.py`; Task 3's synthetic `rows`
  fixture moves to the shared `conftest.py`

The `dev` group reaches the tests and CI, and not the production image.

**Interfaces:**
- Consumes: the `Learner` protocol, so `TabularForecaster` needs no change.
- Produces:
  - `OptunaSetting(NamedTuple)`: `leaves: int, learning_rate: float, minimum_leaf: int, feature_share: float, row_share: float, l1: float, l2: float, trees: int, shrinkage: float`
  - `OptunaLightGbmLearner(features, grid: LightGbmConfig, search: LightGbmOptunaConfig)`,
    a `Learner`; the trials come from `search`. `tabular/__init__.py` does not
    re-export it, so importing `app.services.tabular` never needs Optuna.
  - `LightGbmOptunaConfig`: `trials`, and `[low, high]` for each searched value;
    loading refuses a range that does not rise.
  - `SHARED_LIGHTGBM_VALUES` in `learners.py`: the loss, seed, threads and
    determinism both learners pass to LightGBM, so R12 compares like with like.

**Values:**

| Setting | Search range |
|---|---|
| leaves | 4 to 63, log scale |
| learning rate | 0.01 to 0.2, log scale |
| minimum leaf | 5 to 100, log scale |
| feature share, row share | 0.4 to 1 (rows resampled at every tree) |
| L1 and L2 penalties | 0.001 to 10, log scale |
| trees, shrinkage | the grid's values, all read from each trial's one 400-tree fit |

The ranges and the 50 trials go in a new `lightgbm_optuna_check` section of
`config/models.yaml` (spec R13), checked on loading as Task 3's sections are.
Everything else is fixed as in Task 3. Sampler: `TPESampler(seed=RANDOM_SEED)`,
trials one after another.

- [x] **Step 1: Add the dependency.** Run `uv run poe typecheck`; treat a missing
  type package as in Task 3, step 1. Optuna 5.1.0 ships its own types.
- [x] **Step 2: Write the failing tests**, with 3 trials on Task 3's synthetic
  rows:
  - `test_every_trial_offers_every_tree_count_and_shrinkage`: 60 distinct
    settings, one column each.
  - `test_the_search_is_repeatable`: two calls give identical columns and
    forecasts.
  - `test_a_trial_matches_a_fit_of_its_setting`: a trial's column equals the
    forecast of `fit(training, setting)` on the same rows (`approx`).
  - `test_the_tabular_package_does_not_need_optuna`: in a subprocess,
    `sys.modules["optuna"] = None`, then importing `app.services.tabular`
    succeeds. It passes at once; proved 2026-12-19 with `import optuna` at the
    top of `tabular/__init__.py` ("import of optuna halted"), then reverted.
    In its own file: the learner tests import Optuna at the top.
  - The config tests: the shipped section loads; a falling range, no trials,
    one leaf, a zero rate or leaf, a share outside (0, 1] or a zero penalty is
    refused.
- [x] **Step 3: Run; expect assertion failures** for the first three. The
  repeatability test passed against the stub, which is deterministic; it
  proves itself only against the real search.
- [x] **Step 4: Implement.** A trial's objective is its lowest validation MAE over
  the 20 tree and shrinkage pairs.
- [x] **Step 5: Run; expect PASS.**
- [x] **Step 6: Propose the commit** `feat(nb04): add the Optuna search that checks the grid`.

### Task 9: The notebook

**Files:**
- Modify: `src/app/playground/04_ml_models.ipynb` (today four `TODO` sections)
- Create: `src/app/playground/nb04_pieces.py` (`Bench`, `PieceKey`, `Piece`,
  `run_pieces`, `run_records`) and `src/app/playground/nb04_reports.py` (the
  section 4 tables), as NB03 keeps `nb03_selective.py`: pylint refuses a
  notebook over 600 lines, and a worker process returns a piece whose type a
  module defines. Both are outside coverage, like every playground file.
- Modify: `src/app/services/tracking/config.py` (`RunConfig.models`)
- Test: `tests/services/tracking/test_config.py`

Follow `03_statistical_models.ipynb`: frozen inputs, the provenance cell that
refuses edited modules, `SweepStore` pieces, records, W&B. Section by section:

0. **Frozen inputs**, as NB03.
1. **Rehearsal on quarters up to 2017.** `REHEARSAL = True` keeps only dataset
   rows with `target_date <= 2017-12-31`, with 8 origins and a 4-origin
   calibration window. The harness's own 16 and 12 would reach back to 2009,
   where a company has one or two rows to train on. Everything below then runs
   without touching a calibration or test row, and stops before section 5.
   **The Optuna check** (spec R12) is section 1. It always scores R12's rows
   (up to 2017, 8 origins) in a folder not pinned to a commit, so the full run
   loads the Checkpoint 1 pieces instead of skipping the cells: the registered LightGBM against the same forecaster with
   `OptunaLightGbmLearner`, four targets, h = 1 and h = 4, stored as a piece. It
   shows `holm_verdicts` for h = 1, both MAEs for h = 4, the settings each one
   chose per origin, and the verdict "grid holds" or "grid too small" (A11).
2. **The runs, six at once.** `PARALLEL_EVALUATIONS = 6`, used by
   `joblib.Parallel`; a smaller or larger number changes the time and not the
   results. Each worker evaluates one piece, saves it through `SweepStore` and
   returns it. A worker is another process, so the `Choice` list comes back in
   the piece: a list shared with the notebook would stay empty. One piece per
   variant, target, horizon and protocol, under
   `data/sweeps/nb04/<rehearsal|full>-<commit>/run<n>/` (Review Focus 5). The
   registered models and seasonal naive use both protocols (seasonal naive
   for Protocol B's viable history and the coverage report); the variants use
   `harness.evaluate` only. Registered models run first. A piece holds its evaluations, its
   `Choice` list and its run time. The timing table follows, with the elapsed
   time beside the sum of the pieces.
3. **A7:** a second run of Protocol A for every variant, six at once, and of
   revenue h = 1 under Protocol B for the registered models, compared with
   `assert_frame_equal(check_exact=True)`. The Protocol B repeat runs alone in
   the notebook's process, so it also shows that running in parallel changes
   nothing.
4. **Reports**, one cell each:
   - T1 and T2 with `holm_verdicts` (A4).
   - The registered models against the baseline to beat and against ETS
     (run `run-d1f95425707e453584aaae0c96ce01d0`), per target and horizon, and
     by sector.
   - Every variant's MAE beside its registered model, with p-values marked
     descriptive. The five shuffles appear one by one and as their mean.
   - λ chosen per origin against the training rows, one figure per target.
   - Protocol B: `minimum_viable_history`, and the mean interval width from
     H = 8 to all.
   - Technology revenue at h = 1: coverage per origin from 2024-Q1, beside
     seasonal naive's.
   - SHAP by feature group and sector; S&P 500 by sector.
   - Forecasts more than 10 times a company's range from its last reported
     value, and ElasticNet fits that did not converge.
   - R11's first condition: LightGBM against Ridge and against ElasticNet, and
     "met" or "not met" (A10).
5. **Records, W&B and the trained models.** Append every record under one run
   ID; check that the fingerprint of all earlier records is unchanged (A8); log
   one W&B run per target and protocol, `nb04-tabular-{variable}-{A|B}`; save
   each registered model's final fit under `models/trained/nb04/`. Each run's
   config carries the file's values (`RunConfig` gains
   `models: dict[str, object]`, empty by default, test first), and the run logs a
   `chosen_settings` table: model, horizon, origin, training rows, setting,
   converged (spec R13, A12). Section 4's λ figure (spec R5) reads the same
   choices. The
   provenance cell already refuses an uncommitted `config/models.yaml`.

- [x] **Step 1: Write the cells** while the author does not have the notebook
  open. Keep existing outputs, if any. The ETS comparison and the Technology
  coverage are empty in the rehearsal, whose rows end in 2017; SHAP uses the
  final fit at h = 1.
- [x] **Step 2: Run** `uv run poe check`; expect exit 0.
- [x] **Step 3: Propose the commit** `feat(nb04): add the runs and reports`.

### Checkpoint 1 — the author runs the rehearsal

- [x] Run sections 0 to 4 with `REHEARSAL = True`, revenue and operating income
  only, except the Optuna check, which uses the four targets. It scores origins
  from 2015 to 2017. **Run 2026-12-19 at commit `91218198`; outputs in
  `988e995`.**
- [x] Check: no missing prediction; UNH and UNP are forecast; A7's comparison is
  exact; the timing table gives the full run's estimate. **All met:** the A1/A2
  table is empty; A7 compared 470,880 records exactly, the Protocol B repeat in
  one process; every ElasticNet fit converged; no forecast lies 10 past ranges
  from the last value.
- [x] Record the times here. If the full run exceeds two nights, stop and decide
  together; do not cut variants silently. **Times:** the Optuna check 12 min 46 s;
  run 1, 352 pieces, 1.03 h elapsed for 6.17 h of pieces; run 2's Protocol A,
  312 pieces, 14 min; its Protocol B repeat, 3 pieces in one process, 17 min.
  LightGBM's Protocol B is about 26 min a piece, most of the time. The cell's
  estimate, 4.8 h, ignores that later origins train on 2 to 3 times more rows:
  the full run should take about 10 to 15 h, one night.
- [x] Record the Optuna check's verdict here and in the spec (A11). If the grid is
  too small, widen it once as R12 states: propose the values, change Task 3's
  grid test first, rerun the check's LightGBM piece, and amend the spec.
  **Grid holds** (spec R12): Optuna lower on 1 of 4 targets at h = 1, every p
  1.0 after Holm.
- [x] **Last moment to change the design.** After Checkpoint 2 any change would
  be chosen on the test rows. **No design change.** Two report changes before
  the full run, which change no forecast or record: the progress bar counts
  pieces as they finish; Protocol B's width table adds the median width and the
  count of unbounded intervals. Ridge, revenue, h = 4, gave six unbounded 95 %
  intervals (GE and LLY, 2016-Q2 to Q4, H = 40 and all): ACI raised the level
  after early misses of 16.9 % and 11.9 %, past what the calibration errors
  support, and the harness then returns an unbounded interval by design
  (`conformal.py`). One such interval makes the cell's mean width infinite.

### Task 10: Close the documents before scoring

**Files:**
- Modify: `docs/specs/nb02-evaluation-harness.md` (R3, R8),
  `docs/specs/pre-listing-and-training-rows.md` (R5),
  `docs/CFO_COPILOT_MASTER_PLAN.md` (D8, D26, NB04),
  `docs/notes/validation-set-rationale.md`

- [x] **Step 1: Write the amendments**, dated, each pointing to the NB04 spec
  (2026-12-20). The thesis's two paragraphs are drafted in the validation note;
  `main.tex` changes in Task 11's thesis round, where its bib keys are added:
  - NB02 R3: `seasonality_regime` is used in neither protocol from NB04 on.
  - NB02 R8: Protocol A's scale window stays the full history.
  - Training rows R5: pooled models keep rows with missing features.
  - Master plan: native and bootstrap intervals wait for NB08; CatBoost follows
    the NB04 spec, R11.
  - Validation note: Ridge and ElasticNet choose a penalty, so they tune like
    LightGBM; the paragraph for `main.tex` is corrected.
  - Thesis methodology: one paragraph summarizing spec R13's table, citing its
    sources, with λ called the thesis's own design.
- [x] **Step 2: Propose the commit** `docs(nb04): close the questions left to NB04`.
  It comes before Checkpoint 2, so the history shows the rules preceded the
  scores.

### Checkpoint 2 — the author runs the full run

- [x] Restart the kernel, set `REHEARSAL = False`, run sections 0 to 4.
  **Run at commit `81b7e7e`, finished 2026-12-21.** Times, with 8 workers: run 1,
  688 pieces, 3 h 37 min; run 2's Protocol A 1 h 1 min; its Protocol B repeat
  44 min. Checkpoint 1 expected 10 to 15 h.
- [x] Check A1, A2, A4, A5, A6, A7 and A10, and report the results together.
  **All met.** T1 holds on the four targets, T2 on none, R11's first condition
  is met; A7 compared 1,786,800 records exactly.
- [x] With the author's explicit approval, run section 5: it writes the results
  store and publishes to W&B. **Run ID `run-5a974f3077d44be4b470fc4f7446a8f7`**,
  eight W&B runs, earlier records unchanged (A8). Outputs in `2177876`.
- [x] **Added 2026-12-21: section 6, the charts** (`636a72e`). At the author's
  request it draws the results and SHAP values from the stored pieces, and
  adds the charts to the eight W&B runs. Its code is in
  `src/app/playground/nb04_charts.py` and `WandbTracker.continue_run`. It fits
  and scores nothing new for the records.

**Do not run section 5 or "Run All" again:** it would create duplicate W&B
runs. To redraw the charts, run cell 1 and then section 6. They need
`data/sweeps/nb04/full-81b7e7e2b529`, which git ignores: keep that folder.

### Task 11: Results

**Files:**
- Create: `docs/notes/nb04-results-and-model-comparison.md`
- Modify: the NB04 spec (results of T1, T2 and R11's first condition), this
  plan (status), `docs/plans/thesis-update.md` (a dated round)

- [x] **Step 1: Write the note** in the NB03 note's order: exit criterion,
  comparisons, pros and cons, what can and cannot be claimed.
- [x] **Step 2: Report R11.** **Met, 2026-12-21.** The author decided the
  same day not to run the second condition: CatBoost is not used (spec R11).
  - Not met: CatBoost stays optional; add the sentence for the thesis.
  - Met: propose a separate plan for R11's second condition. It is not started
    here.
- [x] **Step 3: Propose the commit** `docs(nb04): record the results`. Done as `379f85a`.
- [x] **Step 4: Thesis** (`cfo-copilot-thesis`), in its own round and with the
  author's approval: the paragraph "Sin conjunto de validación", and NB04's
  method and results, the Optuna check included. Done as `0badf32` in the thesis
  repository, with the author's terminology in `a7e2254`. Later rounds added
  the cumulative comparison and the restated SEC values
  ([`thesis-update.md`](thesis-update.md)).
- [x] **Step 5: Propose the pull request.** Merge with a merge commit, so the
  commit the records cite stays in `master`. Opened as
  [#23](https://github.com/leonardoheis/CFO_Copilot/pull/23), 2026-12-21.

## Spec coverage

| Spec | Task |
|---|---|
| R1, R2 | 4, 5 |
| R3 | 1, 2 |
| R4 | 3, 4 |
| R5 | 3, 4 |
| R6 | 6, 9 |
| R7 | 1, 2, 4, 5 |
| R8 | 6, 7, 9 |
| R9 | 9, Checkpoint 2 |
| R10 | 7 |
| R11 | 9, 11 |
| R12 | 8, 9, Checkpoint 1 |
