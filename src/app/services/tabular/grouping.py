from enum import StrEnum
from typing import Final

import pandas as pd

VOLATILITY_GROUPS: Final = 3


class Grouping(StrEnum):
    """Which companies share one model (spec R7, D21)."""

    ALL = "all"
    SECTOR = "sector"
    VOLATILITY = "volatility"
    COMPANY = "company"


def company_groups(training: pd.DataFrame, grouping: Grouping) -> pd.Series:
    """Label each company of ``training`` with the group whose model it shares.

    Returns:
        The group label, indexed by ticker.
    """
    by_company = training.groupby("ticker", sort=False)
    match grouping:
        case Grouping.ALL:
            return pd.Series("all", index=list(by_company.groups))
        case Grouping.SECTOR:
            return by_company["sector"].first()
        case Grouping.COMPANY:
            return pd.Series(list(by_company.groups), index=list(by_company.groups))
        case Grouping.VOLATILITY:
            spread = by_company["growth_yoy_lag1"].std()
            rank = spread.rank(method="first")
            return pd.qcut(rank, VOLATILITY_GROUPS, labels=False).astype(str)
