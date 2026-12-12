import pandas as pd
import pytest

from app.services.evaluation import (
    Baseline,
    BaselineForecaster,
    BaselineTargets,
    Evaluation,
    EvaluationHarness,
    ForecastTask,
    evaluate_horizons,
)
from tests.services.evaluation.conftest import (
    CALIBRATION_WINDOW,
    N_ORIGINS,
    TASK,
    SpyForecaster,
    harness_features,
)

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
    targets: BaselineTargets = {}
    return list(
        evaluate_horizons(
            harness,
            lambda task: BaselineForecaster(
                Baseline.SEASONAL_NAIVE, panels=panels, task=task, targets=targets
            ),
            datasets,
            panels=panels,
            task=TASK,
        )
    )


def test_a_forecaster_with_only_fit_and_predict_is_swept(
    harness: EvaluationHarness, panels: dict[str, pd.DataFrame]
) -> None:
    tasks = [TASK.model_copy(update={"horizon": horizon}) for horizon in HORIZONS]
    datasets = {task.horizon: harness_features(panels, task) for task in tasks}
    received: list[ForecastTask] = []

    def forecaster_for(task: ForecastTask) -> SpyForecaster:
        received.append(task)
        return SpyForecaster()

    steps = list(
        evaluate_horizons(harness, forecaster_for, datasets, panels=panels, task=TASK)
    )

    assert [{evaluation.protocol for evaluation in step} for step in steps] == [
        {"A"},
        {"B"},
    ] * len(HORIZONS)
    assert received == [
        task
        for task in tasks
        for _ in range(
            1 + len(panels) * (N_ORIGINS + CALIBRATION_WINDOW + task.horizon - 1)
        )
    ]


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
        for scored in (
            (horizon, "A", None),
            *((horizon, "B", history) for history in HISTORIES),
        )
    ]


def test_each_protocol_at_each_horizon_is_one_step(
    steps: list[list[Evaluation]],
) -> None:
    protocols = [{evaluation.protocol for evaluation in step} for step in steps]

    assert protocols == [{"A"}, {"B"}] * len(HORIZONS)
