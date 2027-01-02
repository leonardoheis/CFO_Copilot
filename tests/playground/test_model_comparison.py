import math

import pandas as pd
import pytest

from app.data.results_store import ResultsStore
from app.domain import TargetVariable
from app.playground import model_comparison
from app.playground.model_comparison import NB02_RUN, ComparedModel, task_scores

NAIVE = ComparedModel("naive", "Naive", "N", "NB02", NB02_RUN)


@pytest.fixture
def records(monkeypatch: pytest.MonkeyPatch) -> pd.DataFrame:
    """Two interval copies, a second origin and an unrelated run.

    Returns:
        Stored point forecasts with different interval grids.
    """
    rows = pd.DataFrame({
        "model": "naive",
        "run_id": [None, None, None, "other"],
        "variable": TargetVariable.REVENUE.value,
        "ticker": "ABC",
        "origin_date": pd.to_datetime(["2020-03-31"] * 2 + ["2020-06-30"] * 2),
        "horizon": 1,
        "protocol": "A",
        "history": None,
        "level": [0.8, 0.9, 0.95, 0.5],
        "y_scaled": 10.0,
        "y_level": 10.0,
        "y_hat_scaled": [9.0, 9.0, 7.0, 1.0],
        "y_hat_level": [9.0, 9.0, 7.0, 1.0],
    })
    scales = rows[model_comparison.KEYS].drop_duplicates().assign(mase_scale=1.0)
    monkeypatch.setattr(ResultsStore, "read", lambda _self: rows)
    monkeypatch.setattr(model_comparison, "_mase_scales", lambda: scales)
    return rows


@pytest.mark.usefixtures("records")
def test_each_selected_forecast_counts_once_across_interval_levels() -> None:
    selected = [NAIVE]

    scores = task_scores(selected)

    assert scores["rows"].tolist() == [2]
    assert scores["mae"].tolist() == [2.0]


def test_conflicting_interval_copies_are_rejected(records: pd.DataFrame) -> None:
    records.loc[1, "y_hat_scaled"] = 8.0

    with pytest.raises(ValueError, match="Conflicting point values"):
        task_scores([NAIVE])


@pytest.mark.usefixtures("records")
def test_a_missing_model_in_a_selected_run_is_identified() -> None:
    missing = ComparedModel("drift", "Drift", "D", "NB02", NB02_RUN)

    with pytest.raises(ValueError, match="drift"):
        task_scores([NAIVE, missing])


def test_missing_predictions_still_count_once(records: pd.DataFrame) -> None:
    records.loc[:1, "y_hat_scaled"] = math.nan

    scores = task_scores([NAIVE])

    assert scores["missing"].tolist() == [1]
    assert scores["mae"].isna().all()
