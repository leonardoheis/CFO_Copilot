from collections.abc import Mapping
from enum import StrEnum
from typing import Final

from app.services.features import FeatureGroup, feature_groups_by_column
from app.services.tabular.dataset import NAIVE_ANCHOR


class AblationGroup(StrEnum):
    OWN_HISTORY = "own_history"
    MARGINS = "margins"
    MACRO = "macro"
    REAL_RATE = "real_rate"
    ADDED_MACRO = "added_macro"
    TARGET_QUARTER = "target_quarter"
    SECTOR = "sector"
    FLAGS = "flags"
    NAIVE_ANCHOR = "naive_anchor"


_GROUP_BY_COLUMN: Final = {
    column: group
    for column, group in feature_groups_by_column().items()
    if column != "seasonality_regime"
}


def _columns_in(*groups: FeatureGroup) -> tuple[str, ...]:
    return tuple(
        column for column, group in _GROUP_BY_COLUMN.items() if group in groups
    )


ABLATION_COLUMNS: Final[Mapping[AblationGroup, tuple[str, ...]]] = {
    AblationGroup.OWN_HISTORY: _columns_in(FeatureGroup.LAGS, FeatureGroup.ROLLING),
    AblationGroup.MARGINS: _columns_in(FeatureGroup.MARGINS),
    AblationGroup.MACRO: _columns_in(FeatureGroup.MACRO, FeatureGroup.MACRO_DERIVED),
    AblationGroup.REAL_RATE: _columns_in(FeatureGroup.MACRO_DERIVED),
    # Master plan D24.
    AblationGroup.ADDED_MACRO: (
        "yield_spread_10y2y",
        "mfg_confidence",
        "sp500_return_lag1",
    ),
    AblationGroup.TARGET_QUARTER: _columns_in(FeatureGroup.CALENDAR),
    AblationGroup.SECTOR: _columns_in(FeatureGroup.STATIC),
    AblationGroup.FLAGS: _columns_in(FeatureGroup.FLAGS),
    AblationGroup.NAIVE_ANCHOR: (NAIVE_ANCHOR,),
}


def model_features(without: AblationGroup | None = None) -> tuple[str, ...]:
    """Name the features a model is given, less one group when ablating (spec R3, R7).

    Returns:
        NB01's features but the regime, then naive's forecast.
    """
    removed = () if without is None else ABLATION_COLUMNS[without]
    return tuple(
        column for column in (*_GROUP_BY_COLUMN, NAIVE_ANCHOR) if column not in removed
    )
