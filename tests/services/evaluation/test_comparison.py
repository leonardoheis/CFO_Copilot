import pandas as pd
import pytest

from app.services.evaluation import (
    Baseline,
    BaselineForecaster,
    Evaluation,
    EvaluationHarness,
    compare_errors,
)
from tests.services.evaluation.conftest import TASK, harness_features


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

    growth_beats = compare_errors(growth, naive, significance_level=1.0).beats
    naive_beats = compare_errors(naive, growth, significance_level=1.0).beats

    assert growth_beats
    assert not naive_beats


def test_smaller_errors_without_significance_do_not_beat(
    growth_and_naive: tuple[Evaluation, Evaluation],
) -> None:
    growth, naive = growth_and_naive

    comparison = compare_errors(growth, naive, significance_level=0.0)

    assert not comparison.beats
