"""NB04's section 6 charts, drawn from the full run's saved pieces (spec R8)."""

from collections.abc import Mapping
from itertools import product
from pathlib import Path
from typing import Final, NamedTuple, Protocol

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import shap
from matplotlib.figure import Figure

from app.data import FeatureStore
from app.domain import TARGET_VARIABLES, EvaluationProtocol, TargetVariable
from app.playground.nb04_pieces import (
    LIGHTGBM,
    PROTOCOLS,
    REGISTERED,
    PieceKey,
    Pieces,
)
from app.services.evaluation import (
    ForecastTask,
    coverage_reliability_figure,
    error_by_history_figure,
    mae_by_sector_figure,
    metric_tables,
)
from app.services.features import default_arm, feature_groups_by_column
from app.services.tabular import (
    NAIVE_ANCHOR,
    Choice,
    LightGbmLearner,
    LightGbmSetting,
    ModelsConfig,
    contributions,
    model_features,
)
from app.services.tracking import WandbTracker

GROUP_NAMES: Final = {
    NAIVE_ANCHOR: "naive anchor",
    "L": "past growth",
    "X": "macro",
    "R": "rolling growth",
    "S": "sector",
    "M": "margins",
    "C": "target quarter",
    "XD": "real rate",
    "F": "flags",
}

# The full run's W&B runs, one per target and protocol (section 5).
WANDB_RUNS: Final[dict[tuple[TargetVariable, EvaluationProtocol], str]] = {
    (TargetVariable.REVENUE, "A"): "oarn2qyt",
    (TargetVariable.REVENUE, "B"): "6am4bpsn",
    (TargetVariable.OPERATING_INCOME, "A"): "envhdapg",
    (TargetVariable.OPERATING_INCOME, "B"): "a9smdt6c",
    (TargetVariable.EBITDA, "A"): "0zekvjg7",
    (TargetVariable.EBITDA, "B"): "63xlo0ph",
    (TargetVariable.FREE_CASH_FLOW, "A"): "y5pjtmy9",
    (TargetVariable.FREE_CASH_FLOW, "B"): "o0xzlcpm",
}


class TargetFigure(Protocol):
    def __call__(self, table: pd.DataFrame, /, *, title: str) -> Figure: ...


class ExplainedFit(NamedTuple):
    rows: pd.DataFrame
    shap_values: pd.DataFrame


def registered_tables(folder: Path) -> dict[str, pd.DataFrame]:
    """The registered models' metric tables, from a finished run's pieces.

    Returns:
        The tables by name, for both protocols and every target and horizon.
    """
    keys = [
        PieceKey(variant.name, variable, horizon, protocol)
        for variant, variable, horizon, protocol in product(
            REGISTERED, TARGET_VARIABLES, (1, 2, 3, 4), PROTOCOLS
        )
    ]
    # Loaded directly: a missing piece must fail here, not run for an hour.
    pieces: Pieces = {key: joblib.load(folder / f"{key.name}.joblib") for key in keys}
    return metric_tables(
        (key.model, evaluation)
        for key, piece in pieces.items()
        for evaluation in piece.evaluations
    )


def draw_each_target(
    draw: TargetFigure, table: pd.DataFrame, protocol: EvaluationProtocol
) -> None:
    """Show one figure per target, from its rows of a metric table."""
    of_protocol = table[table["protocol"].eq(protocol)]
    for variable in TARGET_VARIABLES:
        draw(
            of_protocol[of_protocol["variable"].eq(variable.value)],
            title=f"{variable.value}, Protocol {protocol}",
        )
    plt.show()


def _explain_final_fit(
    variable: TargetVariable,
    dataset: pd.DataFrame,
    *,
    panels: Mapping[str, pd.DataFrame],
    config: ModelsConfig,
) -> ExplainedFit:
    task = ForecastTask(variable=variable, arm=default_arm(variable), horizon=1)
    rows = LIGHTGBM.rows(dataset, panels=panels, task=task)
    training = rows[rows["y"].notna()]
    choices: list[Choice] = []
    LIGHTGBM.forecaster(config, choices=choices).fit(training)
    setting = choices[-1].setting
    assert isinstance(setting, LightGbmSetting)
    fitted = LightGbmLearner(model_features(), config.lightgbm).fit(training, setting)
    values = contributions(fitted, training)[list(model_features())]
    return ExplainedFit(rows=training, shap_values=values)


