from typing import Final

import pandas as pd

# Demand, prices and the cost of money: one regressor per channel (spec N1).
SARIMAX_REGRESSORS: Final = ("gdp_yoy", "cpi_yoy", "fed_funds")


def lagged_regressors(
    panel: pd.DataFrame, *, quarters: pd.DatetimeIndex, horizon: int
) -> pd.DataFrame:
    """The SARIMAX regressors at each of ``quarters``, lagged by ``horizon`` (spec N2).

    Returns:
        One row per quarter, one column per regressor: the panel's values
        ``horizon`` quarters earlier, NaN before the panel's first quarter.
    """
    macro = panel.set_index("date")[list(SARIMAX_REGRESSORS)]
    return macro.reindex(quarters - pd.offsets.QuarterEnd(horizon)).set_axis(quarters)
