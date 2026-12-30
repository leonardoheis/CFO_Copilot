import pandas as pd

from app.domain import TargetVariable
from app.services.evaluation import ForecastTask
from app.services.features import TargetTransformer
from app.services.features.transforms import (
    TargetFamily,
    target_family,
    yoy_log_growth,
)


def company_sequence(
    panel: pd.DataFrame,
    *,
    task: ForecastTask,
    origin: pd.Timestamp,
    history: int | None = None,
) -> pd.DataFrame:
    """Build what the LSTM reads for one company standing at ``origin`` (NB05 R3).

    Returns:
        ``ds``, ``y`` and ``available_mask`` (0 where ``y`` repeats the last
        reported value), from the first value to the origin; empty without one.
    """
    # Cut before calculating, so no value outside the window can enter.
    known = panel[panel["date"].le(origin)]
    if history is not None:
        known = known.tail(history)
    values = known[task.variable]
    if target_family(task.variable) is TargetFamily.POSITIVE:
        # The target is a change of growth: it would hide today's growth.
        y = yoy_log_growth(values)
    else:
        targets = TargetTransformer(arm=task.arm, horizon=task.horizon).make(
            values, revenue=known[TargetVariable.REVENUE]
        )
        # From the quarter each was forecast in to the quarter it describes.
        y = targets.shift(task.horizon)
    sequence = pd.DataFrame({
        "ds": known["date"],
        "y": y.ffill(),
        "available_mask": y.notna().astype(int),
    })
    return sequence.dropna(subset=["y"]).reset_index(drop=True)
