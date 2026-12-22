import numpy as np
import pandas as pd
import pytest

from app.data.schema import MACRO_COLUMNS
from app.domain import TargetVariable
from app.services.features import (
    QUARTERS_READ_BY_FEATURE,
    SEASONAL_LAG,
    FeatureBuilder,
    FeatureGroup,
    FeatureSpec,
    MissingFlagsError,
    MissingRegimeError,
    MixedTickerPanelError,
    feature_groups_by_column,
    revenue_scaled_yoy_change,
)
from tests.conftest import PanelFactory

KEYS = ["ticker", "origin_date", "target_date"]
REGIMES = pd.Series({"AAA": 0})
LONGEST_LAG = 8
THIRD_QUARTER = 3


def _spec(*groups: FeatureGroup) -> FeatureSpec:
    return FeatureSpec(groups=frozenset(groups))


def _with_flags(panel: pd.DataFrame) -> pd.DataFrame:
    return panel.assign(
        covid=False, structural_break=False, outlier_flag=False, is_projected=False
    )


@pytest.mark.parametrize(
    ("group", "columns"),
    [
        (FeatureGroup.LAGS, [f"growth_yoy_lag{k}" for k in (1, 2, 3, 4, 5, 8)]),
        (
            FeatureGroup.ROLLING,
            [
                "growth_yoy_mean_4q",
                "growth_yoy_mean_8q",
                "growth_yoy_std_4q",
                "growth_yoy_std_8q",
                "growth_yoy_momentum",
            ],
        ),
        (FeatureGroup.MARGINS, ["gross_margin", "operating_margin", "net_margin"]),
        (FeatureGroup.MACRO, list(MACRO_COLUMNS)),
        (FeatureGroup.MACRO_DERIVED, ["real_rate"]),
        (FeatureGroup.CALENDAR, ["target_quarter"]),
        (FeatureGroup.FLAGS, ["covid", "structural_break"]),
    ],
)
def test_each_group_adds_its_columns(
    make_panel: PanelFactory, group: FeatureGroup, columns: list[str]
) -> None:
    features = FeatureBuilder(spec=_spec(group)).build(
        _with_flags(make_panel()), horizon=1, regimes=REGIMES
    )

    assert list(features.columns) == KEYS + columns


def test_every_row_is_kept_and_indexed_like_the_panel(make_panel: PanelFactory) -> None:
    panel = make_panel()

    features = FeatureBuilder(spec=_spec(FeatureGroup.LAGS)).build(
        panel, horizon=2, regimes=REGIMES
    )

    assert features.index.equals(panel.index)


def test_lag_one_is_the_origin_quarters_own_growth(make_panel: PanelFactory) -> None:
    panel = make_panel()
    features = FeatureBuilder(spec=_spec(FeatureGroup.LAGS)).build(
        panel, horizon=1, regimes=REGIMES
    )

    expected = np.log(panel["revenue_usd_m"].iloc[9] / panel["revenue_usd_m"].iloc[5])
    assert features["growth_yoy_lag1"].iloc[9] == pytest.approx(expected)
    assert features["growth_yoy_lag2"].iloc[9] == features["growth_yoy_lag1"].iloc[8]


def test_short_history_is_nan_never_filled(make_panel: PanelFactory) -> None:
    features = FeatureBuilder(spec=_spec(FeatureGroup.LAGS)).build(
        make_panel(), horizon=1, regimes=REGIMES
    )

    assert features["growth_yoy_lag1"].isna().sum() == SEASONAL_LAG
    assert (
        features[f"growth_yoy_lag{LONGEST_LAG}"].isna().sum()
        == SEASONAL_LAG + LONGEST_LAG - 1
    )


def test_each_growth_feature_appears_once_its_declared_history_exists(
    make_panel: PanelFactory,
) -> None:
    features = FeatureBuilder(
        spec=_spec(FeatureGroup.LAGS, FeatureGroup.ROLLING)
    ).build(make_panel(), horizon=1, regimes=REGIMES)

    # On a complete panel, a feature reading q quarters is NaN for the first q - 1.
    first_defined_at = {
        column: int(features[column].isna().sum()) + 1
        for column in features.columns
        if column not in KEYS
    }
    assert first_defined_at == QUARTERS_READ_BY_FEATURE


def test_an_interior_gap_leaves_nan_where_it_touches_the_growth(
    make_panel: PanelFactory,
) -> None:
    panel = make_panel()
    panel.loc[10, "revenue_usd_m"] = np.nan

    features = FeatureBuilder(spec=_spec(FeatureGroup.LAGS)).build(
        panel, horizon=1, regimes=REGIMES
    )

    missing = set(features.index[features["growth_yoy_lag1"].isna()])
    assert missing == {0, 1, 2, 3, 10, 14}


