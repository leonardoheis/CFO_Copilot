"""NB05's report tables and charts, built from a run's pieces (spec R4 to R13)."""

from collections.abc import Callable, Collection, Mapping
from functools import partial
from itertools import starmap
from pathlib import Path
from typing import Final

import joblib
import numpy as np
import pandas as pd

from app.domain import TARGET_VARIABLES, TargetVariable
from app.playground.nb04_pieces import Pieces
from app.playground.nb04_reports import KEYS, protocol_a
from app.playground.nb05_pieces import (
    LIGHTGBM_GROUPED,
    LSTM,
    LSTM_ONE_OUT,
    OTHER_SEEDS,
    SCORED_SEED,
    NeuralBench,
    Rehearsed,
    SettingErrors,
    origins_of,
)
from app.services.evaluation import (
    HELD_OUT_GROUPS,
    Baseline,
    ErrorComparison,
    Evaluation,
    EvaluationError,
    EvaluationSettings,
    ForecastTask,
    PieceKey,
    against_reference_baseline,
    compare_errors,
    holm_verdicts,
    two_sided_verdicts,
)
from app.services.neural import (
    CHOOSING_ORIGINS,
    FrozenSettings,
    LstmSetting,
    grid_is_too_small,
    is_close_loss,
    nhits_joins,
)
from app.services.statistical import StatisticalModel

BASELINE: Final = "baseline to beat"
ETS: Final = StatisticalModel.ETS.value
LIGHTGBM: Final = "lightgbm"
# R4: these read only the past of the company they forecast, so holding out one
# company or six gives the same forecast.
SAME_FORECAST_WITH_GROUPS: Final = frozenset({*StatisticalModel, *Baseline})
CHECKED_HISTORIES: Final = ("8", "12")
OUT_OF_MEMORY: Final = 137
NB04_AT_ONCE: Final = 8

type Cell = tuple[TargetVariable, int]
type Compare = Callable[[Evaluation], ErrorComparison]


def _history(evaluation: Evaluation) -> str:
    return str(evaluation.history or "all")


def _against_records(evaluation: Evaluation, records: pd.DataFrame) -> ErrorComparison:
    """Compare with one stored model, on exactly the same rows (A1).

    Returns:
        The comparison ``compare_errors`` gives.

    Raises:
        EvaluationError: The records are of several models, or of other rows.
    """
    task = evaluation.task
    history = records["history"]
    of_evaluation = records[
        records["variable"].eq(task.variable)
        & records["horizon"].eq(task.horizon)
        & records["protocol"].eq(evaluation.protocol)
        & (
            history.isna()
            if evaluation.history is None
            else history.eq(evaluation.history)
        )
    ]
    models = sorted(of_evaluation["model"].unique())
    if len(models) != 1:
        message = f"records hold the models {models}, not one"
        raise EvaluationError(message)
    # A record repeats its forecast once per interval level.
    stored = of_evaluation.drop_duplicates(KEYS)
    stored = stored.assign(origin_date=pd.to_datetime(stored["origin_date"]))
    both = evaluation.scored[[*KEYS, "y_scaled"]].merge(
        stored[[*KEYS, "y_scaled"]], on=KEYS, how="outer", suffixes=("", "_stored")
    )
    # A row that only one side has leaves a NaN, which is close to nothing.
    if not np.allclose(both["y_scaled"], both["y_scaled_stored"]):
        message = f"{models[0]}'s records are not the rows of {task}"
        raise EvaluationError(message)
    return compare_errors(evaluation, evaluation._replace(scored=stored))


def compare_lstm_with_records(
    evaluation: Evaluation, records: pd.DataFrame
) -> ErrorComparison:
    """Compare the LSTM with a stored model, where R4's table allows it (A7).

    Returns:
        The LSTM's errors against the stored model's, on the same rows.

    Raises:
        EvaluationError: In Protocol B, the stored model learned from other
            companies: it was trained on 59 of them, the LSTM on 54.
    """
    learned = sorted(set(records["model"]) - SAME_FORECAST_WITH_GROUPS)
    if evaluation.protocol == "B" and learned:
        message = f"Protocol B never compares the LSTM with NB04's {learned}"
        raise EvaluationError(message)
    return _against_records(evaluation, records)


def _cells(pieces: Pieces) -> list[Cell]:
    return list(
        dict.fromkeys(
            (key.variable, key.horizon) for key in pieces if key.model == LSTM
        )
    )


def official_test(pieces: Pieces, lightgbm_records: pd.DataFrame) -> pd.DataFrame:
    """R6 and A9: the LSTM against NB04's LightGBM, Protocol A, h = 1.

    Returns:
        One verdict per target.
    """
    verdicts = two_sided_verdicts({
        variable: compare_lstm_with_records(
            protocol_a(pieces, LSTM, variable, 1), lightgbm_records
        )
        for variable in TARGET_VARIABLES
    })
    return verdicts.rename_axis("variable").reset_index()


