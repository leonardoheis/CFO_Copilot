"""The thesis's cumulative comparison: every notebook's models on the same tasks.

A task is one target and horizon. Each notebook adds its models to ``COMPARED``;
``model_comparison_charts`` draws the result.
"""

from collections.abc import Sequence
from functools import partial
from itertools import product
from typing import Final, NamedTuple

import numpy as np
import pandas as pd

from app.domain import TARGET_VARIABLES
from app.injections import configure_container
from app.services.evaluation import (
    Baseline,
    BaselineForecaster,
    EvaluationHarness,
    EvaluationSettings,
    ForecastTask,
    point_metrics,
)
from app.services.features import default_arm
from app.settings import Settings

FREEZE: Final = Settings.DATA_DIRECTORY / "backups" / "thesis_2026-10-30"
HORIZONS: Final = (1, 2, 3, 4)
FULL_HISTORY: Final = "all"
KEYS: Final = ["variable", "horizon", "ticker", "origin_date"]
FORECAST_KEYS: Final = ["model", "protocol", "history", *KEYS]
POINT_VALUES: Final = ["y_scaled", "y_hat_scaled", "y_level", "y_hat_level"]
TASK: Final = ["variable", "horizon"]
# NB02's records were stored before runs had an ID.
NB02_RUN: Final = "before run IDs"
NB03_RUN: Final = "run-d1f95425707e453584aaae0c96ce01d0"
NB03_CONTROLS_RUN: Final = "run-5f15862118424c99b7cf0d52e292e6ca"
NB04_RUN: Final = "run-5a974f3077d44be4b470fc4f7446a8f7"
NB05_RUN: Final = "run-8f0f8b139ae549a8b15cc4805229e570"


class ComparedModel(NamedTuple):
    """One model's label and the run that holds its records."""

    name: str
    label: str
    short: str
    notebook: str
    run_id: str
    # Both protocols, summed over the run's checkpoints. NB02 was not timed by model;
    # the LSTM's 720 min used a GPU and 10 rounds in Protocol B, not a CPU and 60.
    minutes: float = np.nan


COMPARED: Final = (
    ComparedModel("naive", "Naive", "N", "NB02", NB02_RUN),
    ComparedModel("seasonal_naive", "SNaive", "SN", "NB02", NB02_RUN),
    ComparedModel("seasonal_naive_growth", "SNaive-G", "SN-G", "NB02", NB02_RUN),
    ComparedModel("drift", "Drift", "Drift", "NB02", NB02_RUN),
    ComparedModel("ets", "ETS", "ETS", "NB03", NB03_RUN, 12.49),
    ComparedModel("theta", "Theta", "Theta", "NB03", NB03_RUN, 8.31),
    ComparedModel("autoarima", "AutoARIMA", "Auto", "NB03", NB03_RUN, 80.16),
    ComparedModel("sarimax", "SARIMAX registrado", "SX-R", "NB03", NB03_RUN, 52.48),
    ComparedModel(
        "arima_frozen_order",
        "ARIMA congelado",
        "ARIMA",
        "NB03",
        NB03_CONTROLS_RUN,
        22.52,
    ),
    ComparedModel(
        "sarimax_univariate_order",
        "SARIMAX univariado",
        "SX-U",
        "NB03",
        NB03_CONTROLS_RUN,
        44.43,
    ),
    ComparedModel("lightgbm", "LightGBM", "LGBM", "NB04", NB04_RUN, 977.76),
    ComparedModel("ridge", "Ridge", "Ridge", "NB04", NB04_RUN, 65.03),
    ComparedModel("elasticnet", "ElasticNet", "ENet", "NB04", NB04_RUN, 76.53),
    ComparedModel("lstm", "LSTM", "LSTM", "NB05", NB05_RUN),
)


