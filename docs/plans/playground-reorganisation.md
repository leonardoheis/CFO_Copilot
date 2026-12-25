# Playground reorganisation — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans
> to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for
> tracking.

**Goal:** Give the playground code that several notebooks depend on a home with
tests, and group the rest in one folder.

**Architecture:** Only pure or generic logic moves: one comparison and two
ranking functions to `services/evaluation/`, and a parallel runner to the
existing `SweepStore`. Everything tied to one notebook stays in the playground.
No number, record or chart changes.

**Tech Stack:** pandas, joblib, pytest. No new dependency.

**Spec:** none. The work moves code without changing behaviour; `CLAUDE.md`
asks for a plan only.

**Status:** proposed 2026-12-21. Nothing here blocks the NB04 pull request or
the thesis.

## Why, and why not more

The playground is left out of coverage, CRAP and mutation testing
(`pyproject.toml`, `config/quality-gates.yaml`), so its seven helper modules,
about 2,000 lines, have no tests. That is fine for one notebook's tables and
charts. It is not for code that several notebooks trust.

| Module | Decision | Reason |
|---|---|---|
| `nb03_selective.py`: `against_reference_baseline` | **Move**, Task 1 | NB03 and NB04 both use it |
| `nb04_pieces.py`: the parallel loop in `run_pieces`, and `PieceKey` | **Move**, Task 2 | NB05 to NB07 also score many models, targets and horizons, and must resume |
| `model_comparison.py`: `mean_ranks`, `win_shares` | **Move**, Task 3 | NB08's conclusions rest on them |
| `model_comparison.py`: `COMPARED`, `task_scores` | Keep | The thesis's list of runs, read through the container; services never call `configure_container()` |
| `nb04_pieces.py`: `Piece`, `Bench`, `run_records` | Keep | They know `Choice` and `Variant`, NB04's own types |
| `nb04_reports.py`, `nb04_charts.py`, the rest of `nb03_selective.py` | Keep, group in Task 4 | One notebook each |
| `model_comparison_charts.py`, `restatement_check.py` | Keep, group in Task 4 | Thesis tools, run by hand |

## When

| Task | When | Pull request |
|---|---|---|
| 1, 2 | After the NB04 pull request is merged, before NB05 is implemented | One, small |
| 3 | Before NB08 | With NB08's first task |
| 4 | After NB08 | Its own |

**Task 2 has a gate.** Do it only if NB05's spec evaluates many pieces that must
survive an interruption. If NB05 needs something else, drop the task: a runner
with one user belongs beside that user.

**Gate passed 2026-12-25.** NB05's spec (`docs/specs/nb05-neural-models.md`, R11)
has a full run of about 9 h that must continue after an interruption. Tasks 1
and 2 are next, in one pull request, before NB05 is built.

## Global constraints

- **Saved checkpoints must still open.** The 688 pieces in
  `data/sweeps/nb04/full-81b7e7e2b529/run1` store the import path
  `app.playground.nb04_pieces.Piece`. NB04's section 6 reads them, and
  computing them again takes 3 h 37 min. The same files name these classes,
  which must keep their modules too: `Evaluation`, `IntervalMetricTables`,
  `PointMetricTables`, `DieboldMarianoTest`, `ForecastTask`, `Baseline`,
  `TargetArm`, `TargetVariable`, `Choice` and the setting classes.
- **Never run NB03 or NB04 to test this.** NB04's section 5 would create
  duplicate W&B runs. The author runs notebooks.
- Notebook edits touch import lines only. Outputs stay as they are, and the
  notebook must be closed in the editor.
- `harness_version` stays `nb02-v1.3.0`: nothing that scores a forecast changes.
- `app.data` and `app.services` must not import `tqdm`. It is in the `research`
  group, which the production image does not install.
- Files move with plain `mv`; the author stages and commits.

## Review focus

- A missing checkpoint: `run_pieces` evaluates whatever file it cannot find, so
  a renamed piece would start hours of work without an error. Task 2's check
  refuses to evaluate.
- A model with no score on a task (SARIMAX in 2 of 16): it ranks last and its
  pairs are compared only where both have a score (Task 3).
- Two models that tie, as Naive and SNaive do at h = 4: they share a rank, and
  each gets half a win (Task 3).

---

### Task 1: The comparison with the baseline to beat

**Files:**
- Modify: `src/app/services/evaluation/comparison.py`, `__init__.py`
- Modify: `src/app/playground/nb03_selective.py` (delete the function and
  imports it leaves unused)
- Modify: the import cell of `03_statistical_models.ipynb` and
  `04_ml_models.ipynb`
- Test: `tests/services/evaluation/test_comparison.py`

**Interfaces:**
- Produces: `against_reference_baseline(evaluation: Evaluation) ->
  ErrorComparison`, exported by `app.services.evaluation`. It keeps its name, so
  the notebooks change one import and no call.

