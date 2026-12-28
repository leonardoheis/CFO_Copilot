from functools import partial
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
import torch
from neuralforecast import NeuralForecast
from neuralforecast.models import LSTM

from app.domain import TargetVariable
from app.services.evaluation import (
    EvaluationHarness,
    EvaluationSettings,
    ForecastTask,
)
from app.services.features import default_arm
from app.services.neural import LstmForecaster, LstmSetting, lstm_options
from tests.services.evaluation.conftest import harness_features

REVENUE = TargetVariable.REVENUE
OPERATING_INCOME = TargetVariable.OPERATING_INCOME
TINY = LstmSetting(lookback=8, hidden_size=8, learning_rate=0.01, steps=5)
TASKS = [
    ForecastTask(variable=variable, arm=default_arm(variable), horizon=horizon)
    for variable in (REVENUE, OPERATING_INCOME)
    for horizon in (1, 4)
]
INCOME_TASK = TASKS[2]
ORIGIN = pd.Timestamp("2014-12-31")
SAME_FORECAST = 1e-6
PATTERN_SIZE, STEADY_GROWTH = 0.01, 0.2

type Panels = dict[str, pd.DataFrame]


def known_rows(panels: Panels, task: ForecastTask) -> pd.DataFrame:
    """Build the rows a model may train on at ``ORIGIN``.

    Returns:
        Every company's rows whose target was reported by then.
    """
    rows = harness_features(panels, task).dropna(subset=["y"])
    return rows[rows["target_date"].le(ORIGIN)]


def rows_at_origin(panels: Panels, task: ForecastTask) -> pd.DataFrame:
    rows = harness_features(panels, task)
    return rows[rows["origin_date"].eq(ORIGIN)].drop(columns=["y", "target_level"])


def forecasts(
    panels: Panels, task: ForecastTask, *, seed: int = 1, history: int | None = None
) -> pd.Series:
    """Train a tiny network at ``ORIGIN`` and forecast every company from there.

    Returns:
        One forecast per company, none missing.
    """
    forecaster = LstmForecaster(TINY, panels=panels, task=task, seed=seed, device="cpu")
    model = forecaster.fit(known_rows(panels, task))
    y_hat = model.predict(rows_at_origin(panels, task), history=history)["y_hat"]
    assert np.isfinite(y_hat).all()
    return y_hat


def test_only_quarter_h_counts_in_the_training_error() -> None:
    options = lstm_options(TINY, horizon=3, sectors=("Energy",), seed=1, device="cpu")
    network = LSTM(**options)
    actual = torch.zeros(1, 3, 1)
    wrong_before_h = torch.tensor([[[1.0], [1.0], [0.0]]])
    wrong_at_h = torch.tensor([[[0.0], [0.0], [1.0]]])

    before, at = (network.loss(actual, wrong) for wrong in (wrong_before_h, wrong_at_h))

    assert (float(before), float(at)) == (0.0, 1.0)


def test_the_network_takes_the_setting_s_values() -> None:
    options = lstm_options(
        LstmSetting(lookback=16, hidden_size=32, learning_rate=0.003, steps=250),
        horizon=2,
        sectors=("Energy", "Technology"),
        seed=7,
        device="cpu",
    )

    network = LSTM(**options)

    taken = {
        "h": network.h,
        "input_size": network.input_size,
        "encoder_hidden_size": network.encoder_hidden_size,
        "learning_rate": network.learning_rate,
        "max_steps": network.max_steps,
        "random_seed": network.random_seed,
        "inputs": len(network.stat_exog_list) + len(network.futr_exog_list),
    }
    assert taken == {
        "h": 2,
        "input_size": 16,
        "encoder_hidden_size": 32,
        "learning_rate": 0.003,
        "max_steps": 250,
        "random_seed": 7,
        # Two sectors and four quarters of the year.
        "inputs": 6,
    }


