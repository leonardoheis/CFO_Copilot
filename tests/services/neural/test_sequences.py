from typing import cast

import numpy as np
import pandas as pd
import pytest

from app.domain import TargetVariable
from app.services.evaluation import ForecastTask
from app.services.features import TargetTransformer, default_arm
from app.services.neural import company_sequence

REVENUE = TargetVariable.REVENUE
OPERATING_INCOME = TargetVariable.OPERATING_INCOME
TASKS = [
    ForecastTask(variable=variable, arm=default_arm(variable), horizon=horizon)
    for variable in (REVENUE, OPERATING_INCOME)
    for horizon in (1, 4)
]
GROWTH_TASK, INCOME_TASK = TASKS[0], TASKS[3]
ORIGIN_ROW = 23


@pytest.fixture
def origin(panel: pd.DataFrame) -> pd.Timestamp:
    return cast("pd.Timestamp", panel["date"].iloc[ORIGIN_ROW])


def test_revenue_is_read_as_growth(panel: pd.DataFrame, origin: pd.Timestamp) -> None:
    sequence = company_sequence(panel, task=GROWTH_TASK, origin=origin)

    revenue = panel[REVENUE]
    last = sequence.iloc[-1]
    assert last["ds"] == origin
    assert last["y"] == pytest.approx(
        np.log(revenue[ORIGIN_ROW]) - np.log(revenue[ORIGIN_ROW - 4])
    )


@pytest.mark.parametrize(
    "task", TASKS, ids=lambda task: f"{task.variable}-{task.horizon}"
)
def test_the_value_h_quarters_ahead_is_the_scored_target(
    panel: pd.DataFrame, origin: pd.Timestamp, task: ForecastTask
) -> None:
    transformer = TargetTransformer(arm=task.arm, horizon=task.horizon)
    scored = transformer.make(panel[task.variable], revenue=panel[REVENUE])[ORIGIN_ROW]
    target_date = panel["date"].iloc[ORIGIN_ROW + task.horizon]

    sequence = company_sequence(panel, task=task, origin=target_date).set_index("ds")

    anchor = sequence["y"][origin] if task.variable is REVENUE else 0.0
    assert sequence["y"][target_date] - anchor == pytest.approx(scored)


@pytest.mark.parametrize(
    "task", TASKS, ids=lambda task: f"{task.variable}-{task.horizon}"
)
def test_nothing_after_the_origin_is_read(
    panel: pd.DataFrame, origin: pd.Timestamp, task: ForecastTask
) -> None:
    changed = panel.copy()
    changed.loc[changed["date"].gt(origin), [REVENUE, OPERATING_INCOME]] *= 10.0

    sequence = company_sequence(changed, task=task, origin=origin)

    assert sequence["ds"].max() == origin
    pd.testing.assert_frame_equal(
        sequence, company_sequence(panel, task=task, origin=origin)
    )


@pytest.mark.parametrize(
    "task", TASKS, ids=lambda task: f"{task.variable}-{task.horizon}"
)
def test_nothing_older_than_the_history_is_read(
    panel: pd.DataFrame, origin: pd.Timestamp, task: ForecastTask
) -> None:
    changed = panel.copy()
    older = changed.index <= ORIGIN_ROW - 8
    changed.loc[older, [REVENUE, OPERATING_INCOME]] *= 10.0

    sequence = company_sequence(changed, task=task, origin=origin, history=8)

    assert not sequence.empty
    pd.testing.assert_frame_equal(
        sequence, company_sequence(panel, task=task, origin=origin, history=8)
    )


def test_eight_quarters_leave_one_value_four_ahead(
    panel: pd.DataFrame, origin: pd.Timestamp
) -> None:
    sequence = company_sequence(panel, task=INCOME_TASK, origin=origin, history=8)

    assert sequence["ds"].tolist() == [origin]
    assert sequence["available_mask"].tolist() == [1]


def test_a_gap_repeats_the_last_value_and_is_marked(
    panel: pd.DataFrame, origin: pd.Timestamp
) -> None:
    # Growth is undefined at the gap and four quarters later.
    panel.loc[15, REVENUE] = np.nan

    sequence = company_sequence(panel, task=GROWTH_TASK, origin=origin).set_index("ds")

    quarters = panel["date"]
    filled = sequence.index[sequence["available_mask"].eq(0)]
    assert filled.tolist() == [quarters[15], quarters[19]]
    assert sequence["y"][quarters[15]] == sequence["y"][quarters[14]]
    assert sequence["y"][quarters[19]] == sequence["y"][quarters[18]]
    assert sequence["y"].notna().all()


def test_too_little_history_gives_an_empty_sequence(
    panel: pd.DataFrame, origin: pd.Timestamp
) -> None:
    sequence = company_sequence(panel, task=INCOME_TASK, origin=origin, history=7)

    assert sequence.empty
