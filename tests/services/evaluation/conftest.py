from collections.abc import Iterable
from typing import NamedTuple, Self, override

import numpy as np
import numpy.typing as npt
import pandas as pd
import pytest

from app.domain import TARGET_VARIABLES, Forecaster, TargetVariable
from app.services.evaluation import (
    ErrorComparison,
    EvaluationHarness,
    EvaluationSettings,
    ForecastTask,
)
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
SEASON = np.tile([1.0, 1.2, 1.1, 1.3], 5)
OTHER_MAE = 0.02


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


class Company(NamedTuple):
    ticker: str
    sector: str
    growth: float


TWO_COMPANIES = (Company("AAA", "Technology", 1.10), Company("BBB", "Energy", 1.05))


def growing_revenue_panels(
    quarters: pd.DatetimeIndex,
    companies: Iterable[Company],
    season: npt.NDArray[np.float64],
) -> dict[str, pd.DataFrame]:
    """Build each company's seasonal revenue, growing steadily with 1 % noise.

    Returns:
        One panel per ticker.
    """
    rng = np.random.default_rng(0)
    return {
        company.ticker: pd.DataFrame({
            "ticker": company.ticker,
            "sector": company.sector,
            "date": quarters,
            REVENUE: 100.0
            * season
            * company.growth ** (np.arange(len(quarters)) / 4)
            * np.exp(rng.normal(0.0, 0.01, len(quarters))),
        })
        for company in companies
    }


@pytest.fixture
def panels(request: pytest.FixtureRequest) -> dict[str, pd.DataFrame]:
    # Steady year-over-year growth plus 1 % noise: seasonal naive with growth
    # beats seasonal naive, which misses the whole year's growth.
    return growing_revenue_panels(
        QUARTERS, TWO_COMPANIES, getattr(request, "param", SEASON)
    )


def comparisons_with(
    maes: tuple[float, ...], p_values: tuple[float, ...]
) -> dict[TargetVariable, ErrorComparison]:
    """Build one comparison per target, against an MAE of ``OTHER_MAE``.

    Returns:
        The comparisons, with ``p_values`` as their two-sided p-values.
    """
    return {
        variable: ErrorComparison(
            rows=64,
            missing=0,
            mae=mae,
            against_mae=OTHER_MAE,
            against_missing=0,
            change=mae / OTHER_MAE - 1,
            dm_statistic=mae - OTHER_MAE,
            p_two_sided=p_two_sided,
            p_one_sided=p_two_sided / 2,
            beats=False,
        )
        for variable, mae, p_two_sided in zip(
            TARGET_VARIABLES, maes, p_values, strict=True
        )
    }
