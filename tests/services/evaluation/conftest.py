from typing import Self, override

import pandas as pd
import pytest

from app.domain import Forecaster, TargetVariable
from app.services.evaluation import EvaluationHarness, EvaluationSettings, ForecastTask
from app.services.features import TargetArm, TargetTransformer

REVENUE = TargetVariable.REVENUE
TASK = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
N_ORIGINS = 4
CALIBRATION_WINDOW = 10
KEYS = ["ticker", "origin_date"]
# Two companies give 20 errors per calibration window: enough for a finite
# quantile at these levels, not at 0.95.
LEVELS = (0.5, 0.8)
QUARTERS = pd.date_range("2020-03-31", periods=20, freq="QE")


class SpyForecaster(Forecaster):
    """Predicts zero change and remembers the columns it was shown."""

    def __init__(self) -> None:
        self.columns_seen: set[str] = set()

    @override
    def fit(self, _train: pd.DataFrame, /) -> Self:
        return self

    @override
    def predict(
        self, test: pd.DataFrame, /, *, history: int | None = None
    ) -> pd.DataFrame:
        self.columns_seen |= set(test.columns)
        return pd.DataFrame({"y_hat": 0.0}, index=test.index)


def harness_features(
    panels: dict[str, pd.DataFrame], task: ForecastTask = TASK
) -> pd.DataFrame:
    """Build the feature dataset of ``task`` from each company's panel.

    Returns:
        One row per company and quarter: keys, a growth feature and the target.
    """
    transformer = TargetTransformer(arm=task.arm, horizon=task.horizon)
    return pd.concat(
        [
            pd.DataFrame({
                "ticker": panel["ticker"],
                "origin_date": panel["date"],
                "target_date": panel["date"] + pd.offsets.QuarterEnd(task.horizon),
                "growth_yoy_lag1": panel[REVENUE].pct_change(4),
                "target_level": panel[task.variable].shift(-task.horizon),
                "y": transformer.make(panel[task.variable], revenue=panel[REVENUE]),
            })
            for panel in panels.values()
        ],
        ignore_index=True,
    )


@pytest.fixture
def harness() -> EvaluationHarness:
    return EvaluationHarness(
        settings=EvaluationSettings(
            n_origins=N_ORIGINS,
            calibration_window=CALIBRATION_WINDOW,
            interval_levels=LEVELS,
        )
    )