def test_target_quarter_is_the_calendar_quarter_of_origin_plus_horizon(
    make_panel: PanelFactory,
) -> None:
    features = FeatureBuilder(spec=_spec(FeatureGroup.CALENDAR)).build(
        make_panel(), horizon=2, regimes=REGIMES
    )

    assert features["origin_date"].iloc[0] == pd.Timestamp("2015-03-31")
    assert features["target_date"].iloc[0] == pd.Timestamp("2015-09-30")
    assert features["target_quarter"].iloc[0] == THIRD_QUARTER


def test_real_rate_is_fed_funds_minus_cpi(make_panel: PanelFactory) -> None:
    panel = make_panel()

    features = FeatureBuilder(spec=_spec(FeatureGroup.MACRO_DERIVED)).build(
        panel, horizon=1, regimes=REGIMES
    )

    pd.testing.assert_series_equal(
        features["real_rate"], panel["fed_funds"] - panel["cpi_yoy"], check_names=False
    )


def test_static_group_needs_a_regime_for_the_company(make_panel: PanelFactory) -> None:
    panel = make_panel(ticker="AAA")
    builder = FeatureBuilder(spec=_spec(FeatureGroup.STATIC))
    other_company_only = pd.Series({"BBB": 1})

    with pytest.raises(MissingRegimeError, match="AAA"):
        builder.build(panel, horizon=1, regimes=other_company_only)


def test_static_group_carries_sector_and_regime(make_panel: PanelFactory) -> None:
    features = FeatureBuilder(spec=_spec(FeatureGroup.STATIC)).build(
        make_panel(ticker="AAA"),
        horizon=1,
        regimes=pd.Series({"AAA": 2}),
    )

    assert features["seasonality_regime"].eq(2).all()
    assert features["sector"].eq("Technology").all()


def test_flags_are_copied_from_the_origin_row(make_panel: PanelFactory) -> None:
    panel = _with_flags(make_panel())
    panel.loc[6, "covid"] = True

    features = FeatureBuilder(spec=_spec(FeatureGroup.FLAGS)).build(
        panel, horizon=1, regimes=REGIMES
    )

    assert features["covid"].tolist() == panel["covid"].tolist()


def test_group_f_without_flag_columns_is_refused(make_panel: PanelFactory) -> None:
    panel = make_panel()
    builder = FeatureBuilder(spec=_spec(FeatureGroup.FLAGS))

    with pytest.raises(MissingFlagsError, match="covid"):
        builder.build(panel, horizon=1, regimes=REGIMES)


def test_a_panel_of_two_companies_is_refused(make_panel: PanelFactory) -> None:
    mixed = pd.concat(
        [make_panel(ticker="AAA"), make_panel(ticker="BBB")], ignore_index=True
    )
    builder = FeatureBuilder(spec=_spec(FeatureGroup.LAGS))

    with pytest.raises(MixedTickerPanelError):
        builder.build(mixed, horizon=1, regimes=REGIMES)


def test_default_spec_builds_every_group() -> None:
    assert FeatureSpec().groups == frozenset(FeatureGroup)


def test_group_values_stay_the_letters_logged_to_wandb() -> None:
    assert [group.value for group in FeatureGroup] == [
        "L",
        "R",
        "M",
        "X",
        "XD",
        "C",
        "S",
        "F",
    ]


def test_builder_reports_its_target_variable() -> None:
    builder = FeatureBuilder(spec=FeatureSpec(target_variable=TargetVariable.EBITDA))

    assert builder.target_variable is TargetVariable.EBITDA


def test_builder_reports_which_groups_it_includes() -> None:
    lags_only = FeatureBuilder(spec=FeatureSpec(groups=frozenset({FeatureGroup.LAGS})))

    assert FeatureBuilder(spec=FeatureSpec()).includes(FeatureGroup.STATIC)
    assert not lags_only.includes(FeatureGroup.STATIC)


def test_growth_features_follow_the_target_variables_transform(
    make_panel: PanelFactory,
) -> None:
    panel = make_panel()
    spec = FeatureSpec(
        target_variable=TargetVariable.EBITDA,
        groups=frozenset({FeatureGroup.LAGS}),
    )

    features = FeatureBuilder(spec=spec).build(panel, horizon=1, regimes=REGIMES)

    expected = revenue_scaled_yoy_change(panel["ebitda_usd_m"], panel["revenue_usd_m"])
    pd.testing.assert_series_equal(
        features["growth_yoy_lag1"], expected, check_names=False
    )


def test_every_built_column_has_a_feature_group(make_panel: PanelFactory) -> None:
    panel = make_panel(ticker="AAA").assign(covid=False, structural_break=False)
    features = FeatureBuilder(spec=FeatureSpec()).build(
        panel, horizon=1, regimes=pd.Series({"AAA": 0})
    )

    groups = feature_groups_by_column()

    assert set(features.columns) - set(KEYS) == set(groups)
    assert groups["real_rate"] is FeatureGroup.MACRO_DERIVED
    assert groups["growth_yoy_lag1"] is FeatureGroup.LAGS
