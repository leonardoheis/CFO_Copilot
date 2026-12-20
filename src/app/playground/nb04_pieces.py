"""NB04's pieces: one model, target, horizon and protocol, run six at once."""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partial
from itertools import product
from pathlib import Path
from typing import Final, NamedTuple

import pandas as pd
from joblib import Parallel, delayed
from tqdm import tqdm

from app.data import SweepStore
from app.domain import EvaluationProtocol, TargetVariable
from app.services.evaluation import (
    Baseline,
    BaselineForecaster,
    Evaluation,
    EvaluationHarness,
    ForecastTask,
    RunProvenance,
)
from app.services.tabular import (
    Choice,
    ModelsConfig,
    TabularForecaster,
    TabularModel,
    Variant,
    explaining_variants,
    model_features,
)
from app.services.tabular.optuna_learner import OptunaLightGbmLearner

PROTOCOLS: Final[tuple[EvaluationProtocol, ...]] = ("A", "B")
REGISTERED: Final = tuple(Variant(model=model) for model in TabularModel)
LIGHTGBM: Final = Variant(model=TabularModel.LIGHTGBM)
SEASONAL_NAIVE: Final = Baseline.SEASONAL_NAIVE
OPTUNA: Final = "lightgbm_optuna"


class PieceKey(NamedTuple):
    model: str
    variable: TargetVariable
    horizon: int
    protocol: EvaluationProtocol

    @property
    def name(self) -> str:
        """The piece's file name in its sweep folder."""
        return f"{self.model}_{self.variable.value}_h{self.horizon}_{self.protocol}"


class Piece(NamedTuple):
    evaluations: list[Evaluation]
    # A worker is another process: a list shared with the notebook would stay
    # empty, so the settings each fit chose come back in the piece.
    choices: list[Choice]
    seconds: float


type PieceEvaluation = Callable[[list[Choice]], list[Evaluation]]
type PieceJobs = dict[PieceKey, PieceEvaluation]
type Pieces = dict[PieceKey, Piece]
type Datasets = Mapping[ForecastTask, pd.DataFrame]


