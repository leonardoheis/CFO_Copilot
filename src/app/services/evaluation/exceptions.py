from dataclasses import dataclass

import pandas as pd

from app.data.dates import QUARTERS_PER_YEAR


class EvaluationError(Exception):
    """Base error for the evaluation harness."""


@dataclass
class DatasetHorizonMismatchError(EvaluationError):
    """Raised when a dataset row's dates disagree with the task horizon."""

    expected_horizon: int
    origin: pd.Timestamp
    target: pd.Timestamp

    def __str__(self) -> str:
        gap = "unknown"
        if pd.notna(self.origin) and pd.notna(self.target):
            quarters = (
                (self.target.year - self.origin.year) * QUARTERS_PER_YEAR
                + self.target.quarter
                - self.origin.quarter
            )
            gap = f"h={quarters}"
        return (
            f"Dataset row {self.origin.date()} to {self.target.date()} "
            f"(quarter gap {gap}) does not align with "
            f"task horizon h={self.expected_horizon}"
        )


@dataclass
class EvaluationLeakageError(EvaluationError):
    """Raised when a model could see data from after the origin it forecasts from."""

    origin: pd.Timestamp
    reason: str

    def __str__(self) -> str:
        return f"look-ahead at origin {self.origin:%Y-%m-%d}: {self.reason}"


@dataclass
class UndefinedMetricError(EvaluationError):
    """Raised for a metric that has no meaning on a target, such as MAPE near zero."""

    metric: str
    variable: str

    def __str__(self) -> str:
        return f"{self.metric} is undefined for {self.variable}, which can be zero"


@dataclass
class TooFewOriginsError(EvaluationError):
    """Raised when the data has fewer labelled origins than the protocol scores."""

    requested: int
    available: int

    def __str__(self) -> str:
        return (
            f"asked for {self.requested} labelled origins, "
            f"the data has {self.available}"
        )
