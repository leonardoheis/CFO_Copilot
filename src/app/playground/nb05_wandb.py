"""NB05's section 8: every result to W&B, from saved results only (spec R12)."""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from itertools import product
from typing import Final

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure

from app.data import SweepStore
from app.domain import TARGET_VARIABLES, EvaluationProtocol, TargetVariable
from app.playground.nb04_pieces import PROTOCOLS
from app.playground.nb05_charts import (
    mae_by_history_figure,
    mae_by_horizon_figure,
    seeds_figure,
)
from app.playground.nb05_pieces import LSTM_ONE_OUT, OTHER_SEEDS
from app.services.evaluation import RunLog, RunProvenance, log_evaluation_run
from app.services.evaluation.reporting import METRIC_TABLES
from app.services.features import default_arm
from app.services.tracking import RunConfig, WandbTracker, run_name

CHOOSING: Final = "nb05-lstm-choosing"
SERVING_COST: Final = "nb05-serving-cost"
_BOTH_PROTOCOLS: Final = frozenset({
    *METRIC_TABLES,
    "coverage_reliability",
    "provenance",
    "frozen_settings",
    "piece_times",
})
# Spec R12's table: a run that lacks one of these is incomplete (A20).
EXPECTED: Final[dict[str, frozenset[str]]] = {
    "A": _BOTH_PROTOCOLS
    | {
        "mae_by_sector",
        "official_test",
        "errors_by_horizon",
        "mae_by_horizon",
        "seed_errors",
        "seeds",
        "training_times",
    },
    "B": _BOTH_PROTOCOLS
    | {
        "error_by_history",
        "errors_by_history",
        "mae_by_history",
        "reading_against_ets",
        "ets_checks",
        "groups_against_one_out",
        "held_out_groups",
    },
    CHOOSING: frozenset({
        "provenance",
        "grid_errors",
        "optuna_tries",
        "optuna_check",
        "nhits_decision",
        "same_seed",
        "protocol_b_rehearsal",
        "minutes",
    }),
    SERVING_COST: frozenset({
        "provenance",
        "serving_costs",
        "library_sizes",
        "training_times",
        "evaluation_times",
        "every_measurement",
    }),
}

type Tables = Mapping[str, pd.DataFrame]


@dataclass(frozen=True)
class _Recorded:
    """Log to a run, and keep the names of what was sent."""

    run: RunLog
    names: list[str]

    def log_table(self, name: str, table: pd.DataFrame) -> None:
        self.run.log_table(name, table)
        self.names.append(name)

    def log_figure(self, name: str, figure: Figure) -> None:
        self.run.log_figure(name, figure)
        self.names.append(name)


def _rows_of(
    table: pd.DataFrame, variable: TargetVariable, protocol: EvaluationProtocol
) -> pd.DataFrame:
    """Keep one target and protocol's rows; a table about neither stays whole.

    Returns:
        The rows.
    """
    for column, value in (("variable", variable.value), ("protocol", protocol)):
        if column in table:
            table = table[table[column].eq(value)]
    return table


@dataclass(frozen=True)
class WandbReport:
    """Send each W&B run once; ``marks`` remembers the finished ones."""

    tracker: WandbTracker
    marks: SweepStore
    provenance: RunProvenance
    config: RunConfig

    def _log_tables(self, log: RunLog, tables: Tables) -> None:
        log.log_table("provenance", pd.DataFrame([self.provenance.model_dump()]))
        for name, table in tables.items():
            log.log_table(name, table)

    def _send_target(
        self,
        variable: TargetVariable,
        protocol: EvaluationProtocol,
        metrics: Tables,
        tables: Tables,
    ) -> list[str]:
        of_run = {
            name: _rows_of(table, variable, protocol)
            for name, table in tables.items()
            if name in EXPECTED[protocol]
        }
        config = self.config.model_copy(
            update={
                "target_variable": variable.value,
                "target_transform": default_arm(variable).value,
                "protocol": protocol,
                "n_rows": len(_rows_of(tables["records"], variable, protocol)),
            }
        )
        title = f"{variable.value}, Protocol {protocol}"
        names: list[str] = []
        name = _evaluation_name(variable, protocol)
        with self.tracker.start_run(name, config, job_type="evaluation") as run:
            log = _Recorded(run, names)
            log_evaluation_run(
                log,
                metrics,
                variable=variable,
                protocol=protocol,
                table_only=(*OTHER_SEEDS, LSTM_ONE_OUT),
            )
            self._log_tables(log, of_run)
            if protocol == "A":
                log.log_figure(
                    "mae_by_horizon",
                    mae_by_horizon_figure(of_run["errors_by_horizon"], title=title),
                )
                log.log_figure(
                    "seeds", seeds_figure(of_run["seed_errors"], title=title)
                )
            else:
                log.log_figure(
                    "mae_by_history",
                    mae_by_history_figure(of_run["errors_by_history"], title=title),
                )
        plt.close("all")
        return names

    def send_targets(self, metrics: Tables, tables: Tables) -> dict[str, list[str]]:
        """Send one run per target and protocol, with its rows of ``tables``.

        ``tables["records"]`` only gives the number of stored rows.

        Returns:
            The names of what each run sent.
        """
        return {
            _evaluation_name(variable, protocol): self.marks.load_or_run(
                _evaluation_name(variable, protocol),
                partial(self._send_target, variable, protocol, metrics, tables),
            )
            for variable, protocol in product(TARGET_VARIABLES, PROTOCOLS)
        }

    def _send_tables(self, name: str, tables: Tables) -> list[str]:
        names: list[str] = []
        with self.tracker.start_run(name, self.config, job_type="report") as run:
            self._log_tables(_Recorded(run, names), tables)
        return names

    def send_tables(self, name: str, tables: Tables) -> dict[str, list[str]]:
        """Send one run that holds only tables.

        Returns:
            The names of what it sent.
        """
        sent = self.marks.load_or_run(name, partial(self._send_tables, name, tables))
        return {name: sent}


def _evaluation_name(variable: TargetVariable, protocol: EvaluationProtocol) -> str:
    return run_name(
        notebook="nb05", model="neural", variable=variable.value, protocol=protocol
    )


def missing_from_wandb(sent: Mapping[str, list[str]]) -> pd.DataFrame:
    """A20: compare what each run sent with the spec's table.

    Returns:
        One row per run, with the names it lacks.
    """
    expected = {
        _evaluation_name(variable, protocol): EXPECTED[protocol]
        for variable, protocol in product(TARGET_VARIABLES, PROTOCOLS)
    } | {name: EXPECTED[name] for name in (CHOOSING, SERVING_COST)}
    return pd.DataFrame([
        {
            "run": run,
            "sent": len(sent.get(run, [])),
            "missing": ", ".join(sorted(names - {*sent.get(run, [])})) or "none",
        }
        for run, names in expected.items()
    ])
