"""Run and verify NB03's corrected model pair on the original evaluation keys."""

import hashlib
from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
from typing import Final

import pandas as pd

from app.data import (
    CODE_LOADED_AT,
    FeatureStore,
    SweepStore,
    data_freeze_id,
    head_commit,
    modules_edited_since,
)
from app.domain import TARGET_VARIABLES, TargetVariable
from app.services.evaluation import (
    Evaluation,
    EvaluationHarness,
    EvaluationSettings,
    ForecastTask,
    RunProvenance,
    evaluate_horizons,
    protocol_a_splits,
)
from app.services.features import default_arm
from app.services.statistical import (
    FitLevels,
    OrderSelection,
    StatisticalForecaster,
    StatisticalModel,
)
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


def _working_source_hash() -> str:
    root = Settings.ROOT_PATH
    digest = hashlib.sha256((root / "uv.lock").read_bytes())
    for source in sorted((root / "src" / "app").rglob("*.py")):
        if source.name.endswith("_nbqa_ipynb.py"):
            continue
        digest.update(source.relative_to(root).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(source.read_bytes()).digest())
    return digest.hexdigest()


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
        self._source_sha = _working_source_hash()

    @property
    def checkpoint_directory(self) -> Path:
        """Directory reserved for these frozen inputs and working source."""
        return (
            Settings.DATA_DIRECTORY
            / "sweeps"
            / "nb03"
            / "corrected-pair"
            / self._provenance.data_freeze
            / self._source_sha[:16]
        )

    def _check_inputs(self) -> None:
        edited = modules_edited_since(CODE_LOADED_AT)
        assert not edited, f"Restart the kernel and rerun cells 0, A and B: {edited}"
        assert _working_source_hash() == self._source_sha, "Working source changed"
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

    def save_verified(self, first: pd.DataFrame, repeat: pd.DataFrame) -> pd.Series:
        """Compare both sweeps exactly and stage one set of draft records.

        Returns:
            The verified record count and draft path.
        """
        self._check_inputs()
        pd.testing.assert_frame_equal(first, repeat, check_exact=True)
        draft = (
            self.checkpoint_directory / f"verified-{self._provenance.run_id}.parquet"
        )
        pending = draft.with_suffix(".pending.parquet")
        # Preserve the distinction between the checkout and its uncommitted code.
        first.rename(columns={"git_commit": "base_git_commit"}).assign(
            source_sha256=self._source_sha
        ).to_parquet(pending, index=False)
        pending.replace(draft)
        return pd.Series({"verified rows": len(first), "local draft": str(draft)})
