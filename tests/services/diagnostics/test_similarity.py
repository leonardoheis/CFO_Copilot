import numpy as np
import pandas as pd
import pytest

from app.domain import TargetVariable
from app.services.diagnostics.similarity import (
    complete_changes,
    example_companies,
    in_outlier_register,
    levels_of,
    outside_covid,
    own_shocks,
    shared_movement,
    shared_movement_without_own_shocks,
    split_into_parts,
)

QUARTERS = 64
COMPANIES = 20
FEW_SHUFFLES = 100
NEARLY_ALL = 0.8
SAME_LINE = 0.95
SHOCK = -12.0
DATES = pd.date_range("2010-03-31", periods=QUARTERS, freq="QE", name="date")
TICKERS = [f"C{number:02}" for number in range(COMPANIES)]


def _scaled(values: np.ndarray) -> pd.DataFrame:
    changes = pd.DataFrame(values, index=DATES, columns=TICKERS)
    return (changes - changes.mean()) / changes.std(ddof=0)


@pytest.fixture
def common() -> np.ndarray:
    return np.random.default_rng(1).normal(size=QUARTERS)


@pytest.fixture
def unrelated() -> pd.DataFrame:
    return _scaled(np.random.default_rng(2).normal(size=(QUARTERS, COMPANIES)))


@pytest.fixture
def together(common: np.ndarray) -> pd.DataFrame:
    noise = np.random.default_rng(3).normal(size=(QUARTERS, COMPANIES))
    return _scaled(common[:, np.newaxis] + 0.3 * noise)


@pytest.fixture
def panels() -> dict[str, pd.DataFrame]:
    dates = pd.date_range("2008-03-31", periods=40, freq="QE")
    growth = np.random.default_rng(4).normal(0.02, 0.05, size=(3, len(dates)))
    return {
        ticker: pd.DataFrame({
            "ticker": ticker,
            "date": dates,
            "revenue_usd_m": 100 * np.exp(growth[row].cumsum()),
        })
        for row, ticker in enumerate(["AAA", "BBB", "CCC"])
    }


def test_changes_are_quarters_by_companies_on_one_scale(
    panels: dict[str, pd.DataFrame],
) -> None:
    changes = complete_changes(
        panels, variable=TargetVariable.REVENUE, start="2010-03-31", end="2016-12-31"
    )

    assert list(changes.columns) == ["AAA", "BBB", "CCC"]
    assert (changes.index[0], changes.index[-1]) == (
        pd.Timestamp("2010-03-31"),
        pd.Timestamp("2016-12-31"),
    )
    np.testing.assert_allclose(changes.mean(), 0, atol=1e-12)
    np.testing.assert_allclose(changes.std(ddof=0), 1)


def test_a_company_with_a_gap_is_left_out(panels: dict[str, pd.DataFrame]) -> None:
    panels["BBB"].loc[20, "revenue_usd_m"] = np.nan

    changes = complete_changes(
        panels, variable=TargetVariable.REVENUE, start="2010-03-31", end="2016-12-31"
    )

    assert list(changes.columns) == ["AAA", "CCC"]


def test_companies_that_move_together_share_one_component(
    together: pd.DataFrame, common: np.ndarray
) -> None:
    movement = shared_movement(together, shuffles=FEW_SHUFFLES)

    assert movement.is_above_chance
    assert movement.explained.iloc[0] > NEARLY_ALL
    assert np.corrcoef(movement.over_time, common)[0, 1] > SAME_LINE
    assert (movement.weights > 0).all()


def test_unrelated_companies_stay_under_the_shuffled_limit(
    unrelated: pd.DataFrame,
) -> None:
    movement = shared_movement(unrelated, shuffles=FEW_SHUFFLES)

    assert not movement.is_above_chance


def test_the_same_pattern_at_other_dates_is_not_a_shared_movement() -> None:
    wave = np.sin(np.arange(QUARTERS) * 2 * np.pi / 16)
    shifts = np.random.default_rng(5).integers(QUARTERS, size=COMPANIES)
    waves = _scaled(np.column_stack([np.roll(wave, shift) for shift in shifts]))

    movement = shared_movement(waves, shuffles=FEW_SHUFFLES)

    assert not movement.is_above_chance