def test_it_learns_a_pattern(panels: Panels) -> None:
    # The change against last year alternates between +0.01 and -0.01 of revenue.
    change = np.where(np.arange(32) % 2, 4.0, -4.0)
    alternating = {
        ticker: panel.assign(**{
            REVENUE: np.full(32, 100.0),
            OPERATING_INCOME: np.array([
                change[i % 4 :: 4][: i // 4 + 1].sum() for i in range(32)
            ]),
        })
        for ticker, panel in panels.items()
    }
    setting = TINY.model_copy(update={"steps": 200})
    forecaster = LstmForecaster(
        setting, panels=alternating, task=INCOME_TASK, seed=1, device="cpu"
    )

    model = forecaster.fit(known_rows(alternating, INCOME_TASK))
    y_hat = model.predict(rows_at_origin(alternating, INCOME_TASK))["y_hat"]

    rows = harness_features(alternating, INCOME_TASK)
    y = rows.loc[y_hat.index, "y"]
    assert y.abs().tolist() == pytest.approx([PATTERN_SIZE] * 3)
    assert (y_hat - y).abs().mean() < PATTERN_SIZE / 2


def test_a_revenue_forecast_is_the_change_of_growth(panels: Panels) -> None:
    # Growth stays at 0.2, so the scored target is 0.
    steady = {
        ticker: panel.assign(**{
            REVENUE: 100.0 * np.exp(STEADY_GROWTH / 4 * np.arange(32))
        })
        for ticker, panel in panels.items()
    }
    setting = TINY.model_copy(update={"steps": 200})
    forecaster = LstmForecaster(
        setting, panels=steady, task=TASKS[0], seed=1, device="cpu"
    )

    model = forecaster.fit(known_rows(steady, TASKS[0]))
    y_hat = model.predict(rows_at_origin(steady, TASKS[0]))["y_hat"]

    assert y_hat.abs().max() < STEADY_GROWTH / 4


@pytest.mark.parametrize(
    "task", TASKS, ids=lambda task: f"{task.variable}-{task.horizon}"
)
def test_every_row_gets_a_forecast(panels: Panels, task: ForecastTask) -> None:
    harness = EvaluationHarness(
        EvaluationSettings(n_origins=1, calibration_window=1, interval_levels=(0.5,))
    )
    rows = harness_features(panels, task)
    forecaster = partial(
        LstmForecaster, TINY, panels=panels, task=task, seed=1, device="cpu"
    )

    evaluations = [
        harness.evaluate(forecaster(), rows, panels=panels, task=task),
        *harness.evaluate_new_companies(forecaster, rows, panels=panels, task=task),
    ]

    assert [evaluation.history for evaluation in evaluations] == [
        None,
        8,
        12,
        20,
        40,
        None,
    ]
    missing = [int(e.metrics.pooled["missing"].iloc[0]) for e in evaluations]
    assert missing == [0] * 6


@pytest.mark.parametrize(
    "task", TASKS, ids=lambda task: f"{task.variable}-{task.horizon}"
)
def test_later_quarters_do_not_change_a_forecast(
    panels: Panels, task: ForecastTask
) -> None:
    changed = {ticker: panel.copy() for ticker, panel in panels.items()}
    for panel in changed.values():
        panel.loc[panel["date"].gt(ORIGIN), [REVENUE, OPERATING_INCOME]] *= 10.0

    y_hat = forecasts(changed, task)

    pd.testing.assert_series_equal(y_hat, forecasts(panels, task))


def test_older_quarters_do_not_change_a_short_history(panels: Panels) -> None:
    rows, shown = (build(panels, INCOME_TASK) for build in (known_rows, rows_at_origin))
    changed = {ticker: panel.copy() for ticker, panel in panels.items()}
    # Only the new company's own past changes, so both models train alike.
    older = changed["AAA"]["date"].le(ORIGIN - pd.offsets.QuarterEnd(8))
    changed["AAA"].loc[older, [REVENUE, OPERATING_INCOME]] *= 10.0

    first, second = (
        LstmForecaster(TINY, panels=used, task=INCOME_TASK, seed=1, device="cpu")
        .fit(rows[rows["ticker"].ne("AAA")])
        .predict(shown[shown["ticker"].eq("AAA")], history=8)["y_hat"]
        for used in (panels, changed)
    )

    assert np.isfinite(first).all()
    pd.testing.assert_series_equal(first, second)


def test_the_ticker_the_regime_and_the_macro_data_are_not_read(panels: Panels) -> None:
    disguised = {
        f"{ticker}X": panel.assign(
            ticker=f"{ticker}X", fed_funds=99.0, seasonality_regime=3
        )
        for ticker, panel in panels.items()
    }

    y_hat = forecasts(disguised, INCOME_TASK)

    pd.testing.assert_series_equal(y_hat, forecasts(panels, INCOME_TASK))


def test_a_filled_quarter_is_never_a_training_target(
    panels: Panels, monkeypatch: pytest.MonkeyPatch
) -> None:
    panels["AAA"].loc[15, OPERATING_INCOME] = np.nan
    shown: list[pd.DataFrame] = []
    train = NeuralForecast.fit

    def recorded(self: object, df: pd.DataFrame, **options: object) -> None:
        shown.append(df)
        train(self, df, **options)

    monkeypatch.setattr(NeuralForecast, "fit", recorded)

    forecasts(panels, INCOME_TASK)

    quarters = panels["AAA"]["date"]
    masked = shown[0][shown[0]["available_mask"].eq(0)]
    # The gap itself, and the change measured against it a year later.
    assert masked["unique_id"].tolist() == ["AAA", "AAA"]
    assert masked["ds"].tolist() == [quarters[15], quarters[19]]


def test_the_same_seed_repeats_and_another_does_not(panels: Panels) -> None:
    first = forecasts(panels, INCOME_TASK, seed=1)

    again, other = (forecasts(panels, INCOME_TASK, seed=seed) for seed in (1, 2))

    assert (first - again).abs().max() <= SAME_FORECAST
    assert (first - other).abs().max() > SAME_FORECAST


def test_a_second_fit_starts_from_scratch(panels: Panels) -> None:
    rows, shown = (build(panels, INCOME_TASK) for build in (known_rows, rows_at_origin))
    model = LstmForecaster(TINY, panels=panels, task=INCOME_TASK, seed=1, device="cpu")

    first, second = (model.fit(rows).predict(shown) for _ in range(2))

    assert np.isfinite(first["y_hat"]).all()
    pd.testing.assert_frame_equal(first, second)


def test_a_saved_fit_forecasts_the_same(panels: Panels, tmp_path: Path) -> None:
    model = LstmForecaster(
        TINY, panels=panels, task=INCOME_TASK, seed=1, device="cpu"
    ).fit(known_rows(panels, INCOME_TASK))
    shown = rows_at_origin(panels, INCOME_TASK)
    before = model.predict(shown)
    joblib.dump(model, tmp_path / "fit.joblib")

    after = joblib.load(tmp_path / "fit.joblib").predict(shown)

    assert np.isfinite(before["y_hat"]).all()
    pd.testing.assert_frame_equal(before, after)


@pytest.mark.skipif(not torch.cuda.is_available(), reason="needs a GPU to train on")
def test_a_fit_trained_on_a_gpu_is_saved_without_gpu_data(
    panels: Panels, tmp_path: Path
) -> None:
    model = LstmForecaster(TINY, panels=panels, task=INCOME_TASK, seed=1, device="gpu")
    saved = tmp_path / "fit.joblib"

    joblib.dump(model.fit(known_rows(panels, INCOME_TASK)), saved)

    # Torch cannot open GPU data on a server without a GPU.
    assert b"cuda" not in saved.read_bytes()
