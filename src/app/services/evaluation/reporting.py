from collections.abc import Callable, Collection, Iterable, Mapping
from typing import Final, Protocol

import pandas as pd
from matplotlib.figure import Figure

from app.domain import EvaluationProtocol, TargetVariable
from app.services.evaluation.figures import (
    coverage_reliability_figure,
    error_by_history_figure,
    mae_by_sector_figure,
)
from app.services.evaluation.harness import Evaluation


class RunLog(Protocol):
    """Where a run's tables and figures go: a W&B run, or a test's fake."""

    def log_table(self, name: str, table: pd.DataFrame) -> None: ...

    def log_figure(self, name: str, figure: Figure) -> None: ...


METRIC_TABLES: Final[dict[str, Callable[[Evaluation], pd.DataFrame]]] = {
    "point_pooled": lambda evaluation: evaluation.metrics.pooled,
    "point_by_sector": lambda evaluation: evaluation.metrics.by_sector,
    "interval_pooled": lambda evaluation: evaluation.interval_metrics.pooled,
    "interval_by_sector": lambda evaluation: evaluation.interval_metrics.by_sector,
    "significance": lambda evaluation: pd.DataFrame([
        evaluation.significance.model_dump()
    ]),
}


def metric_tables(
    evaluations: Iterable[tuple[str, Evaluation]],
) -> dict[str, pd.DataFrame]:
    """Each metric table of every evaluation, labelled and stacked.

    Returns:
        The tables by name; each row names its model, target, horizon,
        protocol, history ("" in Protocol A, "all" for full history in B),
        and the selected baseline or "no complete baseline".
    """
    labelled: dict[str, list[pd.DataFrame]] = {name: [] for name in METRIC_TABLES}
    for model, evaluation in evaluations:
        labels = {
            "model": model,
            "variable": evaluation.task.variable.value,
            "horizon": evaluation.task.horizon,
            "protocol": evaluation.protocol,
            "baseline_to_beat": evaluation.reference_baseline or "no complete baseline",
            "history": ""
            if evaluation.protocol == "A"
            else str(evaluation.history or "all"),
        }
        for name, select in METRIC_TABLES.items():
            labelled[name].append(select(evaluation).assign(**labels))
    return {
        name: pd.concat(tables, ignore_index=True) for name, tables in labelled.items()
    }


def log_evaluation_run(
    run: RunLog,
    tables: Mapping[str, pd.DataFrame],
    *,
    variable: TargetVariable,
    protocol: EvaluationProtocol,
    table_only: Collection[str] = (),
) -> None:
    """Log one target and protocol's rows of ``tables``, with their figures.

    The figures leave out the ``table_only`` models: a panel each for NB04's
    variants would be unreadable.
    """
    title = f"{variable.value}, Protocol {protocol}"
    of_run = {
        name: table[
            table["variable"].eq(variable.value) & table["protocol"].eq(protocol)
        ]
        for name, table in tables.items()
    }
    for name, table in of_run.items():
        run.log_table(name, table)
    drawn = {
        name: table[~table["model"].isin(table_only)] for name, table in of_run.items()
    }
    run.log_figure(
        "coverage_reliability",
        coverage_reliability_figure(drawn["interval_pooled"], title=title),
    )
    if protocol == "A":
        run.log_figure(
            "mae_by_sector",
            mae_by_sector_figure(drawn["point_by_sector"], title=title),
        )
    else:
        run.log_figure(
            "error_by_history",
            error_by_history_figure(drawn["point_pooled"], title=title),
        )