def errors_by_horizon(
    pieces: Pieces, stored: Mapping[str, pd.DataFrame]
) -> pd.DataFrame:
    """R10: Protocol A, the LSTM against each stored model and the baseline.

    Returns:
        One row per target, horizon and model it is compared with.
    """
    against: dict[str, Compare] = {
        **{
            model: partial(compare_lstm_with_records, records=records)
            for model, records in stored.items()
        },
        BASELINE: against_reference_baseline,
    }
    return pd.DataFrame([
        {
            "variable": variable.value,
            "horizon": horizon,
            "protocol": "A",
            "against": model,
            **compare(protocol_a(pieces, LSTM, variable, horizon)).model_dump(),
        }
        for variable, horizon in _cells(pieces)
        for model, compare in against.items()
    ])


def errors_by_history(pieces: Pieces, ets_records: pd.DataFrame) -> pd.DataFrame:
    """R10: Protocol B, the LSTM against what R4's table allows.

    Returns:
        One row per target, horizon, history and model it is compared with.
    """
    rows: list[dict[str, object]] = []
    for variable, horizon in _cells(pieces):
        lstm = pieces[PieceKey(LSTM, variable, horizon, "B")].evaluations
        grouped = pieces[PieceKey(LIGHTGBM_GROUPED, variable, horizon, "B")].evaluations
        for evaluation, lightgbm in zip(lstm, grouped, strict=True):
            compared = {
                LIGHTGBM_GROUPED: compare_errors(evaluation, lightgbm),
                ETS: compare_lstm_with_records(evaluation, ets_records),
                BASELINE: against_reference_baseline(evaluation),
            }
            rows.extend(
                {
                    "variable": variable.value,
                    "horizon": horizon,
                    "protocol": "B",
                    "history": _history(evaluation),
                    "against": model,
                    **comparison.model_dump(),
                }
                for model, comparison in compared.items()
            )
    return pd.DataFrame(rows)


def close_losses(by_history: pd.DataFrame) -> pd.DataFrame:
    """R4: the losses to ETS under 5 %, at 8 or 12 quarters of history.

    Returns:
        One row per such loss; empty if there is none.
    """
    checked = by_history[
        by_history["against"].eq(ETS) & by_history["history"].isin(CHECKED_HISTORIES)
    ]
    errors = zip(checked["mae"], checked["against_mae"], strict=True)
    close = list(starmap(is_close_loss, errors))
    return checked.loc[
        close, ["variable", "horizon", "history", "mae", "against_mae", "change"]
    ]


def _reading(mae: float, ets_mae: float, one_out_mae: float) -> str:
    if mae < ets_mae:
        return "lower, in spite of the groups"
    if not is_close_loss(mae, ets_mae):
        return "higher, and the groups are unlikely to explain it"
    if np.isnan(one_out_mae):
        return "higher by under 5 %, not checked"
    if one_out_mae < ets_mae:
        return "lower with one company at a time: the groups explained it"
    return "higher with one company at a time too"


def reading_against_ets(by_history: pd.DataFrame, checks: Pieces) -> pd.DataFrame:
    """R4 and A17: what each result against ETS lets us say.

    Returns:
        One row per target, horizon and history, with both results of a check.
    """
    one_out = {
        (key.variable.value, key.horizon, _history(evaluation)): float(
            evaluation.metrics.pooled["mae"].iloc[0]
        )
        for key, piece in checks.items()
        if key.model == LSTM_ONE_OUT
        for evaluation in piece.evaluations
    }
    against = by_history[by_history["against"].eq(ETS)]
    table = against[["variable", "horizon", "history"]].assign(
        lstm_mae=against["mae"],
        ets_mae=against["against_mae"],
        change=against["change"],
        lstm_one_out_mae=[
            one_out.get(cell, np.nan)
            for cell in zip(
                against["variable"], against["horizon"], against["history"], strict=True
            )
        ],
    )
    errors = zip(
        table["lstm_mae"], table["ets_mae"], table["lstm_one_out_mae"], strict=True
    )
    return table.assign(reading=list(starmap(_reading, errors))).reset_index(drop=True)


def groups_against_one_out(
    pieces: Pieces, lightgbm_records: pd.DataFrame
) -> pd.DataFrame:
    """R10: how much the groups changed LightGBM, against NB04's records.

    Returns:
        One row per target, horizon and history.
    """
    return pd.DataFrame([
        {
            "variable": key.variable.value,
            "horizon": key.horizon,
            "history": _history(evaluation),
            **_against_records(evaluation, lightgbm_records).model_dump(
                include={"mae", "against_mae", "change", "p_two_sided"}
            ),
        }
        for key, piece in pieces.items()
        if key.model == LIGHTGBM_GROUPED
        for evaluation in piece.evaluations
    ]).rename(columns={"mae": "groups_mae", "against_mae": "one_out_mae"})


