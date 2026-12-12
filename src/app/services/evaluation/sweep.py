from collections.abc import Callable, Iterator, Mapping
from functools import partial

import pandas as pd

from app.domain import Forecaster
from app.services.evaluation.harness import Evaluation, EvaluationHarness
from app.services.evaluation.models import ForecastTask


def evaluate_horizons(
    harness: EvaluationHarness,
    forecaster_for: Callable[[ForecastTask], Forecaster],
    datasets: Mapping[int, pd.DataFrame],
    *,
    panels: Mapping[str, pd.DataFrame],
    task: ForecastTask,
) -> Iterator[list[Evaluation]]:
    """Score each horizon of ``datasets``, one protocol per step.

    The factory builds a forecaster for the horizon's task and each new-company fold.

    Yields:
        Per horizon, Protocol A's evaluation, then Protocol B's per history.
    """
    for horizon, dataset in datasets.items():
        horizon_task = task.model_copy(update={"horizon": horizon})
        yield [
            harness.evaluate(
                forecaster_for(horizon_task), dataset, panels=panels, task=horizon_task
            )
        ]
        yield list(
            harness.evaluate_new_companies(
                partial(forecaster_for, horizon_task),
                dataset,
                panels=panels,
                task=horizon_task,
            )
        )
