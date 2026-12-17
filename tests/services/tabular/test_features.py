import pytest

from app.data.schema import MACRO_COLUMNS
from app.services.features import feature_groups_by_column
from app.services.tabular import (
    ABLATION_COLUMNS,
    NAIVE_ANCHOR,
    AblationGroup,
    model_features,
)


def test_the_registered_models_use_every_feature_but_the_regime() -> None:
    features = model_features()

    assert set(features) == (
        set(feature_groups_by_column()) - {"seasonality_regime"} | {NAIVE_ANCHOR}
    )
    assert len(features) == len(set(features))


@pytest.mark.parametrize("group", AblationGroup)
def test_removing_a_group_removes_its_columns_and_nothing_else(
    group: AblationGroup,
) -> None:
    remaining = model_features(without=group)

    removed = set(model_features()) - set(remaining)
    assert removed
    assert removed == set(ABLATION_COLUMNS[group])


def test_removing_macro_also_removes_the_real_rate() -> None:
    remaining = model_features(without=AblationGroup.MACRO)

    assert remaining
    assert not {*MACRO_COLUMNS, "real_rate"} & set(remaining)


def test_the_added_macro_group_is_the_three_d24_series() -> None:
    assert ABLATION_COLUMNS[AblationGroup.ADDED_MACRO] == (
        "yield_spread_10y2y",
        "mfg_confidence",
        "sp500_return_lag1",
    )


def test_every_feature_belongs_to_a_group() -> None:
    grouped = {column for columns in ABLATION_COLUMNS.values() for column in columns}

    assert grouped
    assert grouped == set(model_features())
