import logging
from collections.abc import Iterable, Mapping
from typing import Final, Literal, Self

import numpy as np
import pandas as pd
import torch
from neuralforecast import NeuralForecast
from neuralforecast.losses.pytorch import MAE
from neuralforecast.models import LSTM

from app.data.dates import QUARTERS_PER_YEAR
from app.domain import TargetVariable
from app.services.evaluation import ForecastTask
from app.services.features.transforms import TargetFamily, target_family
from app.services.neural.sequences import company_sequence
from app.services.neural.settings import LstmSetting

# Otherwise every fit logs its seed and the devices it found.
for _library in ("pytorch_lightning", "lightning_fabric"):
    logging.getLogger(_library).setLevel(logging.WARNING)

type Device = Literal["gpu", "cpu"]

_NAME: Final = "lstm"
_QUARTER_COLUMNS: Final = tuple(
    f"quarter_{quarter}" for quarter in range(1, QUARTERS_PER_YEAR + 1)
)


def lstm_options(
    setting: LstmSetting,
    *,
    horizon: int,
    sectors: tuple[str, ...],
    seed: int,
    device: Device,
) -> dict[str, object]:
    """Name the library's options; the others keep their default (NB05 R5).

    Returns:
        The arguments of the library's ``LSTM``.
    """
    # One fit per horizon (NB05, decision 3): the quarters before h do not count.
    only_quarter_h = torch.zeros(horizon)
    only_quarter_h[-1] = 1.0
    return {
        "h": horizon,
        "input_size": setting.lookback,
        "encoder_hidden_size": setting.hidden_size,
        "learning_rate": setting.learning_rate,
        "max_steps": setting.steps,
        "random_seed": seed,
        "start_padding_enabled": True,
        "loss": MAE(horizon_weight=only_quarter_h),
        "stat_exog_list": list(sectors),
        "futr_exog_list": list(_QUARTER_COLUMNS),
        "alias": _NAME,
        "accelerator": device,
        "devices": 1,
        "logger": False,
        "enable_progress_bar": False,
        "enable_model_summary": False,
    }


def _with_quarter_columns(rows: pd.DataFrame) -> pd.DataFrame:
    quarter = rows["ds"].dt.quarter
    return rows.assign(**{
        column: quarter.eq(number).astype(float)
        for number, column in enumerate(_QUARTER_COLUMNS, start=1)
    })


class LstmForecaster:
    """One LSTM for every company, reading each one's own past (NB05 R3).

    Usage::

        forecaster = LstmForecaster(setting, panels=panels, task=task, seed=1,
                                    device="gpu")
        y_hat = forecaster.fit(train).predict(test, history=8)["y_hat"]
    """

    def __init__(
        self,
        setting: LstmSetting,
        *,
        panels: Mapping[str, pd.DataFrame],
        task: ForecastTask,
        seed: int,
        device: Device,
    ) -> None:
        self._task = task
        # Only what is read, so a saved fit is small and holds no macro data.
        read = list(dict.fromkeys(("date", TargetVariable.REVENUE, task.variable)))
        self._panels = {ticker: panel[read] for ticker, panel in panels.items()}
        self._sectors = pd.get_dummies(
            pd.Series({
                ticker: panel["sector"].iloc[0] for ticker, panel in panels.items()
            }),
            prefix="sector",
            dtype=float,
        )
        self._options = lstm_options(
            setting,
            horizon=task.horizon,
            sectors=tuple(self._sectors.columns),
            seed=seed,
            device=device,
        )
        self._model = NeuralForecast(models=[LSTM(**self._options)], freq="QE")

    def _sequences(
        self,
        tickers: Iterable[str],
        *,
        origin: pd.Timestamp,
        history: int | None = None,
    ) -> pd.DataFrame:
        return pd.concat(
            [
                company_sequence(
                    self._panels[ticker],
                    task=self._task,
                    origin=origin,
                    history=history,
                ).assign(unique_id=ticker)
                for ticker in tickers
            ],
            ignore_index=True,
        )

    def _sectors_of(self, tickers: Iterable[str]) -> pd.DataFrame:
        return self._sectors.loc[list(tickers)].rename_axis("unique_id").reset_index()

    def fit(self, train: pd.DataFrame, /) -> Self:
        """Train on the companies in ``train``, up to its latest target quarter.

        Returns:
            This forecaster.
        """
        tickers = sorted(train["ticker"].unique())
        # The harness fits one forecaster at every origin: start from scratch.
        self._model = NeuralForecast(models=[LSTM(**self._options)], freq="QE")
        self._model.fit(
            _with_quarter_columns(
                self._sequences(tickers, origin=train["target_date"].max())
            ),
            static_df=self._sectors_of(tickers),
        )
        # Training is over. Forecasts use the CPU: the deployed app has no GPU.
        network = self._model.models[0]
        network.trainer_kwargs["accelerator"] = "cpu"
        # The library leaves its last batch's scales on the GPU: without a GPU,
        # a saved fit that holds them cannot be opened.
        network.scaler.x_shift = network.scaler.x_shift.cpu()
        network.scaler.x_scale = network.scaler.x_scale.cpu()
        return self

    def predict(
        self, test: pd.DataFrame, /, *, history: int | None = None
    ) -> pd.DataFrame:
        """Forecast each row's company from its origin, one origin per call.

        Returns:
            ``y_hat`` indexed like ``test``; NaN for a company without a sequence.
        """
        (origin,) = test["origin_date"].unique()
        sequences = self._sequences(test["ticker"], origin=origin, history=history)
        if sequences.empty:
            return pd.DataFrame({"y_hat": np.nan}, index=test.index)
        read = sequences["unique_id"].unique()
        future = self._model.make_future_dataframe(sequences)
        forecasts = self._model.predict(
            _with_quarter_columns(sequences),
            static_df=self._sectors_of(read),
            futr_df=_with_quarter_columns(future),
        )
        y_hat = forecasts.groupby("unique_id")[_NAME].last()
        if target_family(self._task.variable) is TargetFamily.POSITIVE:
            # The network forecasts growth; the target is its change from today.
            y_hat -= sequences.groupby("unique_id")["y"].last()
        return pd.DataFrame({"y_hat": test["ticker"].map(y_hat)}, index=test.index)
