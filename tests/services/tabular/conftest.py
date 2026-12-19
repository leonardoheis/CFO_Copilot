import numpy as np
import pandas as pd
import pytest

from app.domain import TargetVariable
from app.services.features import (
    FeatureBuilder,
    FeatureService,
    FeatureSpec,
    LeakageSettings,
    LookaheadGuard,
    TargetArm,
)
from tests.conftest import PanelFactory

REVENUE = TargetVariable.REVENUE
N_ROWS = 400


@pytest.fixture
def panels(make_panel: PanelFactory) -> dict[str, pd.DataFrame]:
    # Noise of its own per company, so a value taken from the other is noticed.
    rng = np.random.default_rng(0)
    return {
        ticker: panel.assign(
            revenue_usd_m=panel[REVENUE] * np.exp(rng.normal(0.0, 0.05, len(panel))),
            covid=False,
            structural_break=False,
        )
        for ticker in ("AAA", "BBB")
        for panel in (make_panel(ticker=ticker),)
    }


@pytest.fixture
def dataset(panels: dict[str, pd.DataFrame]) -> pd.DataFrame:
    service = FeatureService(
        builder=FeatureBuilder(spec=FeatureSpec()),
        guard=LookaheadGuard(settings=LeakageSettings()),
    )
    return service.assemble(
        panels,
        horizon=1,
        arm=TargetArm.SEASNAIVE_RESIDUAL,
        regimes=pd.Series({"AAA": 0, "BBB": 1}),
    )


@pytest.fixture
def rows() -> pd.DataFrame:
    """Synthetic rows: y is twice growth plus a sector effect.

    Returns:
        Four hundred rows with Task 3's feature kinds, a few margins missing.
    """
    rng = np.random.default_rng(0)
    growth = rng.normal(0.0, 1.0, N_ROWS)
    margin = rng.normal(5.0, 1.0, N_ROWS)
    sector = rng.choice(["Energy", "Technology"], N_ROWS)
    sector_effect = np.where(sector == "Technology", 1.0, 0.0)
    return pd.DataFrame({
        "growth": growth,
        "margin": np.where(rng.binomial(1, 0.1, N_ROWS), np.nan, margin),
        "sector": pd.Categorical(sector),
        "target_quarter": rng.integers(1, 5, N_ROWS),
        "covid": rng.binomial(1, 0.1, N_ROWS).astype(bool),
        "y": 2.0 * growth + sector_effect + rng.normal(0.0, 0.1, N_ROWS),
    })