def explain_final_fits(
    store: FeatureStore, *, panels: Mapping[str, pd.DataFrame], config: ModelsConfig
) -> dict[TargetVariable, ExplainedFit]:
    """Fit LightGBM at h = 1 on every reported quarter, as section 4 does.

    Returns:
        Each target's training rows, and every feature's SHAP value in them.
    """
    return {
        variable: _explain_final_fit(
            variable, store.read(variable.value, 1), panels=panels, config=config
        )
        for variable in TARGET_VARIABLES
    }


def _unit(variable: TargetVariable) -> str:
    return (
        "log points x 100"
        if variable is TargetVariable.REVENUE
        else "% of trailing revenue"
    )


def shap_by_feature_figure(variable: TargetVariable, explained: ExplainedFit) -> Figure:
    """The shap library's beeswarm and bar plots, side by side.

    Returns:
        The figure.
    """
    values = explained.shap_values
    explanation = shap.Explanation(
        values=values.to_numpy() * 100,
        # The sector has no order to colour its dots by.
        data=explained
        .rows[values.columns]
        .assign(sector=np.nan)
        .to_numpy(dtype=float, na_value=np.nan),
        feature_names=list(values.columns),
    )
    figure, (dots, bars) = plt.subplots(1, 2, figsize=(16, 7), width_ratios=(3, 2))
    shap.plots.beeswarm(
        explanation,
        max_display=15,
        ax=dots,
        plot_size=None,
        group_remaining_features=False,
        show=False,
    )
    unit = _unit(variable)
    dots.set(title="Each dot: one company-quarter", xlabel=f"SHAP value ({unit})")
    shap.plots.bar(explanation, max_display=16, ax=bars, show=False)
    bars.set(title="Mean size of the effect", xlabel=f"mean |SHAP value| ({unit})")
    figure.suptitle(f"{variable.value}, LightGBM's final fit, h = 1")
    figure.tight_layout()
    return figure


def shap_by_group_figure(variable: TargetVariable, explained: ExplainedFit) -> Figure:
    """R8: SHAP values summed per feature group, then mean size by sector.

    Returns:
        The figure.
    """
    group_of_feature = feature_groups_by_column()
    group_names = [
        GROUP_NAMES[str(group_of_feature.get(feature, NAIVE_ANCHOR))]
        for feature in explained.shap_values.columns
    ]
    by_group = explained.shap_values.T.groupby(group_names).sum().T
    sectors = explained.rows["sector"].astype(str).to_numpy()
    by_sector = by_group.abs().groupby(sectors).mean()[list(GROUP_NAMES.values())]
    figure, axis = plt.subplots(figsize=(10, 5))
    sns.heatmap(
        by_sector * 100, annot=True, fmt=".2f", cmap="Blues", cbar=False, ax=axis
    )
    axis.set_title(
        f"{variable.value}, LightGBM's final fit, h = 1\n"
        f"mean |SHAP value| ({_unit(variable)})"
    )
    axis.tick_params(axis="x", rotation=30)
    figure.tight_layout()
    return figure


def add_charts_to_wandb(
    tracker: WandbTracker,
    charted: Mapping[str, pd.DataFrame],
    explained_fits: Mapping[TargetVariable, ExplainedFit],
) -> None:
    """Add section 6's charts to the full run's W&B runs; start no new run."""
    for variable, protocol in product(TARGET_VARIABLES, PROTOCOLS):
        title = f"{variable.value}, Protocol {protocol}"
        of_run = {
            name: table[
                table["variable"].eq(variable.value) & table["protocol"].eq(protocol)
            ]
            for name, table in charted.items()
        }
        charts = {
            "coverage_reliability": coverage_reliability_figure(
                of_run["interval_pooled"], title=title
            )
        }
        if protocol == "A":
            explained = explained_fits[variable]
            charts |= {
                "mae_by_sector": mae_by_sector_figure(
                    of_run["point_by_sector"], title=title
                ),
                "shap_by_feature": shap_by_feature_figure(variable, explained),
                "shap_by_group": shap_by_group_figure(variable, explained),
            }
        else:
            charts["error_by_history"] = error_by_history_figure(
                of_run["point_pooled"], title=title
            )
        with tracker.continue_run(WANDB_RUNS[variable, protocol]) as run:
            for name, figure in charts.items():
                run.log_figure(name, figure)
        plt.close("all")