- [ ] **Step 1: Write the failing test**

```python
def test_a_model_is_compared_with_the_baseline_its_rows_were_scored_against(
    growth_and_naive: tuple[Evaluation, Evaluation],
) -> None:
    _, naive = growth_and_naive
    scored = naive.scored
    baseline_mae = (scored["baseline_scaled"] - scored["y_scaled"]).abs().mean()

    comparison = against_reference_baseline(naive)

    assert comparison.mae == pytest.approx(naive.metrics.pooled.iloc[0]["mae"])
    assert comparison.against_mae == pytest.approx(baseline_mae)
```

  To see an assertion fail and not an import error, first add the function
  returning `compare_errors(evaluation, evaluation)`.

- [ ] **Step 2: Run it.** `uv run pytest tests/services/evaluation/test_comparison.py --no-cov -q`.
  Expected: FAIL on `against_mae`, 0.079 against 0.012 (checked 2026-12-21).
  The fixture's baseline to beat is seasonal naive with growth, so its other
  evaluation would pass and prove nothing.
- [ ] **Step 3: Move the body** from `nb03_selective.py` unchanged, and delete
  it there.
- [ ] **Step 4: Run it again.** Expected: PASS.
- [ ] **Step 5: Change both notebooks' imports** to `app.services.evaluation`.
  Check with `git diff --stat` that only a few lines changed in each, and that
  every cell's `outputs` equal `HEAD`'s.
- [ ] **Step 6: Run `uv run poe check`, then propose the commit**
  `refactor(evaluation): move the comparison with the baseline to beat`.

### Task 2: A parallel, resumable run in `SweepStore`

**Files:**
- Modify: `src/app/data/sweep_store.py`
- Modify: `src/app/services/evaluation/models.py`, `__init__.py` (`PieceKey`)
- Modify: `src/app/playground/nb04_pieces.py`
- Test: `tests/data/test_sweep_store.py`,
  `tests/services/evaluation/test_models.py`

**Interfaces:**
- Consumes: `SweepStore.load_or_run(piece: str, run: Callable[[], T]) -> T`.
- Produces: `SweepStore.run_all[T](self, runs: Mapping[str, Callable[[], T]],
  *, n_jobs: int) -> Iterator[tuple[str, T]]`. It yields each piece as it
  finishes, in no fixed order, so the caller draws its own progress bar.
- Produces: `PieceKey(model, variable, horizon, protocol)` with `.name`, from
  `app.services.evaluation`. It is not stored in any checkpoint, so it can move.
- Unchanged: `run_pieces(folder, jobs, *, n_jobs) -> Pieces` in
  `nb04_pieces.py`, in the order of `jobs`.

- [ ] **Step 1: Write the failing tests**

```python
def _refuse() -> int:
    msg = "a finished piece ran again"
    raise AssertionError(msg)


@pytest.mark.parametrize("n_jobs", [1, 2])
def test_a_run_resumes_its_finished_pieces(tmp_path: Path, n_jobs: int) -> None:
    store = SweepStore(directory=tmp_path)
    store.load_or_run("ets", partial(int, 1))

    pieces = dict(
        store.run_all({"ets": _refuse, "theta": partial(int, 2)}, n_jobs=n_jobs)
    )

    assert pieces == {"ets": 1, "theta": 2}


def test_a_piece_is_named_after_its_model_target_horizon_and_protocol() -> None:
    key = PieceKey("lightgbm", TargetVariable.REVENUE, 1, "A")

    assert key.name == "lightgbm_revenue_usd_m_h1_A"
```

- [ ] **Step 2: Run them.** Start from a `run_all` that yields nothing.
  Expected: FAIL, `{} == {"ets": 1, "theta": 2}`.
- [ ] **Step 3: Implement `run_all`** with
  `Parallel(n_jobs=n_jobs, return_as="generator_unordered")`, as `run_pieces`
  does today. Keep that function's comment on why it is unordered.
- [ ] **Step 4: Run them again.** Expected: PASS.
- [ ] **Step 5: Make `run_pieces` call `run_all`**, still timing each piece and
  drawing the `tqdm` bar. `Piece` stays defined in this module.
- [ ] **Step 6: Prove NB04's checkpoints still open.** A scratch script, not
  committed: call `run_pieces` on the `run1` folder with one job per
  registered model, target, horizon and protocol, each job raising an error if
  it is evaluated. Expected: 96 pieces, no error, and `run_records` of them
  equal to the stored registered models of
  `run-5a974f3077d44be4b470fc4f7446a8f7` value for value.
- [ ] **Step 7: Run `uv run poe check`, then propose the commit**
  `refactor(data): let SweepStore run pieces in parallel`.

### Task 3: Ranks and win shares, with tests

**Files:**
- Create: `src/app/services/evaluation/ranking.py`
- Modify: `src/app/services/evaluation/__init__.py`,
  `src/app/playground/model_comparison.py`, `model_comparison_charts.py`
