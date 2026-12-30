"""Draw the thesis's two cumulative comparison charts as HTML.

Run from the repository root, then print each page to PDF with a browser::

    uv run python -m app.playground.model_comparison_charts
"""

from collections import Counter
from collections.abc import Sequence
from math import log
from pathlib import Path
from string import Template
from typing import Final

import numpy as np
import pandas as pd

from app.domain import TargetVariable
from app.playground.model_comparison import (
    COMPARED,
    FULL_HISTORY,
    HORIZONS,
    ComparedModel,
    mean_ranks,
    task_scores,
    win_shares,
)

TEMPLATES: Final = Path(__file__).parent / "templates"
# A fixed folder, not one named on the command line: SonarCloud reads that as
# path traversal (pythonsecurity:S8707).
CHARTS: Final = Path(__file__).parents[3] / "build" / "model_comparison"
METRICS: Final = ("mae", "rmse", "mase", "mape")
SHORTEST_HISTORY: Final = "8"
HISTORIES: Final = (SHORTEST_HISTORY, "12", "20", "40", FULL_HISTORY)
TARGETS: Final = {
    TargetVariable.REVENUE: "Ingresos",
    TargetVariable.OPERATING_INCOME: "Res. operativo",
    TargetVariable.EBITDA: "EBITDA",
    TargetVariable.FREE_CASH_FLOW: "Flujo libre",
}
MINUTE_TICKS: Final = (10, 30, 100, 300, 1000)
LOSES: Final = np.array([104, 68, 126])
EVEN: Final = np.array([248, 247, 245])
WINS: Final = np.array([26, 113, 89])
LOWEST_ERRORS_SHOWN: Final = 5
ROUND_HALF_UP: Final = 1e-9
# Past this distance from 50 %, a cell is too dark for dark text.
DARK_CELL: Final = 0.35
# A label right of this point would leave the panel.
LABEL_LEFT_FROM: Final = 75


def _number(value: float, decimals: int = 2) -> str:
    return f"{value:.{decimals}f}".replace(".", ",")


def _known(scores: pd.DataFrame) -> pd.DataFrame:
    return scores[scores["protocol"].eq("A")]


def _new(scores: pd.DataFrame, history: str) -> pd.DataFrame:
    return scores[scores["protocol"].eq("B") & scores["history"].eq(history)]


def _rank_rows(scores: pd.DataFrame, models: Sequence[ComparedModel]) -> str:
    known = _known(scores)
    ranks = pd.DataFrame(
        {metric: mean_ranks(known, metric) for metric in METRICS}
        | {history: mean_ranks(_new(scores, history), "mae") for history in HISTORIES}
    )
    # Half up: a rank of 1.125 prints as 1,13, not Python's 1,12.
    ranks = ranks.add(ROUND_HALF_UP).round(2)
    lowest = ranks.min().to_dict()
    ranks_of = ranks.to_dict("index")
    complete = known.groupby("model")["mae"].count()
    rows = []
    for model in models:
        cells = [
            f'<td class="{"best" if rank == lowest[column] else ""}">'
            f"{_number(rank)}</td>"
            for column, rank in ranks_of[model.name].items()
        ]
        missing = " incomplete" if complete[model.name] < complete.max() else ""
        cells.insert(
            len(METRICS), f'<td class="complete{missing}">{complete[model.name]}</td>'
        )
        rows.append(
            f'<tr><th scope="row">{model.label}<small>{model.notebook}</small></th>'
            + "".join(cells)
            + "</tr>"
        )
    return "\n".join(rows)


def _revenue_bars(scores: pd.DataFrame, models: Sequence[ComparedModel]) -> str:
    one_quarter = scores[
        scores["variable"].eq(TargetVariable.REVENUE.value) & scores["horizon"].eq(1)
    ]
    known = _known(one_quarter).set_index("model")["mae"].mul(100)
    new = _new(one_quarter, SHORTEST_HISTORY).set_index("model")["mae"].mul(100)
    names_by_notebook: dict[str, list[str]] = {}
    for model in models:
        names_by_notebook.setdefault(model.notebook, []).append(model.name)
    best_per_notebook = {
        str(known[names].idxmin()) for names in names_by_notebook.values()
    }
    lowest = set(known.nsmallest(LOWEST_ERRORS_SHOWN).index)
    shown = sorted(lowest | best_per_notebook, key=lambda name: known[name])
    label = {model.name: model.label for model in models}
    longest = max(known[shown].max(), new[shown].max())
    return "\n".join(
        f'<div class="comparison"><strong>{label[name]}</strong><ul>'
        + "".join(
            f'<li><span class="bar {side}" style="width:{100 * mae / longest:.1f}%">'
            f'</span><span class="bar-number">{_number(mae)}</span></li>'
            for side, mae in (("a", known[name]), ("b", new[name]))
        )
        + "</ul></div>"
        for name in shown
    )


def _timed(models: Sequence[ComparedModel]) -> list[ComparedModel]:
    return sorted(
        (model for model in models if np.isfinite(model.minutes)),
        key=lambda model: model.minutes,
    )


def _time_bars(models: Sequence[ComparedModel]) -> str:
    timed = _timed(models)
    bars = [
        f'<div class="time-row"><strong>{model.label}</strong><span class="track">'
        f'<span style="width:{100 * model.minutes / timed[-1].minutes:.1f}%"></span>'
        f"</span><span>{_number(model.minutes, 1)}</span></div>"
        for model in timed
    ]
    # NB02 was not timed; a later model without minutes has a time nobody can compare.
    not_comparable = [
        f'<div class="time-row"><strong>{model.label}</strong>'
        '<span class="not-comparable">no comparable</span></div>'
        for model in models
        if np.isnan(model.minutes) and model.notebook != "NB02"
    ]
    return "\n".join(bars + not_comparable)


