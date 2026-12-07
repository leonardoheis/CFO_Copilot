import pandas as pd
import pytest

from app.services.evaluation import (
    Baseline,
    BaselineForecaster,
    Evaluation,
    EvaluationHarness,
    evaluate_horizons,
)
from tests.services.evaluation.conftest import TASK, harness_features

HORIZONS = (1, 2)
# Protocol B's histories: the settings' four, then all of it.
HISTORIES = (8, 12, 20, 40, None)


@pytest.fixture
def steps(
    harness: EvaluationHarness, panels: dict[str, pd.DataFrame]
) -> list[list[Evaluation]]:
    """Score seasonal naive at h = 1 and 2, step by step.

    Returns:
        Each step's evaluations, in the order they were yielded.
    """
    datasets = {
        horizon: harness_features(panels, TASK.model_copy(update={"horizon": horizon}))
        for horizon in HORIZONS
    }
    naive = BaselineForecaster(Baseline.SEASONAL_NAIVE, panels=panels, task=TASK)
    return list(evaluate_horizons(harness, naive, datasets, panels=panels, task=TASK))


def test_each_horizon_is_scored_under_protocol_a_then_every_history(
    steps: list[list[Evaluation]],
) -> None:
    evaluations = [evaluation for step in steps for evaluation in step]

    assert [
        (evaluation.task.horizon, evaluation.protocol, evaluation.history)
        for evaluation in evaluations
    ] == [
        scored
        for horizon in HORIZONS
        for scored in [
            (horizon, "A", None),
            *((horizon, "B", history) for history in HISTORIES),
        ]
    ]


def test_each_protocol_at_each_horizon_is_one_step(
    steps: list[list[Evaluation]],
) -> None:
    protocols = [{evaluation.protocol for evaluation in step} for step in steps]

    assert protocols == [{"A"}, {"B"}] * len(HORIZONS)
