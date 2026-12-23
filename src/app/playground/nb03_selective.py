"""Run and verify NB03's corrected model pair on the original evaluation keys."""

import math
from collections.abc import Callable, Mapping
from functools import partial
from itertools import product
from pathlib import Path
from typing import Final, NamedTuple

import joblib
import matplotlib.pyplot as plt
import pandas as pd

from app.data import (
    CODE_LOADED_AT,
    FeatureStore,
    ModelStore,
    ResultsStore,
    SweepStore,
    data_freeze_id,
    head_commit,
    modules_edited_since,
    uncommitted_source,
)
from app.domain import TARGET_VARIABLES, EvaluationProtocol, TargetVariable
from app.services.evaluation import (
    Baseline,
    ErrorComparison,
    Evaluation,
    EvaluationHarness,
    EvaluationSettings,
    ForecastTask,
    RunProvenance,
    compare_errors,
    evaluate_horizons,
    log_evaluation_run,
    protocol_a_splits,
)
from app.services.features import default_arm
from app.services.statistical import (
    FitLevels,
    OrderSelection,
    StatisticalForecaster,
    StatisticalModel,
)
from app.services.tracking import RunConfig, WandbTracker, run_name
from app.settings import Settings

MODELS: Final = (
    StatisticalModel.SARIMAX_UNIVARIATE_ORDER,
    StatisticalModel.ARIMA_FROZEN_ORDER,
)
HORIZONS: Final = (1, 2, 3, 4)
_KEYS: Final = [
    "model",
    "variable",
    "arm",
    "protocol",
    "history",
    "ticker",
    "origin_date",
    "target_date",
    "horizon",
    "level",
]
_ORIGINAL_NB03: Final = "run-d1f95425707e453584aaae0c96ce01d0"
_EXPECTED_ROWS: Final = 550_656
_CORRECTED_PAIR_RUN: Final = "run-5f15862118424c99b7cf0d52e292e6ca"
_CORRECTED_PAIR_COMMIT: Final = "ec02062680be"
_CORRECTED_FITS: Final = "nb03-corrected"
_RECORD_VALUES: Final = [
    "y_scaled",
    "y_level",
    "y_hat_scaled",
    "y_hat_level",
    "lower_scaled",
    "upper_scaled",
]

type Pieces = Mapping[
    tuple[StatisticalModel | Baseline, TargetVariable], tuple[list[Evaluation], float]
]


def pinned_pieces(
    pieces: Pieces,
    stored: pd.DataFrame,
    provenance: RunProvenance,
    data_freeze: str,
) -> dict[
    tuple[StatisticalModel | Baseline, TargetVariable], tuple[list[Evaluation], float]
]:
    """Swap in the corrected N8 pair; every piece must rebuild its stored records.

    Returns:
        NB03's full-run pieces with the pair from its corrected run.
    """
    sweep = (
        Settings.DATA_DIRECTORY
        / "sweeps"
        / "nb03"
        / "corrected-pair"
        / data_freeze
        / _CORRECTED_PAIR_COMMIT
        / "sweep-1"
    )
    pinned = dict(pieces) | {
        (model, variable): (
            joblib.load(sweep / f"{model.value}_{variable.value}.joblib"),
            math.nan,
        )
        for model in MODELS
        for variable in TARGET_VARIABLES
    }
    for (model, variable), (evaluations, _) in pinned.items():
        if model == Baseline.SEASONAL_NAIVE:
            # NB02's model, whose records predate run IDs.
            source = stored["run_id"].isna()
        elif model in MODELS:
            source = stored["run_id"].eq(_CORRECTED_PAIR_RUN)
        else:
            source = stored["run_id"].eq(_ORIGINAL_NB03)
        expected = stored[
            source
            & stored["model"].eq(model.value)
            & stored["variable"].eq(variable.value)
        ]
        rebuilt = pd.concat(
            [
                evaluation.records(model=model.value, provenance=provenance)
                for evaluation in evaluations
            ],
            ignore_index=True,
        )
        columns = [*_KEYS, *_RECORD_VALUES]
        pd.testing.assert_frame_equal(
            rebuilt[columns].sort_values(_KEYS, ignore_index=True),
            expected[columns].sort_values(_KEYS, ignore_index=True),
            check_dtype=False,
            check_categorical=False,
            check_exact=True,
            obj=f"{model.value}, {variable.value}",
        )
    return pinned


