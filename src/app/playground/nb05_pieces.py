"""NB05's runs: every finished part is a file, so a stopped run continues."""

import hashlib
import time
from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Final, NamedTuple

import joblib
import numpy as np
import pandas as pd
import psutil
import torch
from joblib import Parallel, delayed
from tqdm import tqdm

from app.data import ModelStore, ResultsStore, SweepStore
from app.domain import (
    TARGET_VARIABLES,
    EvaluationProtocol,
    Forecaster,
    short_target_name,
)
from app.playground.nb04_pieces import (
    LIGHTGBM,
    Datasets,
    Piece,
    PieceJobs,
    Pieces,
    run_records,
)
from app.services.evaluation import (
    HELD_OUT_GROUPS,
    Evaluation,
    EvaluationError,
    EvaluationHarness,
    EvaluationSettings,
    ForecastTask,
    GroupedForecaster,
    PieceKey,
    RunProvenance,
    held_out_groups,
    protocol_a_splits,
)
from app.services.evaluation.leakage import LABEL_COLUMNS
from app.services.neural import (
    LAST_CHOOSING_TARGET,
    Device,
    FrozenSettings,
    LstmForecaster,
    LstmSetting,
    choosing_error,
)
from app.services.neural.optuna_search import optuna_errors
from app.services.tabular import Choice, ModelsConfig

LSTM: Final = "lstm"
LSTM_OPTUNA: Final = "lstm_optuna"
LSTM_ONE_OUT: Final = "lstm_one_out"
LIGHTGBM_GROUPED: Final = "lightgbm_grouped"
SCORED_SEED: Final = 1
OTHER_SEEDS: Final = {f"{LSTM}_seed_{seed}": seed for seed in (2, 3, 4, 5)}

type Factory = Callable[[], Forecaster]


class TimedError(NamedTuple):
    mae: float
    seconds: float


type SettingErrors = dict[LstmSetting, TimedError]


class Rehearsed(NamedTuple):
    """Protocol B's rehearsal and what it used."""

    piece: Piece
    continued: bool
    memory_mb: float
    gpu_memory_mb: float
    disk_mb: float


def _setting_name(setting: LstmSetting) -> str:
    return "_".join(str(value) for value in setting.model_dump().values())


def error_table(tried: Mapping[ForecastTask, SettingErrors]) -> pd.DataFrame:
    """List every setting tried, with its error and time.

    Returns:
        One row per target, horizon and setting, in the order they were tried.
    """
    return pd.DataFrame([
        {
            "variable": task.variable.value,
            "horizon": task.horizon,
            "order": order,
            **setting.model_dump(),
            **error._asdict(),
        }
        for task, errors in tried.items()
        for order, (setting, error) in enumerate(errors.items(), start=1)
    ])


def finished(folder: Path) -> int:
    """Count the finished parts saved in ``folder``.

    Returns:
        The number of files; 0 if nothing started.
    """
    return sum(1 for _ in folder.glob("*.joblib"))


def origins_of(task: ForecastTask, settings: EvaluationSettings) -> int:
    """Count the origins a run trains at: the scored ones and the calibration's.

    Returns:
        The number of fits of one Protocol A piece.
    """
    return settings.n_origins + settings.calibration_window + task.horizon - 1


