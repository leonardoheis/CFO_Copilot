"""How much do SEC values restated after a forecast's origin change NB04's results?

The panel keeps each quarter's latest-filed value, so a forecast can read a
correction nobody knew at its origin. This counts those quarters and compares
the stored forecasts again without the test rows they touch; no model is
refitted. It is the evidence for the thesis's ``sec:limites-nb04`` and section
5.5 of ``docs/notes/nb04-results-and-model-comparison.md``.

Run from the repository root (about a minute; ``SEC_USER_AGENT`` in ``.env``)::

    uv run python -m app.playground.restatement_check
"""

from itertools import product
from typing import Final

import pandas as pd

from app.data.dates import nearest_quarter_end
from app.data.sources.sec_edgar import TAG_CHAINS
from app.domain import TARGET_VARIABLES
from app.injections import configure_container
from app.playground.model_comparison import (
    FREEZE,
    HORIZONS,
    KEYS,
    NB02_RUN,
    NB03_RUN,
    NB04_RUN,
)
from app.services.evaluation import diebold_mariano

# Filings after the data freeze would change the answer on every run.
FROZEN_ON: Final = "2026-10-30"
MEASURED: Final = ("revenue", "operating_income")
USD_PER_MILLION: Final = 1e6
QUARTER_DAYS: Final = (80, 100)
# A fiscal quarter can end half a calendar quarter away from the panel's date.
QUARTER_END_TOLERANCE_DAYS: Final = 46
# The panel's own value, up to rounding: USD 1 million or 0.1 %.
SAME_VALUE_MILLIONS: Final = 1.0
SAME_VALUE_SHARE: Final = 1e-3
RESTATED_SHARE_OF_REVENUE: Final = 0.005
# The longest lag a feature reads.
LONGEST_LAG: Final = pd.offsets.QuarterEnd(8)
QUARTER: Final = ["ticker", "target", "quarter"]
PERIOD: Final = [*QUARTER, "end"]
LIGHTGBM: Final = "lightgbm"
ETS: Final = "ets"


def _quarterly_facts(tickers: list[str]) -> pd.DataFrame:
    """Every native quarterly value filed up to the freeze, in USD millions.

    Returns:
        ``PERIOD``, ``tag``, ``filed`` and ``value``, one row per filing.
    """
    container = configure_container()
    resolver = container.sec_edgar_source()
    rows = []
    for ticker in tickers:
        # A source caches every company it reads, about 5 MB of JSON each.
        source = container.sec_edgar_source()
        rows += [
            {**fact, "ticker": ticker, "target": target, "tag": tag}
            for cik in resolver.resolve_ciks(ticker)
            for target in MEASURED
            for tag in TAG_CHAINS[target].tags
            for fact in source.fetch_concept(cik, tag)
        ]
    facts = pd.DataFrame(rows).dropna(subset="start")
    days = (pd.to_datetime(facts["end"]) - pd.to_datetime(facts["start"])).dt.days
    facts = facts[days.between(*QUARTER_DAYS) & facts["filed"].le(FROZEN_ON)]
    return facts.assign(
        value=facts["val"] / USD_PER_MILLION,
        quarter=[
            pd.Timestamp(
                nearest_quarter_end(pd.Timestamp(end), QUARTER_END_TOLERANCE_DAYS)
            )
            for end in facts["end"]
        ],
    )


def _panel_values() -> pd.DataFrame:
    """The frozen panel's measured values.

    Returns:
        ``QUARTER``, ``in_panel`` and ``revenue``.
    """
    panels = (
        configure_container()
        .panel_store(directory=FREEZE / "processed")
        .load_consolidated()
    )
    panel = pd.concat(panels.values())
    return pd.concat([
        pd.DataFrame({
            "ticker": panel["ticker"],
            "target": target,
            "quarter": pd.to_datetime(panel["date"]),
            "in_panel": panel[f"{target}_usd_m"],
            "revenue": panel["revenue_usd_m"],
        })
        for target in MEASURED
    ]).dropna()


def measured_quarters() -> pd.DataFrame:
    """Each quarter's first-filed value beside the panel's.

    Only quarters whose latest filing gives the panel's value are measured.

    Returns:
        ``QUARTER``, ``first_filed``, ``in_panel`` and ``change``, the
        difference as a share of revenue.
    """
    panel = _panel_values()
    facts = _quarterly_facts(sorted(panel["ticker"].unique()))
    by_tag = (
        facts
        .sort_values(["filed", "value"])
        .groupby([*PERIOD, "tag"], as_index=False)
        .agg(
            filed=("filed", "first"),
            first_filed=("value", "first"),
            latest=("value", "last"),
        )
        .merge(panel, on=QUARTER)
    )
    tolerance = (by_tag["in_panel"].abs() * SAME_VALUE_SHARE).clip(
        lower=SAME_VALUE_MILLIONS
    )
    by_tag["in_use"] = (by_tag["latest"] - by_tag["in_panel"]).abs().le(tolerance)
    periods = by_tag.groupby(PERIOD)
    # A filer can change tags between filings (KO, 2018), so the first value is
    # the earliest filing's under any tag; the largest is the total.
    earliest = by_tag[
        periods["in_use"].transform("any")
        & by_tag["filed"].eq(periods["filed"].transform("min"))
    ]
    quarters = (
        earliest
        .sort_values("first_filed")
        .drop_duplicates(PERIOD, keep="last")
        .sort_values("end")
        .drop_duplicates(QUARTER, keep="last")
    )
    change = (quarters["in_panel"] - quarters["first_filed"]).abs()
    return quarters.assign(change=change / quarters["revenue"].abs())[
        [*QUARTER, "first_filed", "in_panel", "change"]
    ]


