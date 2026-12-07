import pandas as pd

KEYS = ["history", "horizon"]


def minimum_viable_history(
    model: pd.DataFrame, seasonal_naive: pd.DataFrame, *, histories: tuple[int, ...]
) -> int | None:
    """The fewest quarters a new company needs for ``model`` to be worth using (R7).

    Both tables are pooled Protocol B scores, one row per history and horizon;
    seasonal naive's rows name the horizons every history must pass (spec N4).

    Returns:
        The smallest of ``histories`` at which the model forecasts every row
        and matches seasonal naive's pooled MAE at every horizon; None if none.
    """
    scores = seasonal_naive[[*KEYS, "mae"]].merge(
        model[[*KEYS, "missing", "mae"]],
        on=KEYS,
        how="left",
        suffixes=("_seasonal_naive", ""),
        validate="one_to_one",
    )
    # A horizon the model has no score for is missing too: NaN passes neither test.
    viable = scores["missing"].eq(0) & scores["mae"].le(scores["mae_seasonal_naive"])
    viable_at_every_horizon = viable.groupby(scores["history"]).all()
    return next(
        (
            history
            for history in histories
            if viable_at_every_horizon.get(history, default=False)
        ),
        None,
    )