def _mase_scales() -> pd.DataFrame:
    """MASE's denominator, which the stored records leave out.

    Returns:
        ``KEYS`` and ``mase_scale``, from Protocol A of seasonal naive.
    """
    container = configure_container()
    panels = container.panel_store(directory=FREEZE / "processed").load_consolidated()
    features = container.feature_store(directory=FREEZE / "features")
    harness = EvaluationHarness(EvaluationSettings())
    scales = []
    for variable, horizon in product(TARGET_VARIABLES, HORIZONS):
        task = ForecastTask(
            variable=variable, arm=default_arm(variable), horizon=horizon
        )
        scored = harness.evaluate(
            BaselineForecaster(Baseline.SEASONAL_NAIVE, panels=panels, task=task),
            features.read(variable.value, horizon),
            panels=panels,
            task=task,
        ).scored
        scales.append(scored.assign(variable=variable.value, horizon=horizon))
    return pd.concat(scales)[[*KEYS, "mase_scale"]]


def _selected_forecasts(
    records: pd.DataFrame, models: Sequence[ComparedModel]
) -> pd.DataFrame:
    runs = {model.name: model.run_id for model in models}
    if not runs or len(runs) != len(models):
        message = "Select at least one model and exactly one run per model"
        raise ValueError(message)
    selected = records["run_id"].fillna(NB02_RUN).eq(records["model"].map(runs))
    scored = records.loc[selected, [*FORECAST_KEYS, *POINT_VALUES]].copy()
    missing = runs.keys() - set(scored["model"].unique())
    if missing:
        message = f"Missing forecasts in selected runs for {sorted(missing)}"
        raise ValueError(message)
    scored["origin_date"] = pd.to_datetime(scored["origin_date"])
    history = scored["history"].astype("Int64").fillna(0)
    scored["history"] = history.astype(str).replace("0", FULL_HISTORY)
    # Each interval repeats the same point values, even when level grids differ.
    scored = scored.drop_duplicates()
    if scored.duplicated(FORECAST_KEYS).any():
        message = "Conflicting point values for the same forecast across intervals"
        raise ValueError(message)
    return scored


def task_scores(models: Sequence[ComparedModel] = COMPARED) -> pd.DataFrame:
    """Every model's metrics on every task, protocol and history.

    Returns:
        One row per combination, with ``point_metrics``' columns.
    """
    scored = _selected_forecasts(configure_container().results_store().read(), models)
    scored = scored.merge(_mase_scales(), on=KEYS, how="left", validate="many_to_one")
    score = partial(point_metrics, by=["model", "protocol", "history", "horizon"])
    by_variable = dict(tuple(scored.groupby("variable")))
    return pd.concat(
        [
            score(
                by_variable[variable.value].assign(baseline_scaled=np.nan),
                variable=variable,
            ).assign(variable=variable.value)
            for variable in TARGET_VARIABLES
            if variable.value in by_variable
        ],
        ignore_index=True,
    )


def mean_ranks(scores: pd.DataFrame, metric: str) -> pd.Series:
    """Each model's rank averaged over the tasks that have ``metric``.

    Returns:
        The mean rank per model; ties share a rank and missing scores go last.
    """
    by_task = scores.pivot_table(
        index=TASK, columns="model", values=metric, dropna=False, observed=True
    ).dropna(how="all")
    return by_task.rank(axis=1, na_option="bottom").mean()


def win_shares(scores: pd.DataFrame) -> pd.DataFrame:
    """Share of tasks where the row's MAE is below the column's; a tie is half.

    Returns:
        A square table; a pair is compared where both have an MAE.
    """
    by_task = scores.pivot_table(
        index=TASK, columns="model", values="mae", dropna=False
    )
    return pd.DataFrame({
        rival: by_task
        .lt(by_task[rival], axis=0)
        .add(by_task.eq(by_task[rival], axis=0) / 2)
        .sum()
        / by_task.notna().mul(by_task[rival].notna(), axis=0).sum()
        for rival in by_task
    })