def seed_errors(pieces: Pieces, by_horizon: pd.DataFrame) -> pd.DataFrame:
    """R7 and A11: each seed's MAE, and whether it moves less than the gap.

    Returns:
        One row per target and horizon.
    """
    seeds = {LSTM: SCORED_SEED, **OTHER_SEEDS}
    errors = pd.DataFrame([
        {
            "variable": variable.value,
            "horizon": horizon,
            "protocol": "A",
            **{
                f"seed_{seed}": float(
                    protocol_a(pieces, model, variable, horizon)
                    .metrics.pooled["mae"]
                    .iloc[0]
                )
                for model, seed in seeds.items()
            },
        }
        for variable, horizon in _cells(pieces)
    ])
    by_seed = errors[[f"seed_{seed}" for seed in seeds.values()]]
    lightgbm = by_horizon[by_horizon["against"].eq(LIGHTGBM)]
    table = errors.assign(
        range_of_seeds=by_seed.max(axis=1) - by_seed.min(axis=1)
    ).merge(
        lightgbm[["variable", "horizon", "against_mae"]].rename(
            columns={"against_mae": "lightgbm_mae"}
        ),
        how="inner",
        on=["variable", "horizon"],
        validate="one_to_one",
    )
    gap = (table[f"seed_{SCORED_SEED}"] - table["lightgbm_mae"]).abs()
    return table.assign(
        gap_to_lightgbm=gap,
        reading=np.where(
            table["range_of_seeds"].lt(gap),
            "the gap is larger than the seeds' range",
            "not solid: the seeds move more than the gap",
        ),
    )


def frozen_table(frozen: FrozenSettings) -> pd.DataFrame:
    """R10: the setting chosen for each target and horizon.

    Returns:
        One row per target and horizon.
    """
    return pd.DataFrame([
        {
            "variable": one.variable.value,
            "horizon": one.horizon,
            **one.setting.model_dump(),
            "mae_up_to_2015": one.mae,
        }
        for one in frozen.chosen
    ])


def _fits(key: PieceKey, task: ForecastTask, bench: NeuralBench) -> int:
    held_out_fits = len(bench.panels) if key.model == LSTM_ONE_OUT else HELD_OUT_GROUPS
    return origins_of(task, bench.settings) * (
        1 if key.protocol == "A" else held_out_fits
    )


def piece_times(
    pieces: Pieces,
    bench: NeuralBench,
    *,
    lstm_at_once: int,
    lightgbm_at_once: int,
) -> pd.DataFrame:
    """R12: how long each piece took, and under which conditions.

    Returns:
        One row per piece; ``continued`` marks a time that is incomplete.
    """
    return pd.DataFrame([
        {
            "model": key.model,
            "variable": key.variable.value,
            "horizon": key.horizon,
            "protocol": key.protocol,
            "minutes": piece.seconds / 60,
            "fits": _fits(key, piece.evaluations[0].task, bench),
            "device": "cpu" if key.model == LIGHTGBM_GROUPED else bench.device,
            "at_once": lightgbm_at_once
            if key.model == LIGHTGBM_GROUPED
            else lstm_at_once,
            "continued": bench.was_continued(key),
        }
        for key, piece in pieces.items()
    ])


def evaluation_times(times: pd.DataFrame) -> pd.DataFrame:
    """R13: each model and protocol's hours, without the continued pieces.

    Returns:
        The sum of the pieces' own times; ``pieces_timed`` says how many of
        ``pieces`` it covers.
    """
    whole = times.assign(
        hours=times["minutes"].where(~times["continued"]) / 60,
        timed=~times["continued"],
    )
    return whole.groupby(
        ["model", "protocol", "device", "at_once"], as_index=False
    ).agg(
        hours=("hours", "sum"),
        pieces_timed=("timed", "sum"),
        pieces=("timed", "size"),
    )


def hours_by_model(
    times: pd.DataFrame, nb04_folder: Path, tasks: Collection[ForecastTask]
) -> pd.DataFrame:
    """R13: ``evaluation_times`` and NB04's LightGBM, which ran Protocol A.

    Returns:
        One row per model and protocol.
    """
    seconds = [
        joblib.load(nb04_folder / f"{piece}.joblib").seconds
        for piece in (
            PieceKey(LIGHTGBM, task.variable, task.horizon, "A").name for task in tasks
        )
    ]
    nb04 = pd.DataFrame([
        {
            "model": LIGHTGBM,
            "protocol": "A",
            "device": "cpu",
            "at_once": NB04_AT_ONCE,
            "hours": sum(seconds) / 3600,
            "pieces_timed": len(seconds),
            "pieces": len(seconds),
        }
    ])
    return pd.concat([evaluation_times(times), nb04], ignore_index=True)