class CorrectedReport(NamedTuple):
    """NB03's tables rebuilt with the corrected N8 pair (plan step 5)."""

    tables: Mapping[str, pd.DataFrame]
    exit_table: pd.DataFrame
    viable_history: pd.DataFrame
    # R8: revenue against its baseline to beat, seasonal naive with growth.
    revenue_growth: pd.DataFrame


def _stored_harness_label() -> str:
    """Name the harness behind each part of the corrected report, from stored runs.

    Returns:
        The N8 pair's, the other NB03 models' and the baselines' harness versions.
    """
    stored = (
        pd
        .read_parquet(
            Settings.DATA_DIRECTORY / "results", columns=["run_id", "harness_version"]
        )
        .astype({"run_id": object})
        .drop_duplicates()
    )
    assert not stored["run_id"].duplicated().any(), "A run mixes harness versions"
    harness = stored.set_index("run_id")["harness_version"]
    return (
        f"{harness[_CORRECTED_PAIR_RUN]} (N8 pair); "
        f"{harness[_ORIGINAL_NB03]} (other NB03 models); "
        # NB02's baseline records predate run IDs.
        f"{harness[harness.index.isna()].iloc[0]} (baselines)"
    )


def log_corrected_runs(
    tracker: WandbTracker,
    report: CorrectedReport,
    records: pd.DataFrame,
    models: ModelStore,
) -> None:
    """Log the corrected report as new W&B runs beside NB03's original runs."""
    harness_label = _stored_harness_label()
    protocols: tuple[EvaluationProtocol, ...] = ("A", "B")
    for variable, protocol in product(TARGET_VARIABLES, protocols):
        of_run = records["variable"].eq(variable) & records["protocol"].eq(protocol)
        with tracker.start_run(
            run_name(
                notebook="nb03",
                model="statistical-corrected",
                variable=variable.value,
                protocol=protocol,
            ),
            RunConfig(
                panel_size=records["ticker"].nunique(),
                n_rows=int(of_run.sum()),
                target_variable=variable.value,
                target_transform=default_arm(variable).value,
                protocol=protocol,
                harness_version=harness_label,
            ),
            job_type="evaluation",
        ) as run:
            log_evaluation_run(run, report.tables, variable=variable, protocol=protocol)
            if protocol == "B":
                run.log_table(
                    "minimum_viable_history",
                    report.viable_history[
                        report.viable_history["variable"].eq(variable)
                    ],
                )
            else:
                exit_rows = report.exit_table["variable"].eq(variable)
                run.log_table("exit", report.exit_table[exit_rows])
                if variable is TargetVariable.REVENUE:
                    run.log_table("against_baseline_to_beat", report.revenue_growth)
                for model, horizon in product(MODELS, HORIZONS):
                    path = models.path_for(
                        notebook=_CORRECTED_FITS,
                        family=model.value,
                        variable=variable,
                        horizon=horizon,
                    )
                    run.log_model(f"{path.stem}_corrected", path)
        plt.close("all")


def against_reference_baseline(evaluation: Evaluation) -> ErrorComparison:
    """Compare a model with the reference the harness scored each row against.

    Returns:
        The model's errors against its baseline to beat, on the same rows.
    """
    reference = evaluation.scored.assign(
        y_hat_scaled=evaluation.scored["baseline_scaled"]
    )
    return compare_errors(evaluation, evaluation._replace(scored=reference))


def _forecaster_factory(
    model: StatisticalModel,
    *,
    panels: Mapping[str, pd.DataFrame],
    orders: OrderSelection,
) -> Callable[[ForecastTask], StatisticalForecaster]:
    fits: FitLevels = {}
    return lambda task: StatisticalForecaster(
        model, panels=panels, task=task, orders=orders, fits=fits
    )


