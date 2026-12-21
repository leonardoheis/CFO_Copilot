from collections.abc import Iterable, Iterator
from itertools import product
from typing import NamedTuple

import pandas as pd
from tqdm import tqdm

from app.domain import EvaluationProtocol, TargetVariable


class EvaluationRun(NamedTuple):
    variable: TargetVariable
    protocol: EvaluationProtocol
    n_rows: int


def evaluation_runs(
    records: pd.DataFrame,
    variables: Iterable[TargetVariable],
    protocols: Iterable[EvaluationProtocol],
) -> Iterator[EvaluationRun]:
    """Walk the W&B runs, one per target and protocol, with a progress bar.

    Yields:
        Each run's target, protocol and number of stored records.
    """
    for variable, protocol in tqdm(
        list(product(variables, protocols)), desc="W&B runs", unit="run"
    ):
        of_run = records["variable"].eq(variable) & records["protocol"].eq(protocol)
        yield EvaluationRun(variable, protocol, int(of_run.sum()))