def rehearsal_costs(
    rehearsed: Rehearsed, bench: NeuralBench, *, at_once: int
) -> pd.DataFrame:
    """What Protocol B's rehearsal says about the full run's memory and disk.

    Returns:
        One row.
    """
    task = rehearsed.piece.evaluations[0].task
    fits = origins_of(task, bench.settings) * HELD_OUT_GROUPS
    return pd.DataFrame([
        {
            "minutes": rehearsed.piece.seconds / 60,
            "fits": fits,
            "continued": rehearsed.continued,
            "memory_gb_at_once": rehearsed.memory_mb * at_once / 1e3,
            "gpu_memory_gb_at_once": rehearsed.gpu_memory_mb * at_once / 1e3,
            "disk_mb_per_fit": rehearsed.disk_mb / fits,
        }
    ])


def full_run_estimate(
    grid_errors: Mapping[ForecastTask, SettingErrors],
    chosen: Mapping[ForecastTask, LstmSetting],
    settings: EvaluationSettings,
    *,
    at_once: int,
) -> pd.DataFrame:
    """The LSTM's hours, from what each chosen setting took per fit.

    Returns:
        One row per protocol, with its fits.
    """
    fits = pd.Series({task: origins_of(task, settings) for task in chosen})
    seconds = pd.Series({
        task: grid_errors[task][setting].seconds / CHOOSING_ORIGINS
        for task, setting in chosen.items()
    })
    one_model_hours = float((fits * seconds).sum()) / at_once / 3600
    models = {"A": 1 + len(OTHER_SEEDS), "B": HELD_OUT_GROUPS}
    return pd.DataFrame([
        {
            "protocol": protocol,
            "fits": int(fits.sum()) * times,
            "hours": one_model_hours * times,
        }
        for protocol, times in models.items()
    ])


def serving_costs(lines: Path) -> pd.DataFrame:
    """R13 and A18: what each saved model costs a server, from its 5 runs.

    Returns:
        Per model: the median times, the highest memory, and whether it fits.
    """
    measured = pd.read_json(lines, lines=True).reindex(
        columns=[
            "model",
            "start_seconds",
            "forecast_seconds",
            "peak_memory_mb",
            "model_mb",
            "exit_code",
        ]
    )
    by_model = measured.dropna(subset=["model"]).groupby("model")
    return by_model.agg(
        runs=("model", "size"),
        start_seconds=("start_seconds", "median"),
        forecast_seconds=("forecast_seconds", "median"),
        peak_memory_mb=("peak_memory_mb", "max"),
        model_mb=("model_mb", "max"),
        fits_in_2_gb=("exit_code", lambda codes: not codes.eq(OUT_OF_MEMORY).any()),
    ).reset_index()


def library_sizes(lines: Path) -> pd.DataFrame:
    """R13: the disk space of each image's libraries.

    Returns:
        One row per image, from its last measurement.
    """
    measured = pd.read_json(lines, lines=True).reindex(
        columns=["image", "libraries_bytes"]
    )
    last = measured.dropna().drop_duplicates("image", keep="last")
    return last.assign(libraries_gb=last["libraries_bytes"] / 1e9)[
        ["image", "libraries_gb"]
    ].reset_index(drop=True)


def nhits_table(comparisons: Mapping[TargetVariable, ErrorComparison]) -> pd.DataFrame:
    """R9 and A12: the LSTM against the baseline to beat, on 2016-2017.

    Returns:
        One row per target, with the decision they make together.
    """
    joins = nhits_joins(comparisons)
    return pd.DataFrame([
        {
            "variable": variable.value,
            "lstm_mae": comparison.mae,
            "baseline_mae": comparison.against_mae,
            "change": comparison.change,
            "lstm_is_lower": comparison.mae < comparison.against_mae,
            "decision": "NHITS joins" if joins else "NHITS does not join",
        }
        for variable, comparison in comparisons.items()
    ])


def optuna_table(comparisons: Mapping[TargetVariable, ErrorComparison]) -> pd.DataFrame:
    """R5 and A19: Optuna's best setting against the grid's, on 2016-2017.

    Returns:
        One row per target, with the verdict they give together.
    """
    too_small = grid_is_too_small(comparisons)
    return (
        holm_verdicts(comparisons)
        .rename(columns={"mae": "optuna_mae", "against_mae": "grid_mae"})
        .rename_axis("variable")
        .reset_index()
        .assign(verdict="grid too small" if too_small else "grid holds")
    )