def _restated(quarters: pd.DataFrame) -> pd.DataFrame:
    return quarters[quarters["change"].gt(RESTATED_SHARE_OF_REVENUE)]


def restatement_counts(quarters: pd.DataFrame) -> pd.DataFrame:
    """Count the quarters whose value moved by more than 0.5 % of revenue.

    Returns:
        One row per measured target.
    """
    restated = _restated(quarters).groupby("target")
    counts = pd.DataFrame({
        "measured": quarters.groupby("target").size(),
        "restated": restated.size(),
        "companies": restated["ticker"].nunique(),
        "median_change": restated["change"].median(),
    })
    return counts.assign(share=counts["restated"] / counts["measured"])


def stored_forecasts(quarters: pd.DataFrame) -> pd.DataFrame:
    """Protocol A's stored forecasts, marked where a restated quarter reaches them.

    Returns:
        LightGBM's, ETS's and the NB02 baselines' records with ``affected``: a
        restated quarter falls from the longest lag before the origin to the
        target quarter.
    """
    records = configure_container().results_store().read()
    records = records.astype({"model": str, "run_id": object}).fillna({
        "run_id": NB02_RUN
    })
    of_model = (
        records["run_id"].eq(NB02_RUN)
        | (records["run_id"].eq(NB03_RUN) & records["model"].eq(ETS))
        | (records["run_id"].eq(NB04_RUN) & records["model"].eq(LIGHTGBM))
    )
    # A record repeats its forecast once per interval level.
    one_level = records["level"].eq(records["level"].min())
    forecasts = records[of_model & one_level & records["protocol"].eq("A")]
    rows = forecasts[["ticker", "origin_date", "target_date"]].drop_duplicates()
    near = rows.merge(_restated(quarters)[["ticker", "quarter"]], on="ticker")
    reached = near["quarter"].between(
        pd.to_datetime(near["origin_date"]) - LONGEST_LAG,
        pd.to_datetime(near["target_date"]),
    )
    affected = near.loc[reached, rows.columns].drop_duplicates().assign(affected=True)
    marked = forecasts.merge(affected, on=list(rows.columns), how="left")
    return marked.assign(affected=marked["affected"].notna())


def _against(forecasts: pd.DataFrame, rival: str, horizon: int) -> dict[str, float]:
    """LightGBM's MAE against ``rival``'s on the same rows.

    Returns:
        The relative change and the one-sided p-value in LightGBM's favour.
    """
    of_rival = forecasts.loc[forecasts["model"].eq(rival), [*KEYS, "y_hat_scaled"]]
    scored = forecasts[forecasts["model"].eq(LIGHTGBM)].merge(
        of_rival.rename(columns={"y_hat_scaled": "baseline_scaled"}), on=KEYS
    )
    test = diebold_mariano(scored, horizon=horizon)
    errors = scored[["y_hat_scaled", "baseline_scaled"]].sub(scored["y_scaled"], axis=0)
    mae = errors.abs().mean()
    half = test.p_value / 2
    return {
        "change": mae["y_hat_scaled"] / mae["baseline_scaled"] - 1,
        "p": half if test.statistic < 0 else 1 - half,
    }


def comparisons(forecasts: pd.DataFrame) -> pd.DataFrame:
    """LightGBM against the baseline to beat and ETS, with and without those rows.

    Returns:
        One row per target, horizon and rival.
    """
    errors = (forecasts["y_hat_scaled"] - forecasts["y_scaled"]).abs()
    forecasts = forecasts.assign(error=errors)
    rows = []
    for variable, horizon in product(TARGET_VARIABLES, HORIZONS):
        of_task = forecasts[
            forecasts["variable"].eq(variable.value) & forecasts["horizon"].eq(horizon)
        ]
        baselines = of_task[of_task["run_id"].eq(NB02_RUN)]
        to_beat = str(baselines.groupby("model")["error"].mean().idxmin())
        for rival in (to_beat, ETS):
            every_row = _against(of_task, rival, horizon)
            unaffected = _against(of_task[~of_task["affected"]], rival, horizon)
            rows.append({
                "variable": variable.value,
                "horizon": horizon,
                "rival": rival,
                **every_row,
                **{f"{name}_unaffected": value for name, value in unaffected.items()},
            })
    return pd.DataFrame(rows).set_index(["variable", "horizon", "rival"])


def _report() -> str:
    quarters = measured_quarters()
    forecasts = stored_forecasts(quarters)
    affected = forecasts[forecasts["model"].eq(LIGHTGBM) & forecasts["affected"]]
    rows = forecasts["model"].eq(LIGHTGBM).sum()
    companies = affected["ticker"].nunique()
    return "\n\n".join([
        restatement_counts(quarters).round(3).to_string(),
        (f"Affected test rows: {len(affected) / rows:.1%}, {companies} companies"),
        comparisons(forecasts).round(3).to_string(),
    ])
