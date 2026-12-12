import pandas as pd
import pytest
from matplotlib.figure import Figure

from app.domain import EvaluationProtocol
from app.services.evaluation import (
    Baseline,
    BaselineForecaster,
    BaselineTargets,
    EvaluationHarness,
    evaluate_horizons,
    log_evaluation_run,
    metric_tables,
)
from tests.services.evaluation.conftest import REVENUE, TASK, harness_features

TABLE_NAMES = {
    "point_pooled",
    "point_by_sector",
    "interval_pooled",
    "interval_by_sector",
    "significance",
}


class FakeRun:
    """Remembers what was logged, by name."""

    def __init__(self) -> None:
        self.tables: dict[str, pd.DataFrame] = {}
        self.figures: list[str] = []

    def log_table(self, name: str, table: pd.DataFrame) -> None:
        self.tables[name] = table

    def log_figure(self, name: str, _figure: Figure) -> None:
        self.figures.append(name)


@pytest.fixture
def tables(
    harness: EvaluationHarness, panels: dict[str, pd.DataFrame]
) -> dict[str, pd.DataFrame]:
    """Label seasonal naive's metric tables at h = 1, both protocols.

    Returns:
        The labelled tables by name.
    """
    targets: BaselineTargets = {}
    steps = evaluate_horizons(
        harness,
        lambda task: BaselineForecaster(
            Baseline.SEASONAL_NAIVE, panels=panels, task=task, targets=targets
        ),
        {1: harness_features(panels)},
        panels=panels,
        task=TASK,
    )
    return metric_tables(
        ("seasonal_naive", evaluation) for step in steps for evaluation in step
    )


def test_every_table_row_names_its_model_target_horizon_protocol_and_history(
    tables: dict[str, pd.DataFrame],
) -> None:
    names = tables.keys()

    assert names == TABLE_NAMES
    labels = tables["point_pooled"][
        ["model", "variable", "horizon", "protocol", "history"]
    ]
    assert labels.to_numpy().tolist() == [
        ["seasonal_naive", REVENUE.value, 1, protocol, history]
        for protocol, history in (
            ("A", ""),
            ("B", "8"),
            ("B", "12"),
            ("B", "20"),
            ("B", "40"),
            ("B", "all"),
        )
    ]


@pytest.mark.parametrize(
    ("protocol", "figures"),
    [
        ("A", ["coverage_reliability", "mae_by_sector"]),
        ("B", ["coverage_reliability", "error_by_history"]),
    ],
)
def test_a_run_logs_its_protocols_tables_and_figures(
    tables: dict[str, pd.DataFrame],
    protocol: EvaluationProtocol,
    figures: list[str],
) -> None:
    run = FakeRun()

    log_evaluation_run(run, tables, variable=REVENUE, protocol=protocol)

    assert run.tables.keys() == TABLE_NAMES
    for table in run.tables.values():
        assert table["protocol"].eq(protocol).all()
    assert run.figures == figures
