import numpy as np
import pandas as pd
import pytest

from app.domain import TargetVariable
from app.services.statistical import fitting_series

QUARTERS = pd.date_range("2020-03-31", periods=10, freq="QE")
# Listed in the second quarter; revenue unreported in the fourth, EBITDA in the
# fourth and the last.
REVENUE = [np.nan, 100.0, 110.0, np.nan, 130.0, 140.0, 150.0, 160.0, 170.0, 180.0]
EBITDA = [np.nan, 10.0, -5.0, np.nan, 8.0, -2.0, 12.0, 14.0, 9.0, np.nan]


@pytest.fixture
def panel() -> pd.DataFrame:
    return pd.DataFrame({
        "ticker": "AAA",
        "date": QUARTERS,
        TargetVariable.REVENUE: REVENUE,
        TargetVariable.EBITDA: EBITDA,
    })


def test_a_fit_sees_the_quarters_from_listing_to_its_origin(
    panel: pd.DataFrame,
) -> None:
    origin = QUARTERS[6]

    fitting = fitting_series(panel, variable=TargetVariable.REVENUE, origin=origin)

    assert list(fitting.series.index) == list(QUARTERS[1:7])


def test_a_history_keeps_only_its_last_quarters(panel: pd.DataFrame) -> None:
    origin = QUARTERS[8]

    fitting = fitting_series(
        panel, variable=TargetVariable.REVENUE, origin=origin, history=4
    )

    assert list(fitting.series.index) == list(QUARTERS[5:9])


def test_revenue_is_fitted_in_logs_with_its_gap_filled_between_them(
    panel: pd.DataFrame,
) -> None:
    origin = QUARTERS[6]

    fitting = fitting_series(panel, variable=TargetVariable.REVENUE, origin=origin)

    expected = np.log([100.0, 110.0, np.sqrt(110.0 * 130.0), 130.0, 140.0, 150.0])
    np.testing.assert_allclose(fitting.series, expected)
    assert fitting.filled == 1


def test_a_signed_target_is_fitted_in_levels_negative_quarters_kept(
    panel: pd.DataFrame,
) -> None:
    origin = QUARTERS[6]

    fitting = fitting_series(panel, variable=TargetVariable.EBITDA, origin=origin)

    np.testing.assert_allclose(fitting.series, [10.0, -5.0, 1.5, 8.0, -2.0, 12.0])
    assert fitting.filled == 1


@pytest.mark.parametrize(("history", "first_quarter"), [(4, 5), (6, 4)])
def test_a_gap_outside_or_opening_the_history_is_not_filled(
    panel: pd.DataFrame, history: int, first_quarter: int
) -> None:
    origin = QUARTERS[8]

    fitting = fitting_series(
        panel, variable=TargetVariable.REVENUE, origin=origin, history=history
    )

    assert fitting.series.index.min() == QUARTERS[first_quarter]
    assert fitting.filled == 0


def test_an_unreported_origin_quarter_is_left_out_not_filled(
    panel: pd.DataFrame,
) -> None:
    origin = QUARTERS[9]

    fitting = fitting_series(panel, variable=TargetVariable.EBITDA, origin=origin)

    assert fitting.series.index.max() == QUARTERS[8]
    assert fitting.filled == 1