- Test: `tests/services/evaluation/test_ranking.py`

**Interfaces:**
- Produces, both exported by `app.services.evaluation`, bodies unchanged:
  `mean_ranks(scores: pd.DataFrame, metric: str) -> pd.Series` and
  `win_shares(scores: pd.DataFrame) -> pd.DataFrame`. `scores` holds one row per
  `variable`, `horizon` and `model`, with the metrics' columns.

- [ ] **Step 1: Write characterization tests.** The code exists and its output
  is published, so these pin it before the move and pass at once.

```python
@pytest.fixture
def scores() -> pd.DataFrame:
    """Three tasks: a tie, a clear order, and one model with no score.

    Returns:
        One row per task and model; MAPE exists only for the first target.
    """
    return pd.DataFrame({
        "variable": ["x"] * 6 + ["y"] * 3,
        "horizon": [1, 1, 1, 2, 2, 2, 1, 1, 1],
        "model": ["a", "b", "c"] * 3,
        "mae": [1, 1, 2, 1, 2, 3, np.nan, 3, 4],
        "mape": [0.1, 0.2, 0.3, 0.1, 0.2, 0.3, np.nan, np.nan, np.nan],
    })


def test_ties_share_a_rank_and_a_missing_score_is_last(scores: pd.DataFrame) -> None:
    ranks = mean_ranks(scores, "mae")

    assert ranks.to_dict() == pytest.approx({"a": 5.5 / 3, "b": 1.5, "c": 8 / 3})


def test_a_task_without_the_metric_does_not_count(scores: pd.DataFrame) -> None:
    ranks = mean_ranks(scores, "mape")

    assert ranks.to_dict() == pytest.approx({"a": 1, "b": 2, "c": 3})


def test_a_tie_is_half_a_win_where_both_models_have_a_score(
    scores: pd.DataFrame,
) -> None:
    shares = win_shares(scores)

    assert shares.loc["a", "b"] == pytest.approx(0.75)
    assert shares.loc["b", "a"] == pytest.approx(0.25)
    assert shares.loc["a", "c"] == pytest.approx(1)
```

  Import them from `app.playground.model_comparison` for this step only.

- [ ] **Step 2: Move both functions** and point the tests, `model_comparison.py`
  and `model_comparison_charts.py` at `app.services.evaluation`.
- [ ] **Step 3: Prove the charts did not change.** Generate both into a scratch
  folder with the command in [`thesis-update.md`](thesis-update.md). Expected:
  the HTML files are byte-identical to the ones generated just before the move.
- [ ] **Step 4: Run `uv run poe check`, then propose the commit**
  `refactor(evaluation): move model ranks and win shares`.

### Task 4: One folder for the helpers that stay

**Files:**
- Create: `src/app/playground/helpers/__init__.py` (empty)
- Move into it: `nb03_selective.py`, `nb04_pieces.py`, `nb04_reports.py`,
  `nb04_charts.py`, `model_comparison.py`, `model_comparison_charts.py`,
  `restatement_check.py`, `templates/`, and any helper NB05 to NB08 added
- Keep: `src/app/playground/nb04_pieces.py`, reduced to the import below
- Modify: the import cells of the notebooks that use them; the commands in
  `docs/plans/thesis-update.md`, section 5.5 of
  `docs/notes/nb04-results-and-model-comparison.md` and the modules' docstrings

- [ ] **Step 1: List every use** with
  `grep -rnE "playground[./](nb0|model_comparison|restatement_check)" src docs`.
  Records of finished work (`nb03-corrected-pair-execution.md`, NB04's plan)
  keep the old names.
- [ ] **Step 2: Move the files and update the imports.** Leave this at the old
  path:

```python
"""Where NB04's saved checkpoints look for ``Piece``; the code is in helpers."""

from app.playground.helpers.nb04_pieces import Piece

__all__ = ["Piece"]
```

- [ ] **Step 3: Prove the checkpoints still open.** Repeat Task 2's Step 6; if
  Task 2 was dropped, write its script now. It must load the pieces in a fresh
  Python process.
- [ ] **Step 4: Prove both commands still run**: the charts, byte-identical as
  in Task 3, and `restatement_check`, with the note's figures.
- [ ] **Step 5: Ask the author to draw NB04's section 6** in a fresh kernel:
  cell 1, then section 6 only. Never "Run All".
- [ ] **Step 6: Run `uv run poe check`, then propose the commit**
  `refactor(playground): group the notebooks' helpers`.

Coverage and the quality gates need no change: `src/app/playground/*` already
covers a subfolder (checked 2026-12-21 with coverage's own matcher).

## Done when

- `uv run poe check` passes, and the moved functions appear in coverage.
- NB04's 96 registered pieces open and equal the stored records.
- Both thesis charts and the restatement figures are unchanged.
- No notebook output changed.
