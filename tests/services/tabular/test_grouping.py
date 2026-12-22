import numpy as np
import pandas as pd
import pytest

from app.services.tabular import Grouping, company_groups


def _training_rows(sectors: dict[str, str]) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    return pd.DataFrame([
        {"ticker": ticker, "sector": sector, "growth_yoy_lag1": rng.normal()}
        for ticker, sector in sectors.items()
        for _ in range(12)
    ])


@pytest.mark.parametrize(
    ("grouping", "expected"),
    [
        (Grouping.ALL, {"E1": "all", "E2": "all", "T1": "all"}),
        (Grouping.SECTOR, {"E1": "Energy", "E2": "Energy", "T1": "Technology"}),
        (Grouping.COMPANY, {"E1": "E1", "E2": "E2", "T1": "T1"}),
    ],
)
def test_companies_are_grouped_by_the_grouping(
    grouping: Grouping, expected: dict[str, str]
) -> None:
    train = _training_rows({"E1": "Energy", "E2": "Energy", "T1": "Technology"})

    groups = company_groups(train, grouping)

    assert groups.to_dict() == expected


def test_volatility_groups_pair_companies_by_their_training_spread() -> None:
    spreads = {"A": 0.1, "B": 5.0, "C": 0.2, "D": 3.0, "E": 1.0, "F": 1.1}
    train = _training_rows(dict.fromkeys(spreads, "Energy"))
    train["growth_yoy_lag1"] *= train["ticker"].map(spreads)

    groups = company_groups(train, Grouping.VOLATILITY)

    pairs = {frozenset(group.index) for _, group in groups.groupby(groups)}
    assert pairs == {frozenset("AC"), frozenset("EF"), frozenset("BD")}
