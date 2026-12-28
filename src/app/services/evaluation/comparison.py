from collections.abc import Mapping
from typing import Final

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict
from scipy.stats import t as student_t
from statsmodels.stats.multitest import multipletests

from app.domain import TargetVariable
from app.services.evaluation.exceptions import EvaluationError
from app.services.evaluation.harness import KEYS, Evaluation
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
    return _compare_with_forecasts(evaluation, other.scored)


def against_reference_baseline(evaluation: Evaluation) -> ErrorComparison:
    """Compare a model with the reference the harness scored each row against.

    Returns:
        The model's errors against its baseline to beat, on the same rows.
    """
    reference = evaluation.scored.assign(
        y_hat_scaled=evaluation.scored["baseline_scaled"]
    )
    return compare_errors(evaluation, evaluation._replace(scored=reference))


def compare_with_records(
    evaluation: Evaluation, records: pd.DataFrame
) -> ErrorComparison:
    """``compare_errors`` against one stored model's Protocol A records.

    Returns:
        The comparison ``compare_errors`` gives with the records' evaluation.

    Raises:
        EvaluationError: The records are not one model's Protocol A records
            of the evaluation's target and horizon.
    """
    expected = {
        "variable": evaluation.task.variable,
        "horizon": evaluation.task.horizon,
        "protocol": "A",
    }
    for column, value in expected.items():
        found = set(records[column])
        if found != {value}:
            message = f"records hold {column} {sorted(found)}, not {value}"
            raise EvaluationError(message)
    models = set(records["model"])
    if len(models) != 1:
        message = f"records hold {len(models)} models, not one"
        raise EvaluationError(message)
    # A record repeats its forecast once per interval level.
    forecasts = records.drop_duplicates(KEYS)
    return _compare_with_forecasts(
        evaluation,
        forecasts.assign(origin_date=pd.to_datetime(forecasts["origin_date"])),
    )


def _compare_with_forecasts(
    evaluation: Evaluation, forecasts: pd.DataFrame
) -> ErrorComparison:
    scored = evaluation.scored[[*KEYS, "y_scaled", "y_hat_scaled"]].merge(
        forecasts[KEYS].assign(baseline_scaled=forecasts["y_hat_scaled"]),
        on=KEYS,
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


def holm_verdicts(
    comparisons: Mapping[TargetVariable, ErrorComparison],
) -> pd.DataFrame:
    """One registered test over its targets, with Holm's correction (spec R6).

    Returns:
        Per target: both MAEs, the one-sided p before and after Holm's
        correction, and whether the model beats: a lower MAE and a corrected
        p under 5 %.
    """
    verdicts = pd.DataFrame(
        [
            {
                "mae": comparison.mae,
                "against_mae": comparison.against_mae,
                "p_one_sided": comparison.p_one_sided,
            }
            for comparison in comparisons.values()
        ],
        index=pd.Index(list(comparisons), name="target"),
    )
    verdicts["p_holm"] = multipletests(verdicts["p_one_sided"], method="holm")[1]
    verdicts["beats"] = verdicts["mae"].lt(verdicts["against_mae"]) & verdicts[
        "p_holm"
    ].lt(_SIGNIFICANCE_LEVEL)
    return verdicts


def two_sided_verdicts(
    comparisons: Mapping[TargetVariable, ErrorComparison],
) -> pd.DataFrame:
    """Judge one official test in both directions (spec NB05 R6).

    Returns:
        Per target: both MAEs, the two-sided p before and after Holm's
        correction, and the verdict: ``better`` or ``worse`` if the corrected p
        is under 5 %, ``not tested`` if a forecast is missing.
    """
    tested = pd.DataFrame(
        [
            comparison.model_dump(include={"mae", "against_mae", "p_two_sided"})
            for comparison in comparisons.values()
        ],
        index=pd.Index(list(comparisons), name="target"),
    )
    p_holm = multipletests(tested["p_two_sided"], method="holm")[1]
    clear = p_holm < _SIGNIFICANCE_LEVEL
    lower = tested["mae"].lt(tested["against_mae"])
    return tested.assign(
        p_holm=p_holm,
        verdict=np.select(
            [np.isnan(p_holm), clear & lower, clear & ~lower],
            ["not tested", "better", "worse"],
            default="no clear difference",
        ),
    )