def test_a_single_shock_is_found_and_leaves_the_shared_part_alone(
    together: pd.DataFrame, common: np.ndarray
) -> None:
    together.loc["2015-06-30", "C07"] = SHOCK

    shocks = own_shocks(together, largest=1)
    movement = shared_movement_without_own_shocks(together, shuffles=FEW_SHUFFLES)

    assert shocks[["ticker", "date"]].to_numpy().tolist() == [
        ["C07", pd.Timestamp("2015-06-30")]
    ]
    assert shocks["size"].iloc[0] < SHOCK / 2
    assert np.corrcoef(movement.over_time, common)[0, 1] > SAME_LINE


def test_a_movement_made_only_by_covid_disappears_without_those_years(
    unrelated: pd.DataFrame,
) -> None:
    in_2020 = unrelated.index.to_series().between("2020-06-30", "2020-12-31")
    fell_in_2020 = unrelated.sub(6 * in_2020, axis="index")

    with_covid = shared_movement(fell_in_2020, shuffles=FEW_SHUFFLES)
    without_own_shocks = shared_movement_without_own_shocks(
        fell_in_2020, shuffles=FEW_SHUFFLES
    )
    without_covid = shared_movement(outside_covid(fell_in_2020), shuffles=FEW_SHUFFLES)

    assert with_covid.is_above_chance
    assert without_own_shocks.is_above_chance
    assert not without_covid.is_above_chance


def test_a_shock_is_known_when_the_register_has_it_within_the_year() -> None:
    shocks = pd.DataFrame({
        "ticker": ["AAA", "AAA", "BBB"],
        "date": pd.to_datetime(["2015-12-31", "2016-03-31", "2015-12-31"]),
        "size": [9.0, 8.0, 7.0],
    })
    register = pd.DataFrame({
        "ticker": ["AAA", "BBB"],
        "column": ["revenue_usd_m", "ebitda_usd_m"],
        "date": pd.to_datetime(["2015-03-31", "2015-12-31"]),
    })

    known = in_outlier_register(shocks, register, variable=TargetVariable.REVENUE)

    assert known.tolist() == [True, False, False]


def test_the_parts_of_a_change_add_up_to_it(together: pd.DataFrame) -> None:
    together.loc["2015-06-30", "C07"] = SHOCK

    parts = split_into_parts(together)

    pd.testing.assert_frame_equal(parts.shared + parts.own + parts.shocks, together)
    assert parts.shocks["C07"].idxmin() == pd.Timestamp("2015-06-30")


def test_levels_cover_the_same_quarters_and_companies_as_the_changes(
    panels: dict[str, pd.DataFrame],
) -> None:
    changes = complete_changes(
        panels, variable=TargetVariable.REVENUE, start="2010-03-31", end="2016-12-31"
    )[["CCC", "AAA"]]

    levels = levels_of(panels, variable=TargetVariable.REVENUE, like=changes)

    assert levels.index.equals(changes.index)
    assert list(levels.columns) == ["CCC", "AAA"]
    assert levels["AAA"].iloc[-1] == pytest.approx(
        panels["AAA"].set_index("date")["revenue_usd_m"].loc["2016-12-31"]
    )


def test_the_examples_are_chosen_by_a_rule_and_never_repeat() -> None:
    rng = np.random.default_rng(6)
    steps = np.arange(QUARTERS)
    noise = rng.normal(size=(QUARTERS, 5))
    shocked = noise[:, 3].copy()
    shocked[30] += 40
    levels = pd.DataFrame(
        {
            "SEASONAL": 10 * np.sin(steps * np.pi / 2) + noise[:, 0],
            "FLAT": 0.3 * steps + 0.01 * noise[:, 1],
            "TREND": 5.0 * steps + 3 * np.sin(steps * np.pi / 2) + noise[:, 2],
            "SHOCK": shocked + 3 * np.sin(steps * np.pi / 2),
            "NOISE": noise[:, 4] + 2 * np.sin(steps * np.pi / 2),
        },
        index=DATES,
    )

    examples = example_companies(levels)

    assert list(examples.index) == [
        "most seasonal",
        "least seasonal",
        "strongest trend",
        "largest shock",
    ]
    assert examples["most seasonal"] == "SEASONAL"
    assert examples["largest shock"] == "SHOCK"
    assert examples.is_unique
