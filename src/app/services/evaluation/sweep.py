from collections.abc import Iterator, Mapping
from typing import Protocol, Self

import pandas as pd

from app.domain import Forecaster
from app.services.evaluation.harness import Evaluation, EvaluationHarness
from app.services.evaluation.models import ForecastTask


class TaskForecaster(Forecaster, Protocol):
    """A forecaster that copies itself for another task or Protocol B fold."""

    def for_task(self, task: ForecastTask) -> Self: ...

    def for_fold(self) -> Self: ...


def evaluate_horizons(
    harness: EvaluationHarness,
    forecaster: TaskForecaster,
    datasets: Mapping[int, pd.DataFrame],
    *,
    panels: Mapping[str, pd.DataFrame],
    task: ForecastTask,
) -> Iterator[list[Evaluation]]:
    """Score ``forecaster`` at each horizon of ``datasets``, one protocol a step.

    Yields:
        Per horizon, Protocol A's evaluation, then Protocol B's per history.
    """
    for horizon, dataset in datasets.items():
        horizon_task = task.model_copy(update={"horizon": horizon})
        # Copies share the fits made so far, across horizons and folds.
        scored = forecaster.for_task(horizon_task)
        yield [harness.evaluate(scored, dataset, panels=panels, task=horizon_task)]
        yield list(
            harness.evaluate_new_companies(
                scored.for_fold, dataset, panels=panels, task=horizon_task
            )
        )
