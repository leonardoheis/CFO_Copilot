from collections.abc import Iterator

import matplotlib.pyplot as plt
import numpy as np
import numpy.typing as npt
import pandas as pd
import pytest
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

from app.services.diagnostics import similarity_figures as figures
from app.services.diagnostics.similarity import (
    ChangeParts,
    SharedMovement,
    shared_movement,
    split_into_parts,
)
from app.services.diagnostics.similarity_maps import CompanyMap

QUARTERS = 64
TICKERS = ["AAA", "BBB", "CCC", "DDD"]
DATES = pd.date_range("2010-03-31", periods=QUARTERS, freq="QE", name="date")


pytestmark = pytest.mark.usefixtures("closed_figures")


@pytest.fixture
def closed_figures() -> Iterator[None]:
    yield
    plt.close("all")


@pytest.fixture
def changes() -> pd.DataFrame:
    values = np.random.default_rng(0).normal(size=(QUARTERS, len(TICKERS)))
    return pd.DataFrame(values, index=DATES, columns=TICKERS)


@pytest.fixture
def sectors() -> pd.Series:
    return pd.Series(["Utilities", "Energy", "Utilities", "Energy"], index=TICKERS)


@pytest.fixture
def examples() -> pd.Series:
    return pd.Series({"most seasonal": "AAA", "largest shock": "CCC"})


@pytest.fixture
def movement(changes: pd.DataFrame) -> SharedMovement:
    return shared_movement(changes, shuffles=20)


@pytest.fixture
def parts(changes: pd.DataFrame) -> ChangeParts:
    return split_into_parts(changes)


def _titles(figure: Figure) -> list[str]:
    return [axes.get_title() for axes in figure.axes if axes.get_title()]


def _heights(line: Line2D) -> npt.NDArray[np.float64]:
    return np.asarray(line.get_ydata(), dtype=np.float64)


def test_every_company_has_its_own_small_chart_by_sector(
    changes: pd.DataFrame, sectors: pd.Series
) -> None:
    figure = figures.every_series(changes, sectors, title="Revenue")

    assert _titles(figure) == [
        "BBB (Energy)",
        "DDD (Energy)",
        "AAA (Utilities)",
        "CCC (Utilities)",
    ]


def test_the_heat_map_groups_the_companies_by_sector(
    changes: pd.DataFrame, sectors: pd.Series
) -> None:
    figure = figures.changes_heatmap(changes, sectors, title="Revenue")

    rows = [label.get_text() for label in figure.axes[0].get_yticklabels()]
    assert rows == ["BBB", "DDD", "AAA", "CCC"]


def test_each_example_is_split_into_trend_season_and_rest(
    changes: pd.DataFrame, examples: pd.Series
) -> None:
    figure = figures.decomposed_examples(changes, examples, title="Revenue")

    assert _titles(figure) == ["AAA: most seasonal", "CCC: largest shock"]
    parts_drawn = [axes.get_ylabel() for axes in figure.axes if axes.get_ylabel()]
    assert parts_drawn == ["level", "trend", "season", "rest"]


def test_the_explained_share_is_drawn_beside_chance(movement: SharedMovement) -> None:
    figure = figures.explained_share(movement, title="Revenue")

    axes = figure.axes[0]
    heights = [
        patch.get_height() for patch in axes.patches if isinstance(patch, Rectangle)
    ]
    np.testing.assert_allclose(heights, movement.explained)
    np.testing.assert_allclose(_heights(axes.lines[0]), movement.chance_limit)


def test_movements_are_compared_on_one_scale(movement: SharedMovement) -> None:
    ten_times = movement._replace(over_time=10 * movement.over_time)

    figure = figures.movements_over_time(
        {"normal": movement, "robust": ten_times}, title="Revenue"
    )

    normal, robust = figure.axes[0].lines[:2]
    np.testing.assert_allclose(_heights(normal), _heights(robust))
    assert [normal.get_label(), robust.get_label()] == ["normal", "robust"]


def test_a_quarter_left_out_leaves_a_gap_in_the_line(changes: pd.DataFrame) -> None:
    whole = shared_movement(changes, shuffles=5)
    cut = shared_movement(changes.drop(DATES[40:48]), shuffles=5)

    figure = figures.movements_over_time({"all": whole, "cut": cut}, title="Revenue")

    drawn = _heights(figure.axes[0].lines[1])
    assert np.flatnonzero(np.isnan(drawn)).tolist() == list(range(40, 48))


def test_every_company_shows_its_weight(
    movement: SharedMovement, sectors: pd.Series
) -> None:
    figure = figures.company_weights(movement, sectors, title="Revenue")

    axes = figure.axes[0]
    widths = [
        patch.get_width() for patch in axes.patches if isinstance(patch, Rectangle)
    ]
    np.testing.assert_allclose(sorted(widths), sorted(movement.weights))


def test_an_example_shows_its_three_parts(
    parts: ChangeParts, examples: pd.Series
) -> None:
    figure = figures.example_parts(parts, examples, title="Revenue")

    assert _titles(figure) == ["AAA: most seasonal", "CCC: largest shock"]
    legend = figure.axes[0].get_legend()
    assert legend is not None
    assert [text.get_text() for text in legend.get_texts()] == [
        "shared",
        "own",
        "shocks",
    ]


def test_every_map_names_its_method_and_every_company(sectors: pd.Series) -> None:
    points = pd.DataFrame({"x": range(4), "y": range(4)}, index=TICKERS)
    maps = [
        CompanyMap("PCA", 0, 0, points, 0.81),
        CompanyMap("UMAP", 10, 0, points, 0.9),
    ]

    figure = figures.maps_by_sector(maps, sectors, title="Revenue")

    assert _titles(figure) == [
        "PCA (close neighbours kept: 81 %)",
        "UMAP (close neighbours kept: 90 %)",
    ]
    assert [text.get_text() for text in figure.axes[0].texts] == TICKERS


def test_the_closest_and_the_farthest_pairs_are_drawn(changes: pd.DataFrame) -> None:
    pairs = pd.DataFrame(
        {"left": ["AAA", "AAA"], "right": ["BBB", "DDD"]},
        index=["closest", "farthest"],
    )

    figure = figures.pair_series(changes, pairs, title="Revenue")

    assert _titles(figure) == ["closest: AAA and BBB", "farthest: AAA and DDD"]