@dataclass(frozen=True)
class NeuralBench:
    """What every NB05 run needs; its parts are saved under ``folder``."""

    settings: EvaluationSettings
    panels: Mapping[str, pd.DataFrame]
    config: ModelsConfig
    device: Device
    folder: Path

    @property
    def harness(self) -> EvaluationHarness:
        """NB02's harness, with this run's origins."""
        return EvaluationHarness(self.settings)

    def lstm(self, setting: LstmSetting, task: ForecastTask, seed: int) -> Forecaster:
        """Build an untrained LSTM.

        Returns:
            The forecaster.
        """
        return LstmForecaster(
            setting, panels=self.panels, task=task, seed=seed, device=self.device
        )

    def _timed_choosing_error(
        self, dataset: pd.DataFrame, task: ForecastTask, setting: LstmSetting
    ) -> TimedError:
        started = time.perf_counter()
        mae = choosing_error(self.lstm(setting, task, SCORED_SEED), dataset)
        return TimedError(mae, time.perf_counter() - started)

    def grid_errors(
        self, datasets: Datasets, grid: tuple[LstmSetting, ...], *, n_jobs: int
    ) -> dict[ForecastTask, SettingErrors]:
        """R5: every setting's error on targets up to 2015.

        Returns:
            Each target and horizon's errors, in the order of ``grid``.
        """
        names = {
            (task, setting): (
                f"{task.variable.value}_h{task.horizon}_{_setting_name(setting)}"
            )
            for task in datasets
            for setting in grid
        }
        runs = {
            name: partial(self._timed_choosing_error, datasets[task], task, setting)
            for (task, setting), name in names.items()
        }
        found = SweepStore(self.folder / "grid").run_all(runs, n_jobs=n_jobs)
        errors = dict(tqdm(found, total=len(runs), desc="grid", unit="setting"))
        return {
            task: {setting: errors[names[task, setting]] for setting in grid}
            for task in datasets
        }

    def _optuna_errors(
        self, dataset: pd.DataFrame, task: ForecastTask
    ) -> tuple[ForecastTask, SettingErrors]:
        folder = self.folder / "optuna" / task.variable.value
        # Optuna keeps only the errors; the time of each try is kept beside them.
        timed = SweepStore(folder / "timed")

        def timed_error(setting: LstmSetting) -> TimedError:
            return timed.load_or_run(
                _setting_name(setting),
                partial(self._timed_choosing_error, dataset, task, setting),
            )

        tried = optuna_errors(
            lambda setting: timed_error(setting).mae,
            search=self.config.lstm_optuna_check,
            tries=SweepStore(folder),
        )
        return task, {setting: timed_error(setting) for setting in tried}

    def optuna_searches(
        self, datasets: Datasets, *, n_jobs: int
    ) -> dict[ForecastTask, SettingErrors]:
        """R5's check: one search per target, ``n_jobs`` at a time.

        Returns:
            Every try's error, in the order they were made.
        """
        searches = Parallel(n_jobs=n_jobs, return_as="generator_unordered")(
            delayed(self._optuna_errors)(dataset, task)
            for task, dataset in datasets.items()
        )
        found = dict(tqdm(searches, total=len(datasets), desc="Optuna", unit="target"))
        return {task: found[task] for task in datasets}

    def _protocol_a(
        self,
        dataset: pd.DataFrame,
        task: ForecastTask,
        setting: LstmSetting,
        seed: int,
        _choices: list[Choice],
    ) -> list[Evaluation]:
        forecaster = self.lstm(setting, task, seed)
        return [
            self.harness.evaluate(forecaster, dataset, panels=self.panels, task=task)
        ]

    def _held_out(
        self,
        key: PieceKey,
        factory: Factory,
        rows: pd.DataFrame,
        task: ForecastTask,
        n_groups: int,
    ) -> list[Evaluation]:
        fits = self.folder / "fits" / key.name
        if finished(fits):
            self._continued_mark(key).touch()
        grouped = partial(
            GroupedForecaster,
            factory,
            groups=held_out_groups(self.panels, n_groups=n_groups),
            fits=SweepStore(fits),
        )
        return list(
            self.harness.evaluate_new_companies(
                grouped, rows, panels=self.panels, task=task
            )
        )

    def _continued_mark(self, key: PieceKey) -> Path:
        return self.folder / f"{key.name}.continued"

    def was_continued(self, key: PieceKey) -> bool:
        """Whether a piece was stopped, so its time covers its last session only.

        Returns:
            Whether an earlier session had saved some of its fits.
        """
        return self._continued_mark(key).exists()

    def _lstm_held_out(
        self,
        key: PieceKey,
        dataset: pd.DataFrame,
        task: ForecastTask,
        setting: LstmSetting,
        n_groups: int,
        _choices: list[Choice],
    ) -> list[Evaluation]:
        factory = partial(self.lstm, setting, task, SCORED_SEED)
        return self._held_out(key, factory, dataset, task, n_groups)

    def _lightgbm_held_out(
        self,
        key: PieceKey,
        dataset: pd.DataFrame,
        task: ForecastTask,
        n_groups: int,
        choices: list[Choice],
    ) -> list[Evaluation]:
        factory = partial(LIGHTGBM.forecaster, self.config, choices=choices)
        rows = LIGHTGBM.rows(dataset, panels=self.panels, task=task)
        return self._held_out(key, factory, rows, task, n_groups)

    def seen_companies_jobs(
        self,
        model: str,
        datasets: Datasets,
        settings: Mapping[ForecastTask, LstmSetting],
        *,
        seed: int = SCORED_SEED,
    ) -> PieceJobs:
        """Protocol A for one LSTM, under the name ``model``.

        Returns:
            One piece per target and horizon.
        """
        return {
            PieceKey(model, task.variable, task.horizon, "A"): partial(
                self._protocol_a, dataset, task, settings[task], seed
            )
            for task, dataset in datasets.items()
        }

    def new_companies_jobs(
        self,
        model: str,
        datasets: Datasets,
        settings: Mapping[ForecastTask, LstmSetting],
        *,
        n_groups: int,
    ) -> PieceJobs:
        """Protocol B for the LSTM, holding out ``n_groups`` groups in turn.

        Returns:
            One piece per target and horizon.
        """
        keys = {
            task: PieceKey(model, task.variable, task.horizon, "B") for task in datasets
        }
        return {
            key: partial(
                self._lstm_held_out,
                key,
                datasets[task],
                task,
                settings[task],
                n_groups,
            )
            for task, key in keys.items()
        }

    def lightgbm_jobs(self, datasets: Datasets, *, n_groups: int) -> PieceJobs:
        """R4: NB04's LightGBM on Protocol B, with the LSTM's groups.

        Returns:
            One piece per target and horizon.
        """
        keys = {
            task: PieceKey(LIGHTGBM_GROUPED, task.variable, task.horizon, "B")
            for task in datasets
        }
        return {
            key: partial(self._lightgbm_held_out, key, datasets[task], task, n_groups)
            for task, key in keys.items()
        }

    def _rehearse(
        self, key: PieceKey, evaluate: Callable[[list[Choice]], list[Evaluation]]
    ) -> Rehearsed:
        started = time.perf_counter()
        evaluations = evaluate([])
        seconds = time.perf_counter() - started
        fits = (self.folder / "fits" / key.name).glob("*.joblib")
        return Rehearsed(
            piece=Piece(evaluations, [], seconds),
            continued=self.was_continued(key),
            memory_mb=psutil.Process().memory_info().peak_wset / 1e6,
            gpu_memory_mb=torch.cuda.max_memory_reserved() / 1e6,
            disk_mb=sum(fit.stat().st_size for fit in fits) / 1e6,
        )

    def rehearse(self, jobs: PieceJobs) -> dict[PieceKey, Rehearsed]:
        """Run pieces in another process, one at a time, and measure them.

        Returns:
            Each piece, with the memory and disk it used.
        """
        runs = {
            f"rehearsed_{key.name}": partial(self._rehearse, key, evaluate)
            for key, evaluate in jobs.items()
        }
        found = dict(SweepStore(self.folder).run_all(runs, n_jobs=2))
        return {key: found[f"rehearsed_{key.name}"] for key in jobs}

    def _largest_gap(
        self, dataset: pd.DataFrame, task: ForecastTask, setting: LstmSetting
    ) -> float:
        old = dataset[dataset["target_date"].le(LAST_CHOOSING_TARGET)]
        (split,) = protocol_a_splits(old, 1)
        shown = old[split.test].drop(columns=list(LABEL_COLUMNS))
        first, second = (
            self
            .lstm(setting, task, SCORED_SEED)
            .fit(old[split.train])
            .predict(shown)["y_hat"]
            for _ in range(2)
        )
        return float((first - second).abs().max(skipna=False))

    def same_seed_gap(
        self, dataset: pd.DataFrame, task: ForecastTask, setting: LstmSetting
    ) -> float:
        """R7: train twice with the same seed, on targets up to 2015.

        Returns:
            The largest difference between the two sets of forecasts.
        """
        return SweepStore(self.folder).load_or_run(
            "same_seed_gap", partial(self._largest_gap, dataset, task, setting)
        )

    def final_fits(
        self, datasets: Datasets, frozen: FrozenSettings, store: ModelStore
    ) -> dict[ForecastTask, float]:
        """Train and save each final LSTM, one at a time, on every known quarter.

        Returns:
            The seconds each training took, those of earlier sessions included.
        """

        def fit_and_save(task: ForecastTask) -> float:
            forecaster = self.lstm(frozen.setting_for(task), task, SCORED_SEED)
            fitted, seconds = _timed_fit(forecaster, datasets[task])
            store.save(
                fitted,
                notebook="nb05",
                family=LSTM,
                variable=task.variable,
                horizon=task.horizon,
            )
            return seconds

        done = SweepStore(self.folder / "final_fits")
        return {
            task: done.load_or_run(
                f"{LSTM}_{task.variable.value}_h{task.horizon}",
                partial(fit_and_save, task),
            )
            for task in tqdm(datasets, desc="final fits", unit="fit")
        }

    def lightgbm_fit_seconds(
        self, datasets: Datasets, tasks: Iterable[ForecastTask]
    ) -> dict[ForecastTask, float]:
        """Time LightGBM's final fit, tuning included; NB04 already saved it.

        Returns:
            The seconds of each fit.
        """

        def fit_seconds(task: ForecastTask) -> float:
            rows = LIGHTGBM.rows(datasets[task], panels=self.panels, task=task)
            return _timed_fit(LIGHTGBM.forecaster(self.config, choices=[]), rows)[1]

        done = SweepStore(self.folder / "final_fits")
        return {
            task: done.load_or_run(
                f"{LIGHTGBM.name}_{task.variable.value}_h{task.horizon}",
                partial(fit_seconds, task),
            )
            for task in tasks
        }

    def save_serving_rows(self, datasets: Datasets, store: ModelStore) -> None:
        """R13: one company at the last origin, h = 1, that both models can read."""
        for task, dataset in datasets.items():
            if task.horizon == 1:
                rows = LIGHTGBM.rows(dataset, panels=self.panels, task=task)
                last = rows[rows["origin_date"].eq(rows["origin_date"].max())]
                fit = store.path_for(
                    notebook="nb05", family=LSTM, variable=task.variable, horizon=1
                )
                joblib.dump(
                    last.head(1).drop(columns=list(LABEL_COLUMNS)),
                    fit.with_name(f"row_{short_target_name(task.variable)}.joblib"),
                )


