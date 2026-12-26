"""NB04's report tables and figures, built from a run's pieces (spec R5, R7, R8)."""

from collections.abc import Mapping
from typing import Final

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from app.domain import TargetVariable
from app.playground.nb04_pieces import (
    LIGHTGBM,
    REGISTERED,
    SEASONAL_NAIVE,
    Pieces,
)
from app.services.evaluation import (
    Evaluation,
    PieceKey,
    compare_errors,
    minimum_viable_history,
)
from app.services.tabular import LightGbmSetting, TabularModel, explaining_variants

NEW_LISTINGS: Final = ("UNH", "UNP")
HISTORY_ORDER: Final = ["8", "12", "20", "40", "all"]
TECHNOLOGY: Final = "Technology"
COVERAGE_FROM: Final = pd.Timestamp("2024-03-31")
# How far from its last reported value a forecast may go, in past ranges.
FAR_OUTSIDE: Final = 10
REGISTERED_NAMES: Final = frozenset(variant.name for variant in REGISTERED)
KEYS: Final = ["ticker", "origin_date"]


def protocol_a(
    pieces: Pieces, model: str, variable: TargetVariable, horizon: int
) -> Evaluation:
    """One model's Protocol A evaluation.

    Returns:
        The piece's only evaluation.
    """
    return pieces[PieceKey(model, variable, horizon, "A")].evaluations[0]


def _cells(pieces: Pieces) -> list[tuple[TargetVariable, int]]:
    return list(dict.fromkeys((key.variable, key.horizon) for key in pieces))


def incomplete_pieces(pieces: Pieces) -> pd.DataFrame:
    """A1 and A2: evaluations with a missing prediction, or without UNH or UNP.

    Returns:
        One row per such evaluation; empty when every piece is complete.
    """
    completeness = pd.DataFrame([
        {
            **key._asdict(),
            "history": str(evaluation.history or ""),
            "missing": int(evaluation.metrics.pooled["missing"].iloc[0]),
            "new_listings_forecast": bool(
                evaluation.scored
                .loc[evaluation.scored["ticker"].isin(NEW_LISTINGS), "y_hat_scaled"]
                .notna()
                .all()
            ),
        }
        for key, piece in pieces.items()
        for evaluation in piece.evaluations
    ])
    return completeness.query("missing > 0 or not new_listings_forecast")


def sector_mae(pieces: Pieces, ets_records: pd.DataFrame) -> pd.DataFrame:
    """Protocol A's MAE by sector: the registered models, the baseline to beat
    on the same rows, and ETS on its own records.

    Returns:
        One column per target, horizon and model.
    """
    columns: dict[tuple[str, int, str], pd.Series] = {}
    for variable, horizon in _cells(pieces):
        for variant in REGISTERED:
            evaluation = protocol_a(pieces, variant.name, variable, horizon)
            by_sector = evaluation.metrics.by_sector.set_index("sector")["mae"]
            columns[variable.value, horizon, variant.name] = by_sector
        scored = protocol_a(pieces, LIGHTGBM.name, variable, horizon).scored
        reference_error = (scored["baseline_scaled"] - scored["y_scaled"]).abs()
        columns[variable.value, horizon, "baseline to beat"] = reference_error.groupby(
            scored["sector"], observed=True
        ).mean()
        ets = ets_records[
            ets_records["variable"].eq(variable) & ets_records["horizon"].eq(horizon)
        ].drop_duplicates(KEYS)
        if not ets.empty:
            ets_error = (ets["y_hat_scaled"] - ets["y_scaled"]).abs()
            columns[variable.value, horizon, "ets"] = ets_error.groupby(
                ets["sector"].astype(str)
            ).mean()
    return pd.DataFrame(columns).sort_index(axis=1)


