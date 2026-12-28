from collections.abc import Mapping
from typing import Final

from app.domain import TargetVariable
from app.services.evaluation import ErrorComparison, holm_verdicts

# Spec NB05 fixes these before any LSTM error is read.
OPTUNA_WINS_TO_WIDEN: Final = 3
FAILED_TARGETS_FOR_NHITS: Final = 2
CLOSE_LOSS: Final = 0.05


def grid_is_too_small(comparisons: Mapping[TargetVariable, ErrorComparison]) -> bool:
    """Judge the grid's best settings by Optuna's, on 2016-2017 (spec NB05 R5).

    Returns:
        Whether Optuna errs less on three targets, and clearly less on one.
    """
    verdicts = holm_verdicts(comparisons)
    lower = verdicts["mae"].lt(verdicts["against_mae"])
    return bool(lower.sum() >= OPTUNA_WINS_TO_WIDEN and verdicts["beats"].any())


def nhits_joins(comparisons: Mapping[TargetVariable, ErrorComparison]) -> bool:
    """Judge the LSTM by the baseline to beat, on 2016-2017 (spec NB05 R9).

    Returns:
        Whether the LSTM fails to err less on two targets or more.
    """
    failed = [
        comparison
        for comparison in comparisons.values()
        if not comparison.mae < comparison.against_mae
    ]
    return len(failed) >= FAILED_TARGETS_FOR_NHITS


def is_close_loss(mae: float, ets_mae: float) -> bool:
    """Find a loss to ETS that the groups could explain (spec NB05 R4).

    Returns:
        Whether the error is above ETS's by less than 5 %.
    """
    return ets_mae < mae < ets_mae * (1 + CLOSE_LOSS)
