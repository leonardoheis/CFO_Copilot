from collections.abc import Mapping
from typing import Final

import numpy as np
import pandas as pd

from app.domain import TargetVariable
from app.services.evaluation import Baseline, BaselineForecaster, ForecastTask
from app.services.features import (
    FeatureGroup,
    TargetTransformer,
    feature_groups_by_column,
)

NAIVE_ANCHOR: Final = "naive_anchor"
KEYS: Final = ["ticker", "origin_date"]
MACRO_FEATURES: Final = [
    column
    for column, group in feature_groups_by_column().items()
    if group in {FeatureGroup.MACRO, FeatureGroup.MACRO_DERIVED}
]


def _arm_target(panels: Mapping[str, pd.DataFrame], task: ForecastTask) -> pd.Series:
    transformer = TargetTransformer(arm=task.arm, horizon=task.horizon)
    return pd.concat([
        pd.Series(
            transformer.make(
                panel[task.variable], revenue=panel[TargetVariable.REVENUE]
            ).to_numpy(),
            index=pd.MultiIndex.from_arrays([panel["ticker"], panel["date"]]),
        )
        for panel in panels.values()
    ])


def task_rows(
    dataset: pd.DataFrame, *, panels: Mapping[str, pd.DataFrame], task: ForecastTask
) -> pd.DataFrame:
    """A frozen feature dataset as NB04's models see it, for one task (spec R3).

    Returns:
        ``dataset`` without the regime, with naive's forecast as a feature and
        ``y`` in the task's arm, known only where the stored target is.
    """
    naive = BaselineForecaster(Baseline.NAIVE, panels=panels, task=task)
    target = _arm_target(panels, task).reindex(pd.MultiIndex.from_frame(dataset[KEYS]))
    # An arm defined on more rows than the default would not compare with it.
    target_is_stored = dataset["y"].notna()
    return dataset.drop(columns="seasonality_regime").assign(
        y=pd.Series(target.to_numpy(), index=dataset.index).where(target_is_stored),
        **{NAIVE_ANCHOR: naive.predict(dataset)["y_hat"]},
    )


def with_shuffled_macro(rows: pd.DataFrame, *, seed: int) -> pd.DataFrame:
    """Give every quarter another quarter's macro values, alike for all companies.

    Returns:
        ``rows`` with only the macro features changed.
    """
    by_quarter = (
        rows
        .drop_duplicates("origin_date")
        .set_index("origin_date")[MACRO_FEATURES]
        .sort_index()
    )
    order = np.random.default_rng(seed).permutation(len(by_quarter))
    shuffled = by_quarter.iloc[order].set_axis(by_quarter.index)
    return rows.assign(**{
        column: rows["origin_date"].map(shuffled[column]) for column in MACRO_FEATURES
    })