def variants_beside_registered(pieces: Pieces) -> pd.DataFrame:
    """R7 and A5: every variant against its registered model, p descriptive (R6).

    Returns:
        One row per variant, target and horizon, plus the five macro shuffles'
        mean.
    """
    table = pd.DataFrame([
        {
            "variable": variable.value,
            "horizon": horizon,
            "registered": variant.model.value,
            "variant": variant.name,
            **compare_errors(
                protocol_a(pieces, variant.name, variable, horizon),
                protocol_a(pieces, variant.model.value, variable, horizon),
            ).model_dump(),
        }
        for variable, horizon in _cells(pieces)
        for variant in explaining_variants(variable)
    ])
    shuffle_means = (
        table[table["variant"].str.contains("macro_shuffled")]
        .groupby(["variable", "horizon", "registered"], as_index=False)[
            ["mae", "against_mae", "change"]
        ]
        .mean()
        .assign(variant=lambda means: means["registered"] + "_macro_shuffled_mean")
    )
    return pd.concat([table, shuffle_means], ignore_index=True).sort_values([
        "variable",
        "horizon",
        "registered",
        "variant",
    ])


def shrinkage_figures(pieces: Pieces) -> dict[str, Figure]:
    """R5: the λ LightGBM chose at each origin against its training rows.

    Returns:
        One figure per target, one series per horizon.
    """
    choices = pd.DataFrame([
        {
            "variable": key.variable.value,
            "horizon": key.horizon,
            "training_rows": choice.training_rows,
            "shrinkage": choice.setting.shrinkage,
        }
        for key, piece in pieces.items()
        if key.model == LIGHTGBM.name and key.protocol == "A"
        for choice in piece.choices
        if isinstance(choice.setting, LightGbmSetting)
    ])
    figures: dict[str, Figure] = {}
    for variable, of_variable in choices.groupby("variable"):
        figure, axis = plt.subplots(figsize=(7, 4))
        for horizon, of_horizon in of_variable.groupby("horizon"):
            axis.scatter(
                of_horizon["training_rows"],
                of_horizon["shrinkage"],
                label=f"h = {horizon}",
            )
        axis.set(
            title=f"LightGBM's λ per origin, {variable}",
            xlabel="training rows",
            ylabel="λ chosen",
        )
        axis.legend()
        figures[str(variable)] = figure
    return figures


def _protocol_b_scores(
    pieces: Pieces, model: str, variable: TargetVariable
) -> pd.DataFrame:
    return pd.concat(
        [
            evaluation.metrics.pooled.assign(
                history=evaluation.history, horizon=evaluation.task.horizon
            )
            for key, piece in pieces.items()
            if key.model == model and key.variable is variable and key.protocol == "B"
            for evaluation in piece.evaluations
        ],
        ignore_index=True,
    )


def viable_histories(pieces: Pieces, histories: tuple[int, ...]) -> pd.DataFrame:
    """NB03 R7: the fewest quarters at which a model matches seasonal naive.

    Returns:
        One row per registered model and target; "none" if no H qualifies.
    """
    variables = dict.fromkeys(variable for variable, _ in _cells(pieces))
    return pd.DataFrame([
        {
            "model": variant.name,
            "variable": variable.value,
            "minimum_viable_history": str(
                minimum_viable_history(
                    _protocol_b_scores(pieces, variant.name, variable),
                    _protocol_b_scores(pieces, SEASONAL_NAIVE, variable),
                    histories=histories,
                )
                or "none"
            ),
        }
        for variable in variables
        for variant in REGISTERED
    ])


def _widths(key: PieceKey, evaluation: Evaluation) -> pd.DataFrame:
    intervals = evaluation.intervals
    width = intervals["upper_scaled"] - intervals["lower_scaled"]
    return pd.DataFrame({
        "median_width": width.groupby(intervals["level"]).median(),
        "unbounded": width.isin([np.inf]).groupby(intervals["level"]).sum(),
        "mean_width": evaluation.interval_metrics.pooled.set_index("level")[
            "mean_width"
        ],
    }).assign(
        model=key.model,
        variable=key.variable.value,
        horizon=key.horizon,
        history=str(evaluation.history or "all"),
    )


def interval_widths(pieces: Pieces) -> pd.DataFrame:
    """NB02 A6: Protocol B's interval widths from H = 8 to the full history.

    ACI makes an interval unbounded where it asks for more than the
    calibration errors support, and one such interval makes the mean infinite;
    the median and the count keep the cell readable.

    Returns:
        One row per target, model, horizon and level; per H the median width,
        the unbounded intervals and the harness's mean width.
    """
    widths = pd.concat([
        _widths(key, evaluation).reset_index(names="level")
        for key, piece in pieces.items()
        if key.model in REGISTERED_NAMES and key.protocol == "B"
        for evaluation in piece.evaluations
    ])
    return widths.pivot_table(
        index=["variable", "model", "horizon", "level"],
        columns="history",
        values=["median_width", "unbounded", "mean_width"],
    ).reindex(columns=HISTORY_ORDER, level="history")