def store_once(
    store: ResultsStore, pieces: Pieces, provenance: RunProvenance
) -> pd.DataFrame:
    """Append a run's records, unless an earlier session did (R11, A15).

    Returns:
        The run's stored records.

    Raises:
        EvaluationError: The earlier records changed.
    """
    earlier = store.read()
    if provenance.run_id not in set(earlier["run_id"]):
        store.append(run_records(pieces, provenance))
        now = store.read()
        kept = now[now["run_id"].ne(provenance.run_id)]
        if _fingerprint(kept) != _fingerprint(earlier):
            message = "The earlier records changed"
            raise EvaluationError(message)
    return store.read(run_id=provenance.run_id)


def _fingerprint(records: pd.DataFrame) -> str:
    # Sorted, because the order rows are read back in is not part of them.
    hashes = np.sort(pd.util.hash_pandas_object(records, index=False).to_numpy())
    return hashlib.sha256(hashes.tobytes()).hexdigest()


def _timed_fit(forecaster: Forecaster, rows: pd.DataFrame) -> tuple[Forecaster, float]:
    known = rows[rows["y"].notna()]
    started = time.perf_counter()
    fitted = forecaster.fit(known)
    return fitted, time.perf_counter() - started


def _progress(steps: Mapping[str, tuple[int, int]]) -> pd.DataFrame:
    table = pd.DataFrame(steps, index=["finished", "total"]).T
    return table.assign(left=table["total"] - table["finished"])


