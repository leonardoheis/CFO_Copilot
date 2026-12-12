from typing import Final

import numpy as np
from pydantic import BaseModel, ConfigDict
from scipy.stats import t as student_t

from app.services.evaluation.harness import Evaluation
from app.services.evaluation.metrics import diebold_mariano

_SIGNIFICANCE_LEVEL: Final = 0.05


class ErrorComparison(BaseModel):
    """One model's Protocol A errors against another's, on the same rows (R8)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rows: int
    missing: int
    mae: float
    against_mae: float
    against_missing: int
    change: float
    dm_statistic: float
    p_two_sided: float
    # Negative statistics favour the model: the chance its edge is noise.
    p_one_sided: float
    beats: bool


def compare_errors(
    evaluation: Evaluation,
    other: Evaluation,
) -> ErrorComparison:
    """Diebold-Mariano with HLN's correction, one-sided for the first model.

    Returns:
        Both pooled MAEs, the test, and whether the first model wins.
    """
    keys = ["ticker", "origin_date"]
    scored = evaluation.scored[[*keys, "y_scaled", "y_hat_scaled"]].merge(
        other.scored[keys].assign(baseline_scaled=other.scored["y_hat_scaled"]),
        on=keys,
        how="left",
        validate="one_to_one",
    )
    test = diebold_mariano(scored, horizon=evaluation.task.horizon)
    pooled = evaluation.metrics.pooled.iloc[0]
    mae = float(pooled["mae"])
    baseline = scored["baseline_scaled"]
    against_missing = int((~np.isfinite(baseline)).sum())
    against_mae = (
        np.nan
        if against_missing
        else float((baseline - scored["y_scaled"]).abs().mean())
    )
    # statsmodels' test is two-sided only; HLN's statistic is Student's t
    # with origins - 1 degrees of freedom.
    p_one_sided = float(student_t.cdf(test.statistic, df=test.origins - 1))
    return ErrorComparison(
        rows=int(pooled["rows"]),
        missing=int(pooled["missing"]),
        mae=mae,
        against_mae=against_mae,
        against_missing=against_missing,
        change=mae / against_mae - 1,
        dm_statistic=test.statistic,
        p_two_sided=test.p_value,
        p_one_sided=p_one_sided,
        beats=bool(mae < against_mae and p_one_sided < _SIGNIFICANCE_LEVEL),
    )
