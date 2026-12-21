from collections.abc import Iterator
from itertools import product

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from app.services.evaluation import (
    coverage_reliability_figure,
    error_by_history_figure,
    mae_by_sector_figure,
)

MODELS = ("seasonal_naive", "naive")
HORIZONS = (1, 4)
HISTORIES = ("8", "12", "all")
LEVELS = [0.8, 0.9, 0.95]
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


def _dashed_levels(axes: Axes) -> list[float]:
    return [
        float(np.asarray(line.get_ydata())[0])
        for line in axes.lines
        if line.get_linestyle() == "--"
    ]


def test_coverage_reliability_draws_one_panel_per_model_over_the_horizons() -> None:
    pooled = pd.DataFrame([
        {"model": model, "horizon": horizon, "level": level, "coverage": level + 0.01}
        for model, horizon, level in product(MODELS, HORIZONS, LEVELS)
    ])

    figure = coverage_reliability_figure(pooled, title="revenue, Protocol A")

    assert _titles(figure) == list(MODELS)
    assert figure.get_suptitle() == "revenue, Protocol A"
    for axes in figure.axes:
        assert axes.get_xticks().tolist() == list(HORIZONS)
        assert _dashed_levels(axes) == pytest.approx(LEVELS)


def test_coverage_reliability_shades_the_range_over_histories() -> None:
    pooled = pd.DataFrame([
        {"model": "naive", "horizon": horizon, "level": 0.8, "coverage": coverage}
        for horizon, coverage in product(HORIZONS, (0.78, 0.80, 0.85))
    ])

    figure = coverage_reliability_figure(pooled, title="revenue, Protocol B")

    (axes,) = figure.axes
    (band,) = axes.collections
    heights = np.asarray(band.get_paths()[0].vertices)[:, 1]
    assert (heights.min(), heights.max()) == pytest.approx((0.78, 0.85))
    assert "range over the histories" in figure.get_supxlabel()


def test_error_by_history_draws_one_panel_per_horizon_in_history_order() -> None:
    pooled = pd.DataFrame([
        {"model": model, "horizon": horizon, "history": history, "mae": 0.1}
        for model, horizon, history in product(MODELS, HORIZONS, HISTORIES)
    ])

    figure = error_by_history_figure(pooled, title="revenue, Protocol B")

    assert _titles(figure) == [f"h = {horizon}" for horizon in HORIZONS]
    labels = [tick.get_text() for tick in figure.axes[0].get_xticklabels()]
    assert labels == list(HISTORIES)