def _technology_coverage(evaluation: Evaluation) -> pd.Series:
    scored = evaluation.scored
    rows = scored[
        scored["sector"].eq(TECHNOLOGY) & scored["origin_date"].ge(COVERAGE_FROM)
    ]
    intervals = rows[[*KEYS, "y_scaled"]].merge(evaluation.intervals, on=KEYS)
    covered = intervals["y_scaled"].between(
        intervals["lower_scaled"], intervals["upper_scaled"]
    )
    return covered.groupby([intervals["level"], intervals["origin_date"]]).mean()


def technology_coverage(pieces: Pieces) -> pd.DataFrame:
    """NB02 R8: Technology revenue at h = 1, coverage per origin from 2024-Q1.

    Returns:
        One column per registered model and seasonal naive.
    """
    models = [*(variant.name for variant in REGISTERED), SEASONAL_NAIVE.value]
    return pd.DataFrame({
        model: _technology_coverage(
            protocol_a(pieces, model, TargetVariable.REVENUE, 1)
        )
        for model in models
    })


def _far_outside(
    key: PieceKey, evaluation: Evaluation, past: pd.DataFrame
) -> pd.DataFrame:
    scored = evaluation.scored.merge(past, on=KEYS, how="left")
    error = (scored["y_hat_scaled"] - scored["y_scaled"]).abs()
    outside = (scored["y_hat_level"] - scored["last_reported"]).abs() > (
        FAR_OUTSIDE * scored["past_range"]
    )
    return scored[outside].assign(
        **key._asdict(),
        history=str(evaluation.history or ""),
        share_of_cell_error=error[outside] / error.sum(),
    )


def far_forecasts(pieces: Pieces, panels: Mapping[str, pd.DataFrame]) -> pd.DataFrame:
    """R8: forecasts more than 10 past ranges from the last reported value.

    Returns:
        One row per such forecast, with its share of its cell's error.
    """
    variables = dict.fromkeys(variable for variable, _ in _cells(pieces))
    past = {
        variable: pd.concat([
            pd.DataFrame({
                "ticker": panel["ticker"],
                "origin_date": panel["date"],
                "last_reported": panel[variable].ffill(),
                "past_range": panel[variable].expanding().max()
                - panel[variable].expanding().min(),
            })
            for panel in panels.values()
        ])
        for variable in variables
    }
    return pd.concat([
        _far_outside(key, evaluation, past[key.variable])
        for key, piece in pieces.items()
        if key.model in REGISTERED_NAMES
        for evaluation in piece.evaluations
    ]).reindex(
        columns=[
            *PieceKey._fields,
            "history",
            *KEYS,
            "y_hat_level",
            "last_reported",
            "past_range",
            "share_of_cell_error",
        ]
    )


def unconverged_elasticnet(pieces: Pieces) -> pd.DataFrame:
    """R4: ElasticNet pieces with a fit that stopped before converging.

    Returns:
        One row per such piece, with its number of fits.
    """
    fits = pd.DataFrame([
        {
            **key._asdict(),
            "fits": len(piece.choices),
            "not_converged": sum(not choice.converged for choice in piece.choices),
        }
        for key, piece in pieces.items()
        if key.model == TabularModel.ELASTICNET
    ])
    return fits.query("not_converged > 0")


def chosen_settings(pieces: Pieces) -> pd.DataFrame:
    """Spec R13 and A12: the setting every fit chose, for W&B.

    Returns:
        One row per fit; the setting as text, which W&B tables accept.
    """
    return pd.DataFrame([
        {
            **key._asdict(),
            "variable": key.variable.value,
            "origin": choice.origin,
            "training_rows": choice.training_rows,
            "setting": str(choice.setting),
            "converged": choice.converged,
        }
        for key, piece in pieces.items()
        for choice in piece.choices
    ])
