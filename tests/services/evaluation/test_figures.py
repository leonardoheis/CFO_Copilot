from collections.abc import Iterator
from itertools import product

import matplotlib.pyplot as plt
import pandas as pd
import pytest
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure

from app.services.evaluation import (
    coverage_reliability_figure,
    error_by_history_figure,
    mae_by_sector_figure,
)

MODELS = ("seasonal_naive", "naive")
HORIZONS = (1, 4)
HISTORIES = ("8", "12", "all")
pytestmark = pytest.mark.usefixtures("close_figures")


@pytest.fixture
def close_figures() -> Iterator[None]:
    yield
    plt.close("all")


def _titles(figure: Figure) -> list[str]:
    return [axes.get_title() for axes in figure.axes if axes.get_title()]


def test_mae_by_sector_draws_one_heatmap_per_model() -> None:
    by_sector = pd.DataFrame([
        {"model": model, "sector": sector, "horizon": horizon, "mae": 0.1}
        for model, sector, horizon in product(MODELS, ("Energy", "Utilities"), HORIZONS)
    ])

    figure = mae_by_sector_figure(by_sector, title="revenue, Protocol A")

    assert _titles(figure) == list(MODELS)
    assert figure.get_suptitle() == "revenue, Protocol A"


def test_coverage_reliability_marks_each_nominal_level() -> None:
    pooled = pd.DataFrame([
        {"model": model, "level": level, "coverage": level + 0.01}
        for model, level in product(MODELS, (0.8, 0.9, 0.95))
    ])

    figure = coverage_reliability_figure(pooled, title="revenue, Protocol B")

    (axes,) = figure.axes
    assert axes.get_title() == "revenue, Protocol B"
    nominal = [
        lines.get_segments()[0][0][1]
        for lines in axes.collections
        if isinstance(lines, LineCollection)
    ]
    assert nominal == pytest.approx([0.8, 0.9, 0.95])


def test_error_by_history_draws_one_panel_per_horizon_in_history_order() -> None:
    pooled = pd.DataFrame([
        {"model": model, "horizon": horizon, "history": history, "mae": 0.1}
        for model, horizon, history in product(MODELS, HORIZONS, HISTORIES)
    ])

    figure = error_by_history_figure(pooled, title="revenue, Protocol B")

    assert _titles(figure) == [f"h = {horizon}" for horizon in HORIZONS]
    labels = [tick.get_text() for tick in figure.axes[0].get_xticklabels()]
    assert labels == list(HISTORIES)
