from typing import NamedTuple

import pandas as pd

from app.domain import TargetVariable
from app.services.features.transforms import TargetFamily, log_level, target_family


class FittingSeries(NamedTuple):
    """One company's series as a fit sees it, and how many quarters were filled."""

    values: pd.Series
    filled: int


def fitting_series(
    panel: pd.DataFrame,
    *,
    variable: TargetVariable,
    origin: pd.Timestamp,
    history: int | None = None,
) -> FittingSeries:
    """The reported quarters a fit at ``origin`` may use, gaps filled (spec R2, R3).

    Returns:
        The series on the fitted scale (log revenue, signed levels) from the
        first to the last reported quarter in the last ``history`` quarters up
        to ``origin``, and the number of interior quarters filled linearly.
    """
    known = panel[panel["date"].le(origin)]
    window = known if history is None else known.tail(history)
    levels = pd.Series(
        window[variable].to_numpy(dtype=float), index=pd.DatetimeIndex(window["date"])
    )
    fitted_scale = (
        log_level(levels)
        if target_family(variable) is TargetFamily.POSITIVE
        else levels
    )
    values = fitted_scale.interpolate(limit_area="inside").dropna()
    return FittingSeries(values, len(values) - int(fitted_scale.count()))
