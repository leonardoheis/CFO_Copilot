import numpy as np
import pandas as pd
import pytest

from app.services.evaluation import (
    Baseline,
    BaselineForecaster,
    Evaluation,
    EvaluationHarness,
    compare_errors,
    point_metric_tables,
)
from tests.services.evaluation.conftest import TASK, harness_features

FIVE_PERCENT = 0.05


@pytest.fixture
def growth_and_naive(
    harness: EvaluationHarness, panels: dict[str, pd.DataFrame]
) -> tuple[Evaluation, Evaluation]:
    """Score the two seasonal baselines on panels that grow every year.

    Returns:
        Seasonal naive with growth, which errs less, then seasonal naive.
    """
    dataset = harness_features(panels)
    growth, naive = (
        harness.evaluate(
            BaselineForecaster(baseline, panels=panels, task=TASK),
            dataset,
            panels=panels,
            task=TASK,
        )
        for baseline in (Baseline.SEASONAL_NAIVE_GROWTH, Baseline.SEASONAL_NAIVE)
    )
    return growth, naive


def test_each_model_is_scored_by_its_pooled_mae(
    growth_and_naive: tuple[Evaluation, Evaluation],
) -> None:
    growth, naive = growth_and_naive

    comparison = compare_errors(growth, naive)

    assert comparison.mae == pytest.approx(growth.metrics.pooled.iloc[0]["mae"])
    assert comparison.against_mae == pytest.approx(naive.metrics.pooled.iloc[0]["mae"])
    assert comparison.change == pytest.approx(
        comparison.mae / comparison.against_mae - 1
    )


def test_the_one_sided_p_value_is_half_the_two_sided_when_the_model_errs_less(
    growth_and_naive: tuple[Evaluation, Evaluation],
) -> None:
    growth, naive = growth_and_naive

    comparison = compare_errors(growth, naive)

    assert comparison.dm_statistic < 0
    assert comparison.p_one_sided == pytest.approx(comparison.p_two_sided / 2)


def test_only_the_model_with_smaller_errors_can_beat_the_other(
    growth_and_naive: tuple[Evaluation, Evaluation],
) -> None:
    growth, naive = growth_and_naive

    comparison = compare_errors(growth, naive)

    assert comparison.p_one_sided < FIVE_PERCENT
    assert comparison.beats
    assert not compare_errors(naive, growth).beats


def test_smaller_errors_without_significance_do_not_beat(
    growth_and_naive: tuple[Evaluation, Evaluation],
) -> None:
    growth, naive = growth_and_naive

    reference = naive.scored.assign(y_hat_scaled=naive.scored["y_scaled"] + 1.0)
    first_origin = growth.scored["origin_date"].min()
    error = np.where(growth.scored["origin_date"].eq(first_origin), 0.0, 1.0)
    forecast = growth.scored["y_scaled"] + error
    scored = growth.scored.assign(y_hat_scaled=forecast, y_hat_level=np.exp(forecast))
    comparison = compare_errors(
        growth._replace(
            scored=scored, metrics=point_metric_tables(scored, variable=TASK.variable)
        ),
        naive._replace(scored=reference),
    )

    assert comparison.mae < comparison.against_mae
    assert comparison.p_one_sided > FIVE_PERCENT
    assert not comparison.beats


@pytest.mark.parametrize("unmatched", [False, True])
def test_a_missing_baseline_prediction_is_counted_and_voids_the_comparison(
    growth_and_naive: tuple[Evaluation, Evaluation], *, unmatched: bool
) -> None:
    growth, naive = growth_and_naive
    reference_rows = naive.scored.copy()
    first = reference_rows.index[0]
    if unmatched:
        reference_rows = reference_rows.drop(index=first)
    else:
        reference_rows.loc[first, "y_hat_scaled"] = np.nan

    result = compare_errors(growth, naive._replace(scored=reference_rows))

    assert result.against_missing == 1
    assert result.missing == 0
    assert result.mae == pytest.approx(growth.metrics.pooled.iloc[0]["mae"])
    assert np.isnan(result.against_mae)
    assert np.isnan(result.change)
    assert np.isnan(result.dm_statistic)
    assert np.isnan(result.p_two_sided)
    assert np.isnan(result.p_one_sided)
    assert not result.beats
