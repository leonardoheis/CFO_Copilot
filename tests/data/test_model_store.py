from pathlib import Path
from typing import cast

import numpy as np
from statsforecast.models import ARIMA

from app.data import ModelStore
from app.domain import TargetVariable

REVENUE = TargetVariable.REVENUE


def test_a_saved_model_loads_back_and_forecasts_the_same(tmp_path: Path) -> None:
    rng = np.random.default_rng(3)
    fits = {
        ticker: ARIMA(order=(1, 1, 0), season_length=4, method="ML").fit(
            np.cumsum(rng.normal(0.0, 1.0, 20))
        )
        for ticker in ("AAA", "BBB")
    }
    store = ModelStore(directory=tmp_path)

    store.save(fits, notebook="nb03", family="arima", variable=REVENUE, horizon=2)
    loaded = cast(
        "dict[str, ARIMA]",
        store.load(notebook="nb03", family="arima", variable=REVENUE, horizon=2),
    )

    assert loaded.keys() == fits.keys()
    for ticker, fit in fits.items():
        np.testing.assert_array_equal(
            loaded[ticker].predict(h=4)["mean"], fit.predict(h=4)["mean"]
        )


def test_a_model_is_saved_under_the_master_plans_artifact_name(tmp_path: Path) -> None:
    store = ModelStore(directory=tmp_path)

    path = store.save({}, notebook="nb03", family="ets", variable=REVENUE, horizon=4)

    assert path == tmp_path / "nb03" / "model_ets_revenue_h4.joblib"
    assert path.is_file()
