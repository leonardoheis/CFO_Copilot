"""The numbers the harness computes, worked out by hand."""

from collections.abc import Callable
from typing import Self, override

import numpy as np
import pandas as pd
import pytest

from app.domain import Forecaster, TargetVariable
from app.services.evaluation import EvaluationHarness, EvaluationSettings, ForecastTask
from app.services.features import TargetArm
from tests.services.evaluation.conftest import (
    CALIBRATION_WINDOW,
    KEYS,
    LEVELS,
    N_ORIGINS,
    QUARTERS,
    REVENUE,
    TASK,
    SpyForecaster,
    harness_features,
)

# c * k**2 at quarter k: each seasonal-naive error is a fixed step larger than
# the last, so a window's mean depends on exactly which errors it holds.
CURVED_QUARTERS = pd.date_range("2018-03-31", periods=28, freq="QE")
CURVATURE = 0.0005


class FixedChangeForecaster(Forecaster):
    """Predicts the same target value for every row."""

    def __init__(self, change: float) -> None:
        self._change = change

    @override
    def fit(self, _train: pd.DataFrame, /) -> Self:
        return self

    @override
    def predict(
        self, test: pd.DataFrame, /, *, history: int | None = None
    ) -> pd.DataFrame:
        return pd.DataFrame({"y_hat": self._change}, index=test.index)


@pytest.mark.parametrize(
    ("task", "eight_quarter_scale", "full_history_scale"),
    [
        # Error at origin p: c((p+1)^2 - (p-3)^2) = c(8p - 8), defined from p = 3.
        # Eight quarters at origin P keep p = P-4..P-1, whose last-year quarter
        # is inside them; all of it keeps p = 3..P-1.
        (
            ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1),
            lambda p: 8 * p - 28,
            lambda p: 4 * p,
        ),
        # Error c((p+4)^2 - p^2) = c(8p + 16), from p = 0. Its target is known
        # by P for p <= P-4, so eight quarters keep p = P-7..P-4.
        (
            ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=4),
            lambda p: 8 * p - 28,
            lambda p: 4 * p,
        ),
        # Over a flat trailing revenue of 400: c(8p + 16) / 400, from p = 3. The
        # four revenue quarters that scale it must be kept too, so eight quarters
        # keep only p = P-4; all of it keeps p = 3..P-4.
        (
            ForecastTask(
                variable=TargetVariable.EBITDA,
                arm=TargetArm.REVENUE_SCALED_YOY,
                horizon=4,
            ),
            lambda p: (8 * p - 16) / 400,
            lambda p: (4 * p + 12) / 400,
        ),
    ],
)
def test_a_new_company_s_error_scale_averages_the_errors_inside_its_history(
    task: ForecastTask,
    eight_quarter_scale: Callable[[np.ndarray], np.ndarray],
    full_history_scale: Callable[[np.ndarray], np.ndarray],
) -> None:
    curved = CURVATURE * np.arange(len(CURVED_QUARTERS)) ** 2
    values: dict[str, np.ndarray | float] = (
        {REVENUE: np.exp(curved)}
        if task.variable is REVENUE
        else {REVENUE: 100.0, task.variable: curved}
    )
    panels = {
        ticker: pd.DataFrame({
            "ticker": ticker,
            "sector": "Technology",
            "date": CURVED_QUARTERS,
            **values,
        })
        for ticker in ("AAA", "BBB")
    }
    # Without prior errors the peers weigh nothing: the scale is the company's own.
    harness = EvaluationHarness(
        settings=EvaluationSettings(
            n_origins=N_ORIGINS,
            calibration_window=CALIBRATION_WINDOW,
            interval_levels=LEVELS,
            scale_prior_errors=0,
        )
    )

    evaluations = harness.evaluate_new_companies(
        SpyForecaster, harness_features(panels, task), panels=panels, task=task
    )

    for evaluation, expected in (
        (evaluations[0], eight_quarter_scale),
        (evaluations[-1], full_history_scale),
    ):
        position = CURVED_QUARTERS.get_indexer(
            pd.Index(evaluation.scored["origin_date"])
        )
        np.testing.assert_allclose(
            evaluation.scored["mase_scale"], CURVATURE * expected(position)
        )


def test_a_short_history_scale_leans_on_its_peers_full_history_scale(
    harness: EvaluationHarness,
) -> None:
    revenue = np.exp(CURVATURE * np.arange(len(CURVED_QUARTERS)) ** 2)
    panels = {
        ticker: pd.DataFrame({
            "ticker": ticker,
            "sector": "Technology",
            "date": CURVED_QUARTERS,
            REVENUE: revenue,
        })
        for ticker in ("AAA", "BBB")
    }

    eight_quarters = harness.evaluate_new_companies(
        SpyForecaster, harness_features(panels), panels=panels, task=TASK
    )[0].scored

    # At origin P a company's own 4 errors average c(8P - 28); its peer, known
    # with all of its history, has c * 4P; the peer counts as 8 errors.
    position = CURVED_QUARTERS.get_indexer(pd.Index(eight_quarters["origin_date"]))
    own, peer = CURVATURE * (8 * position - 28), CURVATURE * 4 * position
    np.testing.assert_allclose(
        eight_quarters["mase_scale"], (4 * own + 8 * peer) / (4 + 8)
    )


def test_an_interval_is_a_quantile_of_the_errors_in_each_company_s_own_scale(
    harness: EvaluationHarness,
) -> None:
    # Steady growth of 2 % (AAA) and 1 % (BBB) a quarter: seasonal naive misses
    # a year of it, so the scales are 0.08 and 0.04. A forecast of 0.16 log
    # growth a year misses AAA by one of its scales and BBB by three of its own.
    panels = {
        ticker: pd.DataFrame({
            "ticker": ticker,
            "sector": sector,
            "date": QUARTERS,
            REVENUE: 100.0 * np.exp(growth * np.arange(len(QUARTERS))),
        })
        for ticker, sector, growth in (
            ("AAA", "Technology", 0.02),
            ("BBB", "Energy", 0.01),
        )
    }

    evaluation = harness.evaluate(
        FixedChangeForecaster(0.16), harness_features(panels), panels=panels, task=TASK
    )

    median = evaluation.intervals[evaluation.intervals["level"] == LEVELS[0]].merge(
        evaluation.scored[[*KEYS, "mase_scale"]], on=KEYS
    )
    np.testing.assert_allclose(
        median["mase_scale"], median["ticker"].map({"AAA": 0.08, "BBB": 0.04})
    )
    half_width = (median["upper_scaled"] - median["lower_scaled"]) / 2
    # ACI may move the level, but the quantile is always one of the two errors.
    in_scales = (half_width / median["mase_scale"]).to_numpy()
    assert np.isclose(in_scales[:, None], [1.0, 3.0]).any(axis=1).all()
