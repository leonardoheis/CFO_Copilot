import numpy as np
import pandas as pd
import pytest

from app.domain import TARGET_VARIABLES
from app.services.evaluation import (
    Baseline,
    BaselineForecaster,
    ErrorComparison,
    Evaluation,
    EvaluationError,
    EvaluationHarness,
    RunProvenance,
    against_reference_baseline,
    compare_errors,
    compare_with_records,
    holm_verdicts,
    point_metric_tables,
    two_sided_verdicts,
)
from tests.services.evaluation.conftest import TASK, comparisons_with, harness_features

FIVE_PERCENT = 0.05
PROVENANCE = RunProvenance(
    harness_version="nb02-v1.3.0",
    data_freeze="thesis_2026-10-30-0123456789ab",
    git_commit="0" * 40,
)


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


def test_holm_s_correction_matches_the_hand_worked_values() -> None:
    comparisons = {
        variable: ErrorComparison(
            rows=64,
            missing=0,
            mae=0.01,
            against_mae=0.02,
            against_missing=0,
            change=-0.5,
            dm_statistic=-2.0,
            p_two_sided=2 * p_one_sided,
            p_one_sided=p_one_sided,
            beats=True,
        )
        for variable, p_one_sided in zip(
            TARGET_VARIABLES, (0.01, 0.02, 0.03, 0.04), strict=True
        )
    }

    verdicts = holm_verdicts(comparisons)

    assert list(verdicts.index) == list(TARGET_VARIABLES)
    assert verdicts["p_holm"].tolist() == pytest.approx([0.04, 0.06, 0.06, 0.06])
    assert verdicts["beats"].tolist() == [True, False, False, False]


def test_a_lower_p_with_a_higher_error_does_not_beat() -> None:
    comparisons = {
        variable: ErrorComparison(
            rows=64,
            missing=0,
            mae=mae,
            against_mae=0.02,
            against_missing=0,
            change=mae / 0.02 - 1,
            dm_statistic=1.0,
            p_two_sided=0.002,
            p_one_sided=0.001,
            beats=False,
        )
        for variable, mae in zip(
            TARGET_VARIABLES, (0.03, 0.01, 0.01, 0.01), strict=True
        )
    }

    verdicts = holm_verdicts(comparisons)

    assert verdicts["p_holm"].lt(FIVE_PERCENT).all()
    assert verdicts["beats"].tolist() == [False, True, True, True]


def test_a_model_is_compared_with_the_baseline_its_rows_were_scored_against(
    growth_and_naive: tuple[Evaluation, Evaluation],
) -> None:
    _, naive = growth_and_naive
    scored = naive.scored
    baseline_mae = (scored["baseline_scaled"] - scored["y_scaled"]).abs().mean()

    comparison = against_reference_baseline(naive)

    assert comparison.mae == pytest.approx(naive.metrics.pooled.iloc[0]["mae"])
    assert comparison.against_mae == pytest.approx(baseline_mae)


def test_a_comparison_with_records_equals_one_with_their_evaluation(
    growth_and_naive: tuple[Evaluation, Evaluation],
) -> None:
    growth, naive = growth_and_naive
    records = naive.records(model="seasonal_naive", provenance=PROVENANCE)

    comparison = compare_with_records(growth, records)

    assert comparison == compare_errors(growth, naive)


def test_records_of_another_horizon_are_refused(
    growth_and_naive: tuple[Evaluation, Evaluation],
) -> None:
    growth, naive = growth_and_naive
    records = naive.records(model="seasonal_naive", provenance=PROVENANCE)
    another_horizon = records.assign(horizon=TASK.horizon + 1)

    with pytest.raises(EvaluationError, match="horizon"):
        compare_with_records(growth, another_horizon)


def test_a_voided_comparison_still_counts_among_the_four_targets() -> None:
    comparisons = {
        variable: ErrorComparison(
            rows=64,
            missing=0,
            mae=0.01,
            against_mae=0.02,
            against_missing=0,
            change=-0.5,
            dm_statistic=-2.0,
            p_two_sided=2 * p_one_sided,
            p_one_sided=p_one_sided,
            beats=True,
        )
        for variable, p_one_sided in zip(
            TARGET_VARIABLES, (0.01, np.nan, 0.03, 0.04), strict=True
        )
    }

    verdicts = holm_verdicts(comparisons)

    assert verdicts["p_holm"].tolist() == pytest.approx(
        [0.04, np.nan, 0.09, 0.09], nan_ok=True
    )
    assert verdicts["beats"].tolist() == [True, False, False, False]


def test_a_clear_loss_is_a_verdict_too() -> None:
    comparisons = comparisons_with((0.03, 0.01, 0.03, 0.01), (0.001, 0.001, 0.5, 0.5))

    verdicts = two_sided_verdicts(comparisons)

    assert list(verdicts.index) == list(TARGET_VARIABLES)
    assert verdicts["verdict"].tolist() == [
        "worse",
        "better",
        "no clear difference",
        "no clear difference",
    ]


def test_holm_corrects_the_two_sided_p() -> None:
    comparisons = comparisons_with((0.01,) * 4, (0.01, 0.02, 0.03, 0.04))

    verdicts = two_sided_verdicts(comparisons)

    assert verdicts["p_two_sided"].tolist() == [0.01, 0.02, 0.03, 0.04]
    assert verdicts["p_holm"].tolist() == pytest.approx([0.04, 0.06, 0.06, 0.06])
    assert verdicts["verdict"].tolist() == ["better"] + ["no clear difference"] * 3


def test_a_comparison_with_missing_forecasts_is_not_called_a_tie() -> None:
    comparisons = comparisons_with((0.01, np.nan, 0.01, 0.01), (0.01, np.nan, 0.5, 0.5))

    verdicts = two_sided_verdicts(comparisons)

    assert verdicts["verdict"].tolist()[:2] == ["better", "not tested"]
