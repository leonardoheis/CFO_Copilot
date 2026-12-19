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