def _win_cell(share: float) -> str:
    end = WINS if share > 1 / 2 else LOSES
    distance = abs(share - 1 / 2)
    red, green, blue = (EVEN + 2 * distance * (end - EVEN)).round().astype(int)
    text = "#fff" if distance > DARK_CELL else "#172522"
    return (
        f'<td style="background:rgb({red},{green},{blue});color:{text}">'
        f"{_number(100 * share, 0)}</td>"
    )


def _matrix_rows(scores: pd.DataFrame, models: Sequence[ComparedModel]) -> str:
    shares = win_shares(_known(scores)).to_dict("index")
    return "\n".join(
        f'<tr><th scope="row">{model.label}</th>'
        + "".join(
            '<td class="diagonal">—</td>'
            if rival is model
            else _win_cell(shares[model.name][rival.name])
            for rival in models
        )
        + "</tr>"
        for model in models
    )


def _winners(scores: pd.DataFrame) -> pd.Series:
    lowest = scores.groupby(["variable", "horizon"])["mae"].transform("min")
    return scores[scores["mae"].eq(lowest)].set_index(["variable", "horizon"])["model"]


def _winner_rows(winners: pd.Series, models: Sequence[ComparedModel]) -> str:
    short = {model.name: model.short for model in models}
    leader = winners.value_counts().idxmax()
    rows = []
    for variable, label in TARGETS.items():
        cells = []
        for horizon in HORIZONS:
            names = list(winners.loc[[(variable.value, horizon)]])
            style = "leader" if leader in names else ""
            cells.append(
                f'<td class="{style}">{" / ".join(short[name] for name in names)}</td>'
            )
        rows.append(f'<tr><th scope="row">{label}</th>{"".join(cells)}</tr>')
    return "\n".join(rows)


def _leaders(winners: pd.Series, models: Sequence[ComparedModel]) -> str:
    label = {model.name: model.label for model in models}
    counts = Counter(label[name] for name in winners)
    return ", ".join(f"{name} {count}" for name, count in counts.most_common())


def _across(minutes: float, timed: Sequence[ComparedModel]) -> float:
    first, last = log(timed[0].minutes / 1.4), log(timed[-1].minutes * 1.2)
    return 100 * (log(minutes) - first) / (last - first)


def _grid(models: Sequence[ComparedModel]) -> str:
    timed, last_rank = _timed(models), len(models)
    rows = [
        f'<div class="grid-row" style="top:{100 * (rank - 1) / (last_rank - 1):.1f}%">'
        f"<span>{rank}</span></div>"
        for rank in range(1, last_rank + 1, 2)
    ]
    columns = [
        f'<div class="grid-col" style="left:{_across(tick, timed):.1f}%">'
        f"<span>{tick}</span></div>"
        for tick in MINUTE_TICKS
        if timed[0].minutes < tick < timed[-1].minutes * 1.2
    ]
    return "".join(rows + columns)


def _points(scores: pd.DataFrame, models: Sequence[ComparedModel]) -> str:
    """One point per timed model.

    Returns:
        The points as list items, the undominated ones in green.
    """
    # ponytail: labels can overlap where two models cost and score the same;
    # place them by hand when a notebook brings such a pair.
    timed, ranks = _timed(models), mean_ranks(_known(scores), "mae")
    items = []
    best_so_far = np.inf
    for model in timed:
        rank = ranks[model.name]
        across = _across(model.minutes, timed)
        styles = "point"
        if rank < best_so_far:
            styles, best_so_far = "point frontier", rank
        if across > LABEL_LEFT_FROM:
            styles += " left"
        items.append(
            f'<li class="{styles}" style="--x:{across:.1f}%;'
            f'--y:{100 * (rank - 1) / (len(models) - 1):.1f}%"><i></i>'
            f"<span>{model.short} <small>{_number(model.minutes, 0)} min</small></span>"
            "</li>"
        )
    return "".join(items)


def write_charts(
    scores: pd.DataFrame, folder: Path, models: Sequence[ComparedModel] = COMPARED
) -> None:
    """Write both charts into ``folder``, best mean MAE rank first."""
    ranks = mean_ranks(_known(scores), "mae")
    models = sorted(models, key=lambda model: ranks[model.name])
    notebooks = sorted({model.notebook for model in models})
    winners_a = _winners(_known(scores))
    winners_b = _winners(_new(scores, SHORTEST_HISTORY))
    values = {
        "notebooks": f"{notebooks[0]} a {notebooks[-1]}",
        "count": len(models),
        "rank_rows": _rank_rows(scores, models),
        "revenue_bars": _revenue_bars(scores, models),
        "time_bars": _time_bars(models),
        "matrix_heads": "".join(
            f'<th scope="col">{model.short}</th>' for model in models
        ),
        "matrix_rows": _matrix_rows(scores, models),
        "grid": _grid(models),
        "points": _points(scores, models),
        "winners_a": _winner_rows(winners_a, models),
        "winners_b": _winner_rows(winners_b, models),
        "leaders": f"<strong>Tareas con el menor MAE.</strong> "
        f"A: {_leaders(winners_a, models)}. "
        f"B con H = 8: {_leaders(winners_b, models)}.",
        "abbreviations": ", ".join(
            f"{model.short} = {model.label}"
            for model in models
            if model.short != model.label
        ),
    }
    folder.mkdir(parents=True, exist_ok=True)
    for template in TEMPLATES.glob("*.html"):
        page = Template(template.read_text(encoding="utf-8")).substitute(values)
        (folder / template.name).write_text(page, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    write_charts(task_scores(), CHARTS)
