import numpy as np
import pandas as pd
import pytest

from app.services.diagnostics.similarity_maps import (
    CompanyMap,
    company_maps,
    extreme_pairs,
    pairs_close_in_every_method,
    scaled_features,
    sector_cohesion,
    series_features,
)

QUARTERS = 64
# One of catch22's 22 numbers needs a longer series than 64 quarters.
FEATURES = 21
PER_GROUP = 8
FEW_SHUFFLES = 100
WELL_ABOVE_A_RANDOM_MAP = 0.7
DATES = pd.date_range("2010-03-31", periods=QUARTERS, freq="QE", name="date")
TICKERS = [f"{group}{number}" for group in "AB" for number in range(PER_GROUP)]


@pytest.fixture
def two_groups() -> pd.DataFrame:
    rng = np.random.default_rng(0)
    centres = np.repeat([[0.0], [8.0]], PER_GROUP, axis=0)
    return pd.DataFrame(centres + rng.normal(size=(len(TICKERS), 5)), index=TICKERS)


def test_the_same_pattern_in_other_years_gives_similar_features() -> None:
    steps = np.arange(QUARTERS)
    noise, ripple = np.random.default_rng(1).normal(size=(2, QUARTERS))
    wave = np.sin(steps * 2 * np.pi / 16) + 0.1 * ripple
    changes = pd.DataFrame(
        {"wave": wave, "later_wave": np.roll(wave, 5), "noise": noise}, index=DATES
    )

    features = series_features(changes)

    assert features.shape == (3, FEATURES)
    likeness = scaled_features(features).T.corr()
    assert likeness["wave"].drop("wave").idxmax() == "later_wave"
    closest, _ = extreme_pairs(features).to_numpy().tolist()
    assert closest == ["wave", "later_wave"]


def test_every_method_draws_the_groups_and_scores_its_map(
    two_groups: pd.DataFrame,
) -> None:
    maps = company_maps(two_groups, neighbour_counts=(5,), seeds=(0, 1))

    assert [(drawn.method, drawn.seed) for drawn in maps] == [
        ("PCA", 0),
        ("t-SNE", 0),
        ("t-SNE", 1),
        ("UMAP", 0),
        ("UMAP", 1),
    ]
    assert all(drawn.points.index.tolist() == TICKERS for drawn in maps)
    assert all(WELL_ABOVE_A_RANDOM_MAP < drawn.trustworthiness <= 1 for drawn in maps)


def test_a_pair_counts_only_if_every_method_draws_it_close() -> None:
    line = pd.DataFrame({"x": [0.0, 1.0, 10.0, 12.0], "y": 0.0}, index=list("ABCD"))
    swapped = line.rename(index={"B": "C", "C": "B"})
    maps = [
        CompanyMap("PCA", 1, 0, line, 1.0),
        CompanyMap("t-SNE", 1, 0, line, 1.0),
        CompanyMap("t-SNE", 1, 1, line, 1.0),
        CompanyMap("t-SNE", 1, 2, swapped, 1.0),
        CompanyMap("UMAP", 1, 0, line.drop(index="D"), 1.0),
    ]

    pairs = pairs_close_in_every_method(maps, neighbours=1)

    assert pairs.to_numpy().tolist() == [["A", "B"]]


def test_sectors_with_their_own_behaviour_stay_together(
    two_groups: pd.DataFrame,
) -> None:
    sectors = pd.Series([ticker[0] for ticker in TICKERS], index=TICKERS)

    cohesion = sector_cohesion(two_groups, sectors, shuffles=FEW_SHUFFLES)

    assert cohesion.is_above_chance


def test_sectors_unrelated_to_behaviour_do_not_stay_together(
    two_groups: pd.DataFrame,
) -> None:
    sectors = pd.Series(["odd", "even"] * PER_GROUP, index=TICKERS)

    cohesion = sector_cohesion(two_groups, sectors, shuffles=FEW_SHUFFLES)

    assert not cohesion.is_above_chance
