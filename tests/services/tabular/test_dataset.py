import numpy as np
import pandas as pd
import pytest

from app.data.schema import MACRO_COLUMNS
from app.domain import TargetVariable
from app.services.evaluation import ForecastTask
from app.services.features import (
    FeatureBuilder,
    FeatureService,
    FeatureSpec,
    LeakageSettings,
    LookaheadGuard,
    TargetArm,
    log_level,
)
from app.services.tabular import NAIVE_ANCHOR, task_rows, with_shuffled_macro
from tests.conftest import PanelFactory

REVENUE = TargetVariable.REVENUE
KEYS = ["ticker", "origin_date"]
MACRO_FEATURES = [*MACRO_COLUMNS, "real_rate"]
GUARD = LookaheadGuard(settings=LeakageSettings())
SEED = 1


def revenue_task(arm: TargetArm) -> ForecastTask:
    return ForecastTask(variable=REVENUE, arm=arm, horizon=1)


@pytest.fixture
def panels(make_panel: PanelFactory) -> dict[str, pd.DataFrame]:
    # Noise of its own per company, so a value taken from the other is noticed.
    rng = np.random.default_rng(0)
    return {
        ticker: panel.assign(
            revenue_usd_m=panel[REVENUE] * np.exp(rng.normal(0.0, 0.05, len(panel))),
            covid=False,
            structural_break=False,
        )
        for ticker in ("AAA", "BBB")
        for panel in (make_panel(ticker=ticker),)
    }


@pytest.fixture
def dataset(panels: dict[str, pd.DataFrame]) -> pd.DataFrame:
    service = FeatureService(builder=FeatureBuilder(spec=FeatureSpec()), guard=GUARD)
    return service.assemble(
        panels,
        horizon=1,
        arm=TargetArm.SEASNAIVE_RESIDUAL,
        regimes=pd.Series({"AAA": 0, "BBB": 1}),
    )


@pytest.fixture
def log_revenue(panels: dict[str, pd.DataFrame]) -> pd.Series:
    # One company after the other, the order of the dataset's rows.
    return log_level(pd.concat(panels.values(), ignore_index=True)[REVENUE])


def test_the_anchor_is_naive_s_forecast_in_the_yearly_arm(
    dataset: pd.DataFrame, panels: dict[str, pd.DataFrame], log_revenue: pd.Series
) -> None:
    task = revenue_task(TargetArm.LOG_DIFF4)

    rows = task_rows(dataset, panels=panels, task=task)

    year_earlier_than_target = log_revenue.groupby(dataset["ticker"]).shift(3)
    expected = log_revenue - year_earlier_than_target
    pd.testing.assert_series_equal(rows[NAIVE_ANCHOR], expected, check_names=False)


def test_the_anchor_is_no_change_in_the_quarterly_arm(
    dataset: pd.DataFrame, panels: dict[str, pd.DataFrame]
) -> None:
    task = revenue_task(TargetArm.LOG_DIFF1)

    rows = task_rows(dataset, panels=panels, task=task)

    assert rows[NAIVE_ANCHOR].to_numpy() == pytest.approx(0.0)


def test_the_anchor_reads_nothing_after_the_origin(
    dataset: pd.DataFrame, panels: dict[str, pd.DataFrame]
) -> None:
    # In the default arm the origin's own revenue cancels out of the anchor.
    task = revenue_task(TargetArm.LOG_DIFF4)
    company = dataset[dataset["ticker"] == "AAA"]

    GUARD.check(
        lambda scrambled: task_rows(company, panels={"AAA": scrambled}, task=task)[
            [NAIVE_ANCHOR]
        ],
        panels["AAA"],
        origins=[8, 12, 15],
    )


def test_every_arm_keeps_the_default_arm_s_rows(
    dataset: pd.DataFrame, panels: dict[str, pd.DataFrame], log_revenue: pd.Series
) -> None:
    task = revenue_task(TargetArm.LOG_DIFF1)

    rows = task_rows(dataset, panels=panels, task=task)

    quarterly_change = log_revenue.groupby(dataset["ticker"]).shift(-1) - log_revenue
    expected = quarterly_change.where(dataset["y"].notna())
    pd.testing.assert_series_equal(rows["y"], expected, check_names=False)


def test_the_default_arm_keeps_its_stored_target(
    dataset: pd.DataFrame, panels: dict[str, pd.DataFrame]
) -> None:
    task = revenue_task(TargetArm.SEASNAIVE_RESIDUAL)

    rows = task_rows(dataset, panels=panels, task=task)

    pd.testing.assert_series_equal(rows["y"], dataset["y"], check_exact=True)


def test_the_regime_is_removed(
    dataset: pd.DataFrame, panels: dict[str, pd.DataFrame]
) -> None:
    task = revenue_task(TargetArm.SEASNAIVE_RESIDUAL)

    rows = task_rows(dataset, panels=panels, task=task)

    assert set(dataset.columns) - set(rows.columns) == {"seasonality_regime"}


def test_shuffled_macro_moves_whole_quarters(dataset: pd.DataFrame) -> None:
    shuffled = with_shuffled_macro(dataset, seed=SEED)

    original_quarters = dataset[MACRO_FEATURES].drop_duplicates()
    shuffled_quarters = shuffled[MACRO_FEATURES].drop_duplicates()
    assert not shuffled[MACRO_FEATURES].equals(dataset[MACRO_FEATURES])
    pd.testing.assert_frame_equal(
        shuffled_quarters.sort_values(MACRO_FEATURES, ignore_index=True),
        original_quarters.sort_values(MACRO_FEATURES, ignore_index=True),
    )


def test_shuffled_macro_is_the_same_for_every_company(dataset: pd.DataFrame) -> None:
    shuffled = with_shuffled_macro(dataset, seed=SEED)

    rows_by_quarter = shuffled[["origin_date", *MACRO_FEATURES]].drop_duplicates()
    assert rows_by_quarter["origin_date"].is_unique
    assert not shuffled[MACRO_FEATURES].equals(dataset[MACRO_FEATURES])


def test_shuffling_macro_changes_no_other_column(dataset: pd.DataFrame) -> None:
    shuffled = with_shuffled_macro(dataset, seed=SEED)

    pd.testing.assert_frame_equal(
        shuffled.drop(columns=MACRO_FEATURES), dataset.drop(columns=MACRO_FEATURES)
    )
    assert list(shuffled.columns) == list(dataset.columns)


def test_a_macro_shuffle_repeats_with_its_seed(dataset: pd.DataFrame) -> None:
    first = with_shuffled_macro(dataset, seed=SEED)
    again = with_shuffled_macro(dataset, seed=SEED)
    other = with_shuffled_macro(dataset, seed=SEED + 1)

    pd.testing.assert_frame_equal(first, again)
    assert not first.equals(other)
