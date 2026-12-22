import numpy as np
import pandas as pd
import pytest
from pydantic import ValidationError

from app.domain import TargetVariable
from app.services.evaluation import ForecastTask
from app.services.features import TargetArm
from app.services.tabular import (
    Ablated,
    AblationGroup,
    Choice,
    ElasticNetSetting,
    Grouped,
    Grouping,
    InArm,
    LightGbmSetting,
    MacroShuffled,
    Registered,
    TabularModel,
    Variant,
    explaining_variants,
    load_models_config,
    model_features,
    task_rows,
    with_shuffled_macro,
)
from app.settings import Settings

CONFIG = load_models_config(Settings.MODELS_CONFIG_PATH)
REVENUE_TASK = ForecastTask(
    variable=TargetVariable.REVENUE, arm=TargetArm.SEASNAIVE_RESIDUAL, horizon=1
)
EVERY_VARIANT = (
    *(Variant(model=model) for model in TabularModel),
    *(
        variant
        for variable in TargetVariable
        for variant in explaining_variants(variable)
    ),
)


def test_three_models_are_registered_on_every_feature_and_company() -> None:
    registered = [Variant(model=model) for model in TabularModel]

    assert [variant.name for variant in registered] == [
        "lightgbm",
        "ridge",
        "elasticnet",
    ]
    assert all(variant.change == Registered() for variant in registered)


@pytest.mark.parametrize(
    ("variable", "expected"),
    [
        (TargetVariable.REVENUE, 38),
        (TargetVariable.OPERATING_INCOME, 34),
        (TargetVariable.EBITDA, 34),
        (TargetVariable.FREE_CASH_FLOW, 34),
    ],
)
def test_the_variants_explain_lightgbm_and_ridge(
    variable: TargetVariable, expected: int
) -> None:
    variants = explaining_variants(variable)

    assert len(variants) == expected
    assert {variant.model for variant in variants} == {
        TabularModel.LIGHTGBM,
        TabularModel.RIDGE,
    }


def test_the_registered_grouping_is_not_a_change() -> None:
    with pytest.raises(ValidationError, match="registered"):
        Grouped(grouping=Grouping.ALL)


def test_names_are_unique_and_never_a_registered_name() -> None:
    names = [variant.name for variant in explaining_variants(TargetVariable.REVENUE)]

    assert len(set(names)) == len(names)
    assert not set(names) & {model.value for model in TabularModel}
    assert {
        "lightgbm_by_sector",
        "lightgbm_by_volatility",
        "lightgbm_local",
        "lightgbm_without_macro",
        "lightgbm_macro_shuffled_1",
        "lightgbm_macro_shuffled_5",
        "lightgbm_log_diff1",
        "ridge_without_naive_anchor",
    } <= set(names)


def test_local_lightgbm_may_use_a_smaller_leaf() -> None:
    minimum_leaves = {
        variant.name: variant.config(CONFIG).lightgbm.minimum_leaf
        for variant in EVERY_VARIANT
    }

    assert "lightgbm_local" in minimum_leaves
    assert minimum_leaves.pop("lightgbm_local") == (5, 20)
    assert set(minimum_leaves.values()) == {(20,)}


def test_an_arm_variant_is_scored_in_its_arm() -> None:
    log_diff4 = Variant(
        model=TabularModel.LIGHTGBM, change=InArm(arm=TargetArm.LOG_DIFF4)
    )

    assert log_diff4.task_for(REVENUE_TASK).arm is TargetArm.LOG_DIFF4
    assert Variant(model=TabularModel.LIGHTGBM).task_for(REVENUE_TASK) == REVENUE_TASK


def test_a_variant_s_rows_are_its_task_s_rows(
    dataset: pd.DataFrame, panels: dict[str, pd.DataFrame]
) -> None:
    variant = Variant(model=TabularModel.RIDGE, change=InArm(arm=TargetArm.LOG_DIFF4))

    rows = variant.rows(dataset, panels=panels, task=REVENUE_TASK)

    expected = task_rows(dataset, panels=panels, task=variant.task_for(REVENUE_TASK))
    pd.testing.assert_frame_equal(rows, expected)


def test_a_shuffled_variant_trains_on_its_shuffled_macro(
    dataset: pd.DataFrame, panels: dict[str, pd.DataFrame]
) -> None:
    variant = Variant(model=TabularModel.RIDGE, change=MacroShuffled(seed=3))

    rows = variant.rows(dataset, panels=panels, task=REVENUE_TASK)

    unshuffled = task_rows(dataset, panels=panels, task=REVENUE_TASK)
    pd.testing.assert_frame_equal(rows, with_shuffled_macro(unshuffled, seed=3))


@pytest.fixture
def every_feature() -> pd.DataFrame:
    rng = np.random.default_rng(0)
    quarters = pd.date_range("2018-03-31", periods=12, freq="QE")
    rows = pd.DataFrame(
        rng.normal(size=(len(quarters) * 4, len(model_features()))),
        columns=list(model_features()),
    )
    return rows.assign(
        ticker=np.repeat(["A", "B", "C", "D"], len(quarters)),
        # A category, as in the frozen feature files.
        sector=pd.Categorical(
            np.repeat(["Energy", "Energy", "Technology", "Technology"], 12)
        ),
        target_quarter=np.tile([1, 2, 3, 4], 12),
        target_date=np.tile(quarters, 4),
        y=lambda frame: frame["gdp_yoy"] + frame["growth_yoy_lag1"],
    )


def test_an_ablated_group_does_not_move_the_forecast(
    every_feature: pd.DataFrame,
) -> None:
    other_macro = every_feature.assign(gdp_yoy=every_feature["gdp_yoy"] + 5.0)
    ablated = Variant(
        model=TabularModel.RIDGE, change=Ablated(without=AblationGroup.MACRO)
    )
    registered = Variant(model=TabularModel.RIDGE)

    without_macro = ablated.forecaster(CONFIG, choices=[]).fit(every_feature)
    with_macro = registered.forecaster(CONFIG, choices=[]).fit(every_feature)

    pd.testing.assert_frame_equal(
        without_macro.predict(every_feature), without_macro.predict(other_macro)
    )
    assert not with_macro.predict(every_feature).equals(with_macro.predict(other_macro))


@pytest.mark.parametrize(
    ("variant", "setting_type"),
    [
        (Variant(model=TabularModel.LIGHTGBM), LightGbmSetting),
        (Variant(model=TabularModel.RIDGE), float),
        (Variant(model=TabularModel.ELASTICNET), ElasticNetSetting),
    ],
    ids=["lightgbm", "ridge", "elasticnet"],
)
def test_each_model_tunes_over_its_own_settings(
    variant: Variant, setting_type: type, every_feature: pd.DataFrame
) -> None:
    choices: list[Choice] = []

    variant.forecaster(CONFIG, choices=choices).fit(every_feature)

    assert len(choices) == 1
    assert isinstance(choices[0].setting, setting_type)


def test_local_lightgbm_chooses_among_its_own_leaves(
    every_feature: pd.DataFrame,
) -> None:
    choices: list[Choice] = []
    local = Variant(
        model=TabularModel.LIGHTGBM, change=Grouped(grouping=Grouping.COMPANY)
    )

    local.forecaster(CONFIG, choices=choices).fit(every_feature)

    assert len(choices) == 1
    chosen = choices[0].setting
    assert isinstance(chosen, LightGbmSetting)
    # Eight trial rows per company: only the smaller leaf can split them.
    assert chosen.minimum_leaf == min(CONFIG.lightgbm.local_minimum_leaf)
