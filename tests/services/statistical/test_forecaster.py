from functools import partial
from typing import cast

import numpy as np
import pandas as pd
import pytest
from statsforecast import StatsForecast
from statsforecast.models import ARIMA

from app.domain import TargetVariable
from app.services.evaluation import EvaluationHarness, EvaluationSettings, ForecastTask
from app.services.features import TargetArm, TargetTransformer
from app.services.statistical import (
    SARIMAX_REGRESSORS,
    FitLevels,
    OrderSelection,
    StatisticalForecaster,
    StatisticalModel,
)
from tests.services.evaluation.conftest import (
    CALIBRATION_WINDOW,
    LEVELS,
    N_ORIGINS,
    harness_features,
)

REVENUE = TargetVariable.REVENUE
QUARTERS = pd.date_range("2020-03-31", periods=20, freq="QE")
ORIGIN = QUARTERS[15]
SELECTION_ORIGIN = QUARTERS[11]
HORIZONS = [1, 2, 3, 4]
FROZEN_ORDER_MODELS = [
    StatisticalModel.SARIMAX,
    StatisticalModel.SARIMAX_UNIVARIATE_ORDER,
    StatisticalModel.ARIMA_FROZEN_ORDER,
]
REGRESSION_MODELS = FROZEN_ORDER_MODELS[:2]
# Noise-free seasonal growth: ETS forecasts it almost exactly.
SEASON = np.tile([0.9, 1.0, 1.2, 0.9], 5)