@dataclass(frozen=True)
class Bench:
    """The harness, panels and models' values every piece is evaluated with."""

    harness: EvaluationHarness
    panels: Mapping[str, pd.DataFrame]
    config: ModelsConfig

    def evaluate_variant(
        self,
        variant: Variant,
        dataset: pd.DataFrame,
        task: ForecastTask,
        protocol: EvaluationProtocol,
        choices: list[Choice],
    ) -> list[Evaluation]:
        """Score a variant on its rows: Protocol A's one evaluation, or B's five.

        Returns:
            The evaluations, in the harness's order.
        """
        rows = variant.rows(dataset, panels=self.panels, task=task)
        scored_task = variant.task_for(task)
        if protocol == "A":
            forecaster = variant.forecaster(self.config, choices=choices)
            return [
                self.harness.evaluate(
                    forecaster, rows, panels=self.panels, task=scored_task
                )
            ]
        return list(
            self.harness.evaluate_new_companies(
                partial(variant.forecaster, self.config, choices=choices),
                rows,
                panels=self.panels,
                task=scored_task,
            )
        )

    def evaluate_seasonal_naive(
        self,
        dataset: pd.DataFrame,
        task: ForecastTask,
        protocol: EvaluationProtocol,
        _choices: list[Choice],
    ) -> list[Evaluation]:
        """Score seasonal naive on the same rows and origins as the models.

        Returns:
            The evaluations, in the harness's order.
        """
        forecaster = partial(
            BaselineForecaster, SEASONAL_NAIVE, panels=self.panels, task=task
        )
        if protocol == "A":
            return [
                self.harness.evaluate(
                    forecaster(), dataset, panels=self.panels, task=task
                )
            ]
        return list(
            self.harness.evaluate_new_companies(
                forecaster, dataset, panels=self.panels, task=task
            )
        )

    def evaluate_optuna(
        self, dataset: pd.DataFrame, task: ForecastTask, choices: list[Choice]
    ) -> list[Evaluation]:
        """Score pooled LightGBM tuned by Optuna, for spec R12's check only.

        Returns:
            Protocol A's evaluation.
        """
        learner = OptunaLightGbmLearner(
            model_features(), self.config.lightgbm, self.config.lightgbm_optuna_check
        )
        rows = LIGHTGBM.rows(dataset, panels=self.panels, task=task)
        forecaster = TabularForecaster(learner, choices=choices)
        return [self.harness.evaluate(forecaster, rows, panels=self.panels, task=task)]

    def run_jobs(self, datasets: Datasets) -> PieceJobs:
        """Every piece of a run over ``datasets``, the registered models first.

        Returns:
            The registered models under both protocols, seasonal naive under
            both, then R7's variants under Protocol A.
        """
        registered: PieceJobs = {
            PieceKey(variant.name, task.variable, task.horizon, protocol): partial(
                self.evaluate_variant, variant, dataset, task, protocol
            )
            for (task, dataset), variant, protocol in product(
                datasets.items(), REGISTERED, PROTOCOLS
            )
        }
        baselines: PieceJobs = {
            PieceKey(SEASONAL_NAIVE.value, task.variable, task.horizon, protocol): (
                partial(self.evaluate_seasonal_naive, dataset, task, protocol)
            )
            for (task, dataset), protocol in product(datasets.items(), PROTOCOLS)
        }
        variants: PieceJobs = {
            PieceKey(variant.name, task.variable, task.horizon, "A"): partial(
                self.evaluate_variant, variant, dataset, task, "A"
            )
            for task, dataset in datasets.items()
            for variant in explaining_variants(task.variable)
        }
        return registered | baselines | variants

    def optuna_check_jobs(self, datasets: Datasets) -> PieceJobs:
        """Spec R12's pieces: the registered LightGBM and its Optuna twin.

        Returns:
            Both models' Protocol A piece for every task in ``datasets``.
        """
        return {
            **{
                PieceKey(LIGHTGBM.name, task.variable, task.horizon, "A"): partial(
                    self.evaluate_variant, LIGHTGBM, dataset, task, "A"
                )
                for task, dataset in datasets.items()
            },
            **{
                PieceKey(OPTUNA, task.variable, task.horizon, "A"): partial(
                    self.evaluate_optuna, dataset, task
                )
                for task, dataset in datasets.items()
            },
        }


def run_piece(folder: Path, name: str, evaluate: PieceEvaluation) -> Piece:
    """Load a finished piece, or evaluate and save it.

    Returns:
        The piece, with the seconds it took when it was evaluated.
    """

    def timed() -> Piece:
        started = time.perf_counter()
        choices: list[Choice] = []
        evaluations = evaluate(choices)
        return Piece(evaluations, choices, time.perf_counter() - started)

    return SweepStore(directory=folder).load_or_run(name, timed)


def _run_named_piece(
    folder: Path, key: PieceKey, evaluate: PieceEvaluation
) -> tuple[PieceKey, Piece]:
    return key, run_piece(folder, key.name, evaluate)


def run_pieces(folder: Path, jobs: PieceJobs, *, n_jobs: int) -> Pieces:
    """Run ``jobs`` in ``n_jobs`` processes: a change of time, not of results.

    Returns:
        Each job's piece, in the order of ``jobs``.
    """
    # Unordered, so the bar counts every piece as it finishes, not only those
    # behind the slowest one still running.
    finished = Parallel(n_jobs=n_jobs, return_as="generator_unordered")(
        delayed(_run_named_piece)(folder, key, evaluate)
        for key, evaluate in jobs.items()
    )
    pieces = dict(tqdm(finished, total=len(jobs), desc=folder.name, unit="piece"))
    return {key: pieces[key] for key in jobs}


def run_records(pieces: Pieces, provenance: RunProvenance) -> pd.DataFrame:
    """Every model's records; NB02 already stored seasonal naive's.

    Returns:
        One record per test row and interval level.
    """
    return pd.concat(
        [
            evaluation.records(model=key.model, provenance=provenance)
            for key, piece in pieces.items()
            if key.model != SEASONAL_NAIVE
            for evaluation in piece.evaluations
        ],
        ignore_index=True,
    )
