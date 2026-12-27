import numpy as np
import pandas as pd
import pytest

from app.domain import TargetVariable

QUARTERS = pd.date_range("2008-03-31", periods=32, freq="QE")


@pytest.fixture
def panel() -> pd.DataFrame:
    """Build one company whose operating income is sometimes negative.

    Returns:
        Its panel, one row per quarter of ``QUARTERS``.
    """
    rng = np.random.default_rng(0)
    revenue = 100.0 * np.exp(np.cumsum(rng.normal(0.02, 0.05, len(QUARTERS))))
    return pd.DataFrame({
        "date": QUARTERS,
        "ticker": "AAA",
        "sector": "Technology",
        TargetVariable.REVENUE: revenue,
        TargetVariable.OPERATING_INCOME: revenue * rng.normal(0.05, 0.1, len(QUARTERS)),
    })