@pytest.fixture
def fits(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Count the ``StatsForecast`` calls the forecaster makes.

    Returns:
        The number of series fitted by each call, in call order.
    """
    calls: list[int] = []
    forecast = StatsForecast.forecast

    def counted(self: StatsForecast, *, df: pd.DataFrame, h: int) -> pd.DataFrame:
        calls.append(df["unique_id"].nunique())
        return forecast(self, df=df, h=h)

    monkeypatch.setattr(
        "app.services.statistical.forecaster.StatsForecast.forecast", counted
    )
    return calls


@pytest.fixture
def panels() -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(7)
    macro = {
        name: np.cumsum(rng.normal(0.0, 1.0, len(QUARTERS)))
        for name in SARIMAX_REGRESSORS
    }
    return {
        ticker: pd.DataFrame({
            "ticker": ticker,
            "sector": "Technology",
            "date": QUARTERS,
            REVENUE: 100.0 * SEASON * growth ** (np.arange(len(QUARTERS)) / 4),
            **macro,
        })
        for ticker, growth in (("AAA", 1.10), ("BBB", 1.05), ("CCC", 0.97))
    }


@pytest.mark.parametrize("model", [StatisticalModel.ETS, StatisticalModel.AUTOARIMA])
@pytest.mark.parametrize("horizon", [1, 4])
def test_y_hat_is_the_arm_target_of_the_forecast_level(
    panels: dict[str, pd.DataFrame], model: StatisticalModel, horizon: int
) -> None:
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=horizon)
    forecaster = StatisticalForecaster(model, panels=panels, task=task)
    test = pd.DataFrame({"ticker": list(panels), "origin_date": ORIGIN})

    y_hat = forecaster.fit(pd.DataFrame()).predict(test)["y_hat"]

    transformer = TargetTransformer(arm=task.arm, horizon=horizon)
    actual = [
        transformer.make(panel[REVENUE]).iloc[QUARTERS.get_loc(ORIGIN)]
        for panel in panels.values()
    ]
    np.testing.assert_allclose(y_hat, actual, atol=1e-3)


def test_one_fit_per_origin_and_history_serves_every_company_and_horizon(
    panels: dict[str, pd.DataFrame], fits: list[int]
) -> None:
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
    cache: FitLevels = {}
    h1, h4 = (
        StatisticalForecaster(
            StatisticalModel.ETS,
            panels=panels,
            task=task.model_copy(update={"horizon": horizon}),
            fits=cache,
        )
        for horizon in (1, 4)
    )
    test = pd.DataFrame({"ticker": list(panels), "origin_date": ORIGIN})

    for forecaster in (h1, h4):
        forecaster.predict(test)
        forecaster.predict(test, history=8)

    assert fits == [len(panels), len(panels)]


def test_another_target_gets_its_own_fit(
    panels: dict[str, pd.DataFrame], fits: list[int]
) -> None:
    with_ebitda = {
        ticker: panel.assign(**{TargetVariable.EBITDA: 0.2 * panel[REVENUE]})
        for ticker, panel in panels.items()
    }
    revenue = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
    ebitda = ForecastTask(
        variable=TargetVariable.EBITDA, arm=TargetArm.REVENUE_SCALED_YOY, horizon=1
    )
    cache: FitLevels = {}
    test = pd.DataFrame({"ticker": list(panels), "origin_date": ORIGIN})

    for task in (revenue, ebitda):
        StatisticalForecaster(
            StatisticalModel.ETS, panels=with_ebitda, task=task, fits=cache
        ).predict(test)

    assert fits == [len(panels), len(panels)]


# The fewest quarters each model fits on, then one fewer; none for AutoARIMA.
@pytest.mark.parametrize(
    ("model", "reported", "missing"),
    [
        (StatisticalModel.ETS, 7, [False, False, False]),
        (StatisticalModel.ETS, 6, [False, False, True]),
        (StatisticalModel.THETA, 4, [False, False, False]),
        (StatisticalModel.THETA, 3, [False, False, True]),
        (StatisticalModel.AUTOARIMA, 1, [False, False, False]),
        (StatisticalModel.AUTOARIMA, 0, [False, False, True]),
    ],
)
def test_a_company_too_short_to_fit_is_a_missing_prediction_for_it_alone(
    panels: dict[str, pd.DataFrame],
    model: StatisticalModel,
    reported: int,
    missing: list[bool],
) -> None:
    listed_late = panels["CCC"]
    listing = ORIGIN - pd.offsets.QuarterEnd(reported - 1)
    listed_late[REVENUE] = listed_late[REVENUE].where(listed_late["date"].ge(listing))
    # At h = 4 the target's reference quarter is the origin, so it is defined.
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=4)
    forecaster = StatisticalForecaster(model, panels=panels, task=task)
    test = pd.DataFrame({"ticker": list(panels), "origin_date": ORIGIN})

    y_hat = forecaster.predict(test)["y_hat"]

    assert y_hat.isna().tolist() == missing


@pytest.mark.parametrize("model", [StatisticalModel.ETS, *FROZEN_ORDER_MODELS])
def test_a_series_ending_before_the_origin_is_forecast_past_the_origin(
    panels: dict[str, pd.DataFrame], model: StatisticalModel
) -> None:
    transformer = TargetTransformer(arm=TargetArm.LOG_DIFF4, horizon=1)
    unreported_origin = panels["AAA"]
    actual = transformer.make(unreported_origin[REVENUE]).iloc[QUARTERS.get_loc(ORIGIN)]
    unreported_origin.loc[unreported_origin["date"].eq(ORIGIN), REVENUE] = np.nan
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
    orders = (
        OrderSelection(panels, selection_origin=SELECTION_ORIGIN)
        if model in FROZEN_ORDER_MODELS
        else None
    )
    forecaster = StatisticalForecaster(model, panels=panels, task=task, orders=orders)

    y_hat = forecaster.predict(pd.DataFrame({"ticker": ["AAA"], "origin_date": ORIGIN}))

    np.testing.assert_allclose(y_hat["y_hat"], [actual], atol=1e-3)


def test_a_forecast_reads_no_quarter_after_its_origin(
    panels: dict[str, pd.DataFrame],
) -> None:
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF1, horizon=1)
    test = pd.DataFrame({"ticker": list(panels), "origin_date": ORIGIN})
    tenfold_after_origin = {
        ticker: panel.assign(**{
            REVENUE: panel[REVENUE].where(panel["date"].le(ORIGIN), panel[REVENUE] * 10)
        })
        for ticker, panel in panels.items()
    }

    y_hat, y_hat_after_change = (
        StatisticalForecaster(StatisticalModel.ETS, panels=shown, task=task).predict(
            test
        )
        for shown in (panels, tenfold_after_origin)
    )

    assert y_hat["y_hat"].notna().all()
    pd.testing.assert_frame_equal(y_hat, y_hat_after_change)


def test_the_harness_scores_every_row_under_both_protocols_from_shared_fits(
    panels: dict[str, pd.DataFrame], fits: list[int]
) -> None:
    harness = EvaluationHarness(
        settings=EvaluationSettings(
            n_origins=N_ORIGINS,
            calibration_window=CALIBRATION_WINDOW,
            interval_levels=LEVELS,
        )
    )
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
    cache: FitLevels = {}
    ets_for_fold = partial(
        StatisticalForecaster,
        StatisticalModel.ETS,
        panels=panels,
        task=task,
        fits=cache,
    )
    dataset = harness_features(panels, task)

    protocol_a = harness.evaluate(ets_for_fold(), dataset, panels=panels, task=task)
    protocol_b = harness.evaluate_new_companies(
        ets_for_fold, dataset, panels=panels, task=task
    )

    for evaluation in (protocol_a, *protocol_b):
        assert evaluation.scored["y_hat_scaled"].notna().all()
    # One fit per origin and history: Protocol B's full history reuses Protocol
    # A's. The first origin has 6 quarters, too few for ETS, so it has none.
    fitted_origins = N_ORIGINS + CALIBRATION_WINDOW - 1
    assert len(fits) == fitted_origins * len(protocol_b)


@pytest.fixture
def macro_driven_panels(panels: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """``panels`` with noisy revenue that follows GDP a quarter late.

    Returns:
        Panels whose SARIMAX fits give the regressors nonzero coefficients.
    """
    rng = np.random.default_rng(11)
    return {
        ticker: panel.assign(**{
            REVENUE: panel[REVENUE]
            * np.exp(
                0.05 * panel["gdp_yoy"].shift(1, fill_value=0.0)
                + rng.normal(0.0, 0.02, len(panel))
            )
        })
        for ticker, panel in panels.items()
    }


@pytest.mark.parametrize("model", FROZEN_ORDER_MODELS)
@pytest.mark.parametrize("horizon", HORIZONS)
def test_a_frozen_order_y_hat_is_the_arm_target_of_its_forecast_level(
    panels: dict[str, pd.DataFrame], model: StatisticalModel, horizon: int
) -> None:
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=horizon)
    sarimax = StatisticalForecaster(
        model,
        panels=panels,
        task=task,
        orders=OrderSelection(panels, selection_origin=SELECTION_ORIGIN),
    )
    test = pd.DataFrame({"ticker": list(panels), "origin_date": ORIGIN})

    y_hat = sarimax.predict(test)["y_hat"]

    transformer = TargetTransformer(arm=task.arm, horizon=horizon)
    actual = [
        transformer.make(panel[REVENUE]).iloc[QUARTERS.get_loc(ORIGIN)]
        for panel in panels.values()
    ]
    np.testing.assert_allclose(y_hat, actual, atol=1e-2)


@pytest.fixture
def arima_windows(monkeypatch: pytest.MonkeyPatch) -> list[np.ndarray]:
    fitted: list[np.ndarray] = []
    refit = ARIMA.fit

    def record_window(self: ARIMA, y: np.ndarray, X: np.ndarray | None = None) -> ARIMA:
        fitted.append(y.copy())
        return cast("ARIMA", refit(self, y, X=X))

    monkeypatch.setattr(ARIMA, "fit", record_window)
    return fitted


# Regressors lagged by h leave the first h quarters without a value.
@pytest.mark.parametrize("model", FROZEN_ORDER_MODELS)
def test_a_frozen_order_model_fits_once_per_origin_history_and_horizon(
    panels: dict[str, pd.DataFrame],
    arima_windows: list[np.ndarray],
    model: StatisticalModel,
) -> None:
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
    cache: FitLevels = {}
    orders = OrderSelection(panels, selection_origin=SELECTION_ORIGIN)
    test = pd.DataFrame({"ticker": list(panels), "origin_date": ORIGIN})

    for horizon in HORIZONS:
        forecaster = StatisticalForecaster(
            model,
            panels=panels,
            task=task.model_copy(update={"horizon": horizon}),
            orders=orders,
            fits=cache,
        )
        for _ in range(2):
            forecaster.predict(test)
            forecaster.predict(test, history=8)

    # The 16 quarters up to the origin, less those without regressors; and the last 8.
    per_company = [16 - horizon for horizon in HORIZONS] + [8] * len(HORIZONS)
    assert sorted(len(window) for window in arima_windows) == sorted(
        per_company * len(panels)
    )


@pytest.mark.parametrize("horizon", HORIZONS)
@pytest.mark.parametrize(
    ("origin", "history"), [(ORIGIN, None), (ORIGIN, 8), (None, None)]
)
def test_the_univariate_pair_refits_on_the_same_quarters(
    panels: dict[str, pd.DataFrame],
    arima_windows: list[np.ndarray],
    horizon: int,
    origin: pd.Timestamp | None,
    history: int | None,
) -> None:
    # The missing regressor removes the quarter that would use its lagged value.
    panel = panels["AAA"]
    panel.loc[panel["date"].eq(QUARTERS[8]), SARIMAX_REGRESSORS[0]] = np.nan
    orders = OrderSelection({"AAA": panel}, selection_origin=SELECTION_ORIGIN)
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=horizon)
    models = (
        StatisticalModel.SARIMAX_UNIVARIATE_ORDER,
        StatisticalModel.ARIMA_FROZEN_ORDER,
    )
    for model in models:
        forecaster = StatisticalForecaster(
            model, panels={"AAA": panel}, task=task, orders=orders
        )
        if origin is None:
            assert "AAA" in forecaster.final_fits()
        else:
            assert (
                forecaster
                .predict(
                    pd.DataFrame({"ticker": ["AAA"], "origin_date": origin}),
                    history=history,
                )["y_hat"]
                .notna()
                .all()
            )

    window = panel if origin is None else panel[panel["date"].le(origin)]
    if history is not None:
        window = window.tail(history)
    usable = window["date"].ge(QUARTERS[horizon]) & window["date"].ne(
        QUARTERS[8 + horizon]
    )
    expected = np.log(window.loc[usable, REVENUE].to_numpy())
    assert len(arima_windows) == len(models)
    for fitted in arima_windows:
        np.testing.assert_array_equal(fitted, expected)


@pytest.mark.parametrize("model", REGRESSION_MODELS)
@pytest.mark.parametrize("horizon", HORIZONS)
def test_a_regression_model_forecasts_every_horizon_from_the_origins_macro_values(
    macro_driven_panels: dict[str, pd.DataFrame],
    model: StatisticalModel,
    horizon: int,
) -> None:
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=horizon)
    test = pd.DataFrame({"ticker": list(macro_driven_panels), "origin_date": ORIGIN})
    orders = OrderSelection(macro_driven_panels, selection_origin=SELECTION_ORIGIN)
    macro_changed_at_origin = {
        ticker: panel.assign(**{
            name: panel[name].where(panel["date"].ne(ORIGIN), panel[name] + 5.0)
            for name in SARIMAX_REGRESSORS
        })
        for ticker, panel in macro_driven_panels.items()
    }

    y_hat, y_hat_after_change = (
        StatisticalForecaster(model, panels=shown, task=task, orders=orders).predict(
            test
        )["y_hat"]
        for shown in (macro_driven_panels, macro_changed_at_origin)
    )

    assert y_hat.notna().all()
    assert (y_hat != y_hat_after_change).all()


@pytest.mark.parametrize("horizon", HORIZONS)
def test_the_frozen_order_arima_reads_no_regressor(
    macro_driven_panels: dict[str, pd.DataFrame], horizon: int
) -> None:
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=horizon)
    test = pd.DataFrame({"ticker": list(macro_driven_panels), "origin_date": ORIGIN})
    orders = OrderSelection(macro_driven_panels, selection_origin=SELECTION_ORIGIN)
    rng = np.random.default_rng(13)
    macro_scrambled = {
        ticker: panel.assign(**{
            name: rng.normal(0.0, 5.0, len(panel)) for name in SARIMAX_REGRESSORS
        })
        for ticker, panel in macro_driven_panels.items()
    }

    y_hat, y_hat_after_change = (
        StatisticalForecaster(
            StatisticalModel.ARIMA_FROZEN_ORDER, panels=shown, task=task, orders=orders
        ).predict(test)
        for shown in (macro_driven_panels, macro_scrambled)
    )

    assert y_hat["y_hat"].notna().all()
    pd.testing.assert_frame_equal(y_hat, y_hat_after_change)


@pytest.mark.parametrize("model", FROZEN_ORDER_MODELS)
@pytest.mark.parametrize("horizon", HORIZONS)
def test_a_frozen_order_forecast_reads_no_quarter_after_its_origin(
    macro_driven_panels: dict[str, pd.DataFrame],
    model: StatisticalModel,
    horizon: int,
) -> None:
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=horizon)
    test = pd.DataFrame({"ticker": list(macro_driven_panels), "origin_date": ORIGIN})
    # The orders' own look-ahead is tested in test_sarimax.py.
    orders = OrderSelection(macro_driven_panels, selection_origin=SELECTION_ORIGIN)
    tenfold_after_origin = {
        ticker: panel.assign(**{
            column: panel[column].where(panel["date"].le(ORIGIN), panel[column] * 10)
            for column in (REVENUE, *SARIMAX_REGRESSORS)
        })
        for ticker, panel in macro_driven_panels.items()
    }

    y_hat, y_hat_after_change = (
        StatisticalForecaster(model, panels=shown, task=task, orders=orders).predict(
            test
        )
        for shown in (macro_driven_panels, tenfold_after_origin)
    )

    assert y_hat["y_hat"].notna().all()
    pd.testing.assert_frame_equal(y_hat, y_hat_after_change)


@pytest.mark.parametrize(
    ("model", "orders"),
    [
        (StatisticalModel.SARIMAX, None),
        (StatisticalModel.SARIMAX_UNIVARIATE_ORDER, None),
        (StatisticalModel.ARIMA_FROZEN_ORDER, None),
        (StatisticalModel.ETS, OrderSelection({}, selection_origin=ORIGIN)),
        (StatisticalModel.AUTOARIMA, OrderSelection({}, selection_origin=ORIGIN)),
    ],
)
def test_orders_are_given_to_the_frozen_order_models_alone(
    model: StatisticalModel, orders: OrderSelection | None
) -> None:
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)

    with pytest.raises(ValueError, match="orders"):
        StatisticalForecaster(model, panels={}, task=task, orders=orders)


@pytest.mark.parametrize("model", FROZEN_ORDER_MODELS)
def test_a_non_finite_forecast_is_a_missing_prediction(
    panels: dict[str, pd.DataFrame],
    monkeypatch: pytest.MonkeyPatch,
    model: StatisticalModel,
) -> None:
    def overflowing(
        _self: ARIMA, h: int, **_regressors: object
    ) -> dict[str, np.ndarray]:
        return {"mean": np.full(h, np.inf)}

    monkeypatch.setattr(ARIMA, "predict", overflowing)
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
    sarimax = StatisticalForecaster(
        model,
        panels=panels,
        task=task,
        orders=OrderSelection(panels, selection_origin=SELECTION_ORIGIN),
    )
    test = pd.DataFrame({"ticker": list(panels), "origin_date": ORIGIN})

    y_hat = sarimax.predict(test)["y_hat"]

    assert y_hat.isna().all()


@pytest.mark.parametrize("model", [StatisticalModel.ETS, StatisticalModel.AUTOARIMA])
def test_a_final_fit_forecasts_the_quarter_after_the_last_reported_one(
    panels: dict[str, pd.DataFrame], model: StatisticalModel
) -> None:
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
    forecaster = StatisticalForecaster(model, panels=panels, task=task)

    fits = cast("dict[str, ARIMA]", forecaster.final_fits())

    assert fits.keys() == panels.keys()
    # Exact seasonal growth: next quarter = a year earlier times a year's growth.
    next_quarter = [
        panel[REVENUE].iloc[-4] ** 2 / panel[REVENUE].iloc[-8]
        for panel in panels.values()
    ]
    forecast = [np.exp(fits[ticker].predict(h=1)["mean"][0]) for ticker in panels]
    np.testing.assert_allclose(forecast, next_quarter, rtol=1e-3)


@pytest.mark.parametrize(
    ("model", "regressors"),
    [
        (StatisticalModel.SARIMAX, len(SARIMAX_REGRESSORS)),
        (StatisticalModel.SARIMAX_UNIVARIATE_ORDER, len(SARIMAX_REGRESSORS)),
        (StatisticalModel.ARIMA_FROZEN_ORDER, 0),
    ],
)
def test_a_frozen_order_final_fit_refits_the_selected_order(
    panels: dict[str, pd.DataFrame], model: StatisticalModel, regressors: int
) -> None:
    orders = OrderSelection(panels, selection_origin=SELECTION_ORIGIN)
    forecaster = StatisticalForecaster(
        model,
        panels=panels,
        task=ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1),
        orders=orders,
    )

    fits = cast("dict[str, ARIMA]", forecaster.final_fits())

    assert fits.keys() == panels.keys()
    for ticker, fit in fits.items():
        selected = orders.order(ticker, model=model, variable=REVENUE, history=None)
        p, q, seasonal_p, seasonal_q, _, d, seasonal_d = fit.model_["arma"]
        assert selected.order == (p, d, q)
        assert selected.seasonal_order == (seasonal_p, seasonal_d, seasonal_q)
        assert sum(name.startswith("ex_") for name in fit.model_["coef"]) == regressors


def test_a_company_too_short_to_fit_has_no_final_fit(
    panels: dict[str, pd.DataFrame],
) -> None:
    listed_late = panels["CCC"]
    # Six reported quarters, one fewer than ETS fits on.
    listed_late[REVENUE] = listed_late[REVENUE].where(
        listed_late["date"].ge(QUARTERS[-6])
    )
    task = ForecastTask(variable=REVENUE, arm=TargetArm.LOG_DIFF4, horizon=1)
    ets = StatisticalForecaster(StatisticalModel.ETS, panels=panels, task=task)

    fits = ets.final_fits()

    assert fits.keys() == {"AAA", "BBB"}