def choosing_progress(folder: Path, *, settings: int, tries: int) -> pd.DataFrame:
    """R11: how much of sections 1 and 2 is finished.

    Returns:
        One row per step, with the parts finished and left.
    """
    targets = len(TARGET_VARIABLES)
    optuna = sum(
        finished(folder / "optuna" / variable.value) for variable in TARGET_VARIABLES
    )
    return _progress({
        "1. grid": (finished(folder / "grid"), settings),
        "1. Optuna's tries": (optuna, tries * targets),
        "1. and 2. comparisons on 2016-2017": (
            finished(folder / "decide"),
            2 * targets,
        ),
        "2. Protocol B, rehearsal": (len(list(folder.glob("rehearsed_*.joblib"))), 1),
        "2. same seed twice": (len(list(folder.glob("same_seed_gap.joblib"))), 1),
    })


def full_run_progress(
    folder: Path, tasks: Collection[ForecastTask], settings: EvaluationSettings
) -> pd.DataFrame:
    """R11: how much of sections 3, 6 and 8 is finished.

    Returns:
        One row per step, with the parts finished and left.
    """

    def saved(models: Iterable[str], protocol: EvaluationProtocol) -> int:
        keys = (
            PieceKey(model, task.variable, task.horizon, protocol)
            for model in models
            for task in tasks
        )
        return sum((folder / f"{key.name}.joblib").exists() for key in keys)

    lstm_fits = sum(
        finished(
            folder / "fits" / PieceKey(LSTM, task.variable, task.horizon, "B").name
        )
        for task in tasks
    )
    origins = sum(origins_of(task, settings) for task in tasks)
    targets = len(TARGET_VARIABLES)
    return _progress({
        "3. LSTM, Protocol A, five seeds": (
            saved((LSTM, *OTHER_SEEDS), "A"),
            (1 + len(OTHER_SEEDS)) * len(tasks),
        ),
        "3. LightGBM with groups": (saved((LIGHTGBM_GROUPED,), "B"), len(tasks)),
        "3. LSTM, Protocol B": (saved((LSTM,), "B"), len(tasks)),
        "3. its fits, until you delete them": (lstm_fits, origins * HELD_OUT_GROUPS),
        "6. final fits": (finished(folder / "final_fits"), len(tasks) + targets),
        "8. W&B runs": (finished(folder / "wandb"), 2 * targets + 2),
    })
