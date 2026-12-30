import pytest

from app.services.neural import grid_is_too_small, is_close_loss, nhits_joins
from tests.services.evaluation.conftest import OTHER_MAE, comparisons_with

LOWER, EQUAL, HIGHER = 0.01, OTHER_MAE, 0.03
CLEAR, UNCLEAR = (0.001,) * 4, (0.4,) * 4


@pytest.mark.parametrize(
    ("maes", "joins"),
    [
        ((LOWER, LOWER, LOWER, LOWER), False),
        ((HIGHER, LOWER, LOWER, LOWER), False),
        ((HIGHER, HIGHER, LOWER, LOWER), True),
        ((HIGHER, EQUAL, LOWER, LOWER), True),
    ],
)
def test_nhits_joins_when_two_targets_do_not_beat_the_baseline(
    maes: tuple[float, ...], *, joins: bool
) -> None:
    comparisons = comparisons_with(maes, UNCLEAR)

    decision = nhits_joins(comparisons)

    assert decision is joins


@pytest.mark.parametrize(
    ("maes", "p_values", "too_small"),
    [
        ((LOWER, LOWER, LOWER, HIGHER), CLEAR, True),
        ((LOWER, LOWER, LOWER, HIGHER), UNCLEAR, False),
        ((LOWER, LOWER, HIGHER, HIGHER), CLEAR, False),
        ((LOWER, LOWER, EQUAL, HIGHER), CLEAR, False),
    ],
)
def test_the_grid_is_too_small_when_optuna_wins_three_targets_and_one_clearly(
    maes: tuple[float, ...], p_values: tuple[float, ...], *, too_small: bool
) -> None:
    comparisons = comparisons_with(maes, p_values)

    decision = grid_is_too_small(comparisons)

    assert decision is too_small


@pytest.mark.parametrize(
    ("change", "close"),
    [(0.049, True), (0.05, False), (0.0, False), (-0.01, False)],
)
def test_a_close_loss_is_above_ets_by_less_than_five_per_cent(
    change: float, *, close: bool
) -> None:
    mae = OTHER_MAE * (1 + change)

    decision = is_close_loss(mae, OTHER_MAE)

    assert decision is close