class CorrectedPair:
    """Evaluate R1 and R2 together while preserving the historical NB03 run."""

    def __init__(
        self,
        *,
        freeze: Path,
        panels: dict[str, pd.DataFrame],
        features: FeatureStore,
        harness: EvaluationHarness,
        settings: EvaluationSettings,
    ) -> None:
        self._freeze = freeze
        self._panels = panels
        self._features = features
        self._harness = harness
        self._settings = settings
        self._provenance = RunProvenance(
            harness_version=settings.harness_version,
            data_freeze=data_freeze_id(freeze),
            git_commit=head_commit(Settings.ROOT_PATH),
        )

    @property
    def checkpoint_directory(self) -> Path:
        """Directory reserved for these frozen inputs and this commit."""
        return (
            Settings.DATA_DIRECTORY
            / "sweeps"
            / "nb03"
            / "corrected-pair"
            / self._provenance.data_freeze
            / self._provenance.git_commit[:12]
        )

    def _check_inputs(self) -> None:
        edited = modules_edited_since(CODE_LOADED_AT)
        assert not edited, f"Restart the kernel and rerun cells 0, A and B: {edited}"
        # Records cite their commit, so the code they ran must be that commit.
        uncommitted = uncommitted_source(Settings.ROOT_PATH)
        assert not uncommitted, f"Commit the source first: {uncommitted}"
        assert head_commit(Settings.ROOT_PATH) == self._provenance.git_commit, (
            "HEAD moved; restart the kernel and rerun cells 0 and A"
        )
        assert data_freeze_id(self._freeze) == self._provenance.data_freeze, (
            "Frozen inputs changed"
        )

    def _original_keys(self) -> pd.DataFrame:
        original = pd.read_parquet(
            Settings.DATA_DIRECTORY / "results" / f"run_id={_ORIGINAL_NB03}",
            columns=[*_KEYS, "data_freeze"],
            filters=[("model", "in", [model.value for model in MODELS])],
        ).astype({"model": str})
        assert len(original) == _EXPECTED_ROWS, "Unexpected original NB03 row count"
        assert not original.duplicated(_KEYS).any(), "Duplicate original forecast keys"
        assert original["data_freeze"].eq(self._provenance.data_freeze).all(), (
            "Step 0 loaded a different freeze from the original NB03 run"
        )
        return original[_KEYS].sort_values(_KEYS, ignore_index=True)

    def preflight(self) -> pd.Series:
        """Validate the frozen inputs and show what the rerun will evaluate.

        Returns:
            The pair, expected record count, and local checkpoint directory.
        """
        self._check_inputs()
        self._original_keys()
        return pd.Series({
            "models": ", ".join(model.value for model in MODELS),
            "expected rows": _EXPECTED_ROWS,
            "checkpoint folder": str(self.checkpoint_directory),
        })

    def _orders(
        self, longest: pd.DataFrame, panels: dict[str, pd.DataFrame]
    ) -> OrderSelection:
        window = self._settings.n_origins + self._settings.calibration_window
        first = protocol_a_splits(longest, window + max(HORIZONS) - 1)[0].origin
        return OrderSelection(panels, selection_origin=first)

    def _evaluate(
        self,
        forecaster_for: Callable[[ForecastTask], StatisticalForecaster],
        datasets: dict[int, pd.DataFrame],
        panels: dict[str, pd.DataFrame],
        task: ForecastTask,
    ) -> list[Evaluation]:
        steps = evaluate_horizons(
            self._harness, forecaster_for, datasets, panels=panels, task=task
        )
        return [evaluation for step in steps for evaluation in step]

    def smoke_test(self) -> pd.Series:
        """Exercise both protocols and final fits on three companies at revenue h=1.

        Returns:
            The outcome for each of the two corrected models.
        """
        self._check_inputs()
        sectors = pd.Series({
            ticker: panel["sector"].iloc[0] for ticker, panel in self._panels.items()
        })
        companies = sectors[sectors.eq(sectors.mode()[0])].index[:3]
        panels = {ticker: self._panels[ticker] for ticker in companies}
        variable = TargetVariable.REVENUE
        longest = self._features.read(variable.value, max(HORIZONS))
        dataset = self._features.read(variable.value, 1)
        datasets = {1: dataset[dataset["ticker"].isin(panels)]}
        orders = self._orders(longest, panels)
        task = ForecastTask(variable=variable, arm=default_arm(variable), horizon=1)
        results: dict[str, str] = {}
        for model in MODELS:
            forecaster_for = _forecaster_factory(model, panels=panels, orders=orders)
            evaluations = self._evaluate(forecaster_for, datasets, panels, task)
            assert {evaluation.protocol for evaluation in evaluations} == {"A", "B"}
            assert all(
                evaluation.scored["y_hat_scaled"].notna().any()
                for evaluation in evaluations
            )
            assert forecaster_for(task).final_fits(), (
                f"{model.value} produced no final fits"
            )
            results[model.value] = "Passed"
        return pd.Series(results, name="Smoke test")

    def sweep(self, number: int, *, report: Callable[[str], None]) -> pd.DataFrame:
        """Fit the corrected pair or resume its completed pieces.

        Returns:
            Records ordered by the original NB03 evaluation keys.
        """
        self._check_inputs()
        original_keys = self._original_keys()
        store = SweepStore(directory=self.checkpoint_directory / f"sweep-{number}")
        parts: list[pd.DataFrame] = []
        for variable in TARGET_VARIABLES:
            datasets = {
                horizon: self._features.read(variable.value, horizon)
                for horizon in HORIZONS
            }
            orders = self._orders(datasets[max(HORIZONS)], self._panels)
            task = ForecastTask(variable=variable, arm=default_arm(variable), horizon=1)
            for model in MODELS:
                piece = f"{model.value}_{variable.value}"
                report(f"Sweep {number}: {piece}")
                forecaster_for = _forecaster_factory(
                    model, panels=self._panels, orders=orders
                )
                evaluations = store.load_or_run(
                    piece,
                    partial(
                        self._evaluate, forecaster_for, datasets, self._panels, task
                    ),
                )
                parts.extend(
                    evaluation.records(model=model.value, provenance=self._provenance)
                    for evaluation in evaluations
                )
        records: pd.DataFrame = pd.concat(parts, ignore_index=True).sort_values(
            _KEYS, ignore_index=True
        )
        pd.testing.assert_frame_equal(
            records[_KEYS], original_keys, check_dtype=False, check_exact=True
        )
        return records

    def save(
        self, records: pd.DataFrame, *, results: ResultsStore, models: ModelStore
    ) -> pd.Series:
        """Save the pair's final fits, then store its records as one run (plan step 4).

        Returns:
            The run ID, commit, harness, stored record count and fit count.
        """
        self.preflight()
        fits = []
        for variable in TARGET_VARIABLES:
            longest = self._features.read(variable.value, max(HORIZONS))
            orders = self._orders(longest, self._panels)
            for model, horizon in product(MODELS, HORIZONS):
                task = ForecastTask(
                    variable=variable, arm=default_arm(variable), horizon=horizon
                )
                fits.append(
                    models.save(
                        StatisticalForecaster(
                            model, panels=self._panels, task=task, orders=orders
                        ).final_fits(),
                        notebook=_CORRECTED_FITS,
                        family=model.value,
                        variable=variable,
                        horizon=horizon,
                    )
                )
        # Last: the store refuses a run ID it already holds, so a failed save can rerun.
        results.append(records)
        run_id = records["run_id"].iloc[0]
        stored = results.read(run_id=run_id)
        assert len(stored) == len(records), "Stored record count differs"
        return pd.Series({
            "run ID": run_id,
            "git commit": records["git_commit"].iloc[0],
            "harness": records["harness_version"].iloc[0],
            "stored records": len(stored),
            "final fits": len(fits),
        })
