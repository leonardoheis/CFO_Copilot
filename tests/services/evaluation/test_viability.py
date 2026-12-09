import pandas as pd

from app.services.evaluation import minimum_viable_history

HISTORIES = (8, 12, 20, 40)
HORIZONS = (1, 2, 3, 4)
SEASONAL_NAIVE_MAE = 0.10
HORIZON_WITH_MISSING = 3


def pooled(
    mae: dict[int, float], missing: dict[int, int] | None = None
) -> pd.DataFrame:
    """A pooled Protocol B table: one row per history and horizon.

    Returns:
        ``mae[history]`` at every horizon, and ``missing[history]`` predictions
        missing at one horizon alone.
    """
    missing = missing or {}
    return pd.DataFrame([
        {
            "history": history,
            "horizon": horizon,
            "missing": missing.get(history, 0)
            if horizon == HORIZON_WITH_MISSING
            else 0,
            "mae": value,
        }
        for history, value in mae.items()
        for horizon in HORIZONS
    ])


SEASONAL_NAIVE = pooled(dict.fromkeys(HISTORIES, SEASONAL_NAIVE_MAE))


def test_the_smallest_history_matching_seasonal_naive_at_every_horizon_is_viable() -> (
    None
):
    model = pooled({8: 0.11, 12: 0.10, 20: 0.09, 40: 0.08})

    viable = minimum_viable_history(model, SEASONAL_NAIVE, histories=HISTORIES)

    assert viable == HISTORIES[1]


def test_one_horizon_worse_than_seasonal_naive_disqualifies_a_history() -> None:
    model = pooled(dict.fromkeys(HISTORIES, 0.09))
    model.loc[model["history"].eq(8) & model["horizon"].eq(4), "mae"] = 0.11

    viable = minimum_viable_history(model, SEASONAL_NAIVE, histories=HISTORIES)

    assert viable == HISTORIES[1]


def test_a_missing_prediction_at_one_horizon_disqualifies_a_history() -> None:
    model = pooled(dict.fromkeys(HISTORIES, 0.09), missing={8: 1})

    viable = minimum_viable_history(model, SEASONAL_NAIVE, histories=HISTORIES)

    assert viable == HISTORIES[1]


def test_a_history_without_scores_is_not_viable() -> None:
    model = pooled({12: 0.09, 20: 0.09, 40: 0.09})

    viable = minimum_viable_history(model, SEASONAL_NAIVE, histories=HISTORIES)

    assert viable == HISTORIES[1]


def test_a_history_without_seasonal_naive_scores_is_not_viable() -> None:
    model = pooled(dict.fromkeys(HISTORIES, 0.09))
    seasonal_naive = SEASONAL_NAIVE[SEASONAL_NAIVE["history"].ne(8)]

    viable = minimum_viable_history(model, seasonal_naive, histories=HISTORIES)

    assert viable == HISTORIES[1]


def test_a_horizon_without_scores_disqualifies_a_history() -> None:
    model = pooled(dict.fromkeys(HISTORIES, 0.09))
    model = model[~(model["history"].eq(8) & model["horizon"].eq(4))]

    viable = minimum_viable_history(model, SEASONAL_NAIVE, histories=HISTORIES)

    assert viable == HISTORIES[1]


def test_no_viable_history_is_none() -> None:
    model = pooled(dict.fromkeys(HISTORIES, 0.11))

    viable = minimum_viable_history(model, SEASONAL_NAIVE, histories=HISTORIES)

    assert viable is None
