from datetime import date
from typing import Annotated, NamedTuple, Self
from uuid import uuid4

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.domain import EvaluationProtocol, TargetVariable
from app.services.features.transforms import MAX_HORIZON, TargetArm, arms_for
from app.settings import RANDOM_SEED

UnitInterval = Annotated[float, Field(gt=0.0, lt=1.0)]


def _strictly_ascending[T: (float, int)](values: tuple[T, ...]) -> tuple[T, ...]:
    if list(values) != sorted(set(values)):
        message = f"must be strictly ascending, got {values}"
        raise ValueError(message)
    return values


class EvaluationSettings(BaseModel):
    """The fixed choices every model is scored under.

    Interval levels, origins and history lengths come from
    ``docs/specs/nb02-evaluation-harness.md`` (requirements R2, R3 and R8).
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    interval_levels: Annotated[
        tuple[UnitInterval, ...], AfterValidator(_strictly_ascending)
    ] = (0.80, 0.90, 0.95)
    n_origins: int = Field(default=16, ge=1)
    # Quarters of the held-out company's own history; "all" is not truncated.
    histories: Annotated[
        tuple[Annotated[int, Field(ge=1)], ...], AfterValidator(_strictly_ascending)
    ] = (8, 12, 20, 40)
    # Earlier origins whose errors calibrate an interval; it reaches back before
    # the first reported origin so that origin already has errors to use.
    calibration_window: int = Field(default=12, ge=1)
    # ACI's gamma. Gibbs and Candès use 0.005 over thousands of steps; 16
    # origins need a larger step to correct anything.
    aci_step: float = Field(default=0.2, gt=0.0, lt=1.0)
    # Protocol B: a held-out company's error scale (MASE and the interval)
    # leans on its sector peers', which count as this many errors. At H = 8
    # the company has 1 to 4 of its own, too few to trust alone (spec R8).
    scale_prior_errors: int = Field(default=8, ge=0)
    seed: int = RANDOM_SEED
    # NB02 plan step 18 documents compatibility with the saved baseline scores.
    harness_version: str = "nb02-v1.3.0"


class PieceKey(NamedTuple):
    """One model scored on one target, horizon and protocol of a long run."""

    model: str
    variable: TargetVariable
    horizon: int
    protocol: EvaluationProtocol

    @property
    def name(self) -> str:
        """The piece's file name in its sweep folder."""
        return f"{self.model}_{self.variable.value}_h{self.horizon}_{self.protocol}"


class RunProvenance(BaseModel):
    """What a stored result was produced with, so it can be reproduced."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    harness_version: str
    data_freeze: str
    git_commit: str = Field(pattern=r"^[0-9a-f]{40}$")
    run_id: str = Field(default_factory=lambda: f"run-{uuid4().hex}")


class ForecastTask(BaseModel):
    """What one evaluation scores: a target variable, in one arm, at one horizon."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    variable: TargetVariable
    arm: TargetArm
    horizon: int = Field(ge=1, le=MAX_HORIZON)

    @model_validator(mode="after")
    def _arm_belongs_to_variable(self) -> Self:
        if self.arm not in arms_for(self.variable):
            message = f"{self.variable} cannot be forecast in the {self.arm} arm"
            raise ValueError(message)
        return self


class PointMetrics(BaseModel):
    """One group's point metrics on the shared error scale; MAPE on levels.

    A group with a missing prediction keeps its counts and has NaN metrics:
    scoring a model on fewer rows than the baselines would flatter it.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    rows: int = Field(ge=0)
    missing: int = Field(ge=0)
    mae: float
    rmse: float
    mase: float
    oos_r2: float
    # Revenue only: a signed target can be zero, where a percentage explodes.
    mape: float | None = None


class IntervalMetrics(BaseModel):
    """One group's interval metrics at one level, on the shared error scale.

    A group with a missing interval keeps its counts and has NaN metrics, as in
    ``PointMetrics``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    rows: int = Field(ge=0)
    missing: int = Field(ge=0)
    # Share of actual values inside their interval; nominal is the level.
    coverage: float
    mean_width: float
    # Width plus 2 / (1 - level) per unit the actual value falls outside, so a
    # narrow interval that misses pays for it (Winkler, 1972); lower is better.
    mean_winkler_score: float


class DieboldMarianoTest(BaseModel):
    """A model's absolute errors against the baseline to beat's (spec R9).

    NaN when a prediction is missing, as in ``PointMetrics``.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    origins: int = Field(ge=0)
    # Negative when the model's errors are smaller.
    statistic: float
    # Two-sided, on Student's t with origins - 1 degrees of freedom.
    p_value: float


class EvaluationRecord(BaseModel):
    """One scored forecast at one interval level: a row of the results store.

    ``*_scaled`` values are on the shared error scale (see ``on_error_scale``);
    ``*_level`` values are in the target's own units. A missing prediction
    stays ``None``: it counts as the model's failure instead of being dropped.
    Fields follow ``docs/specs/nb02-evaluation-harness.md``, requirements R4
    and R10.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", use_enum_values=True)

    model: str
    variable: TargetVariable
    arm: TargetArm
    protocol: EvaluationProtocol
    # Protocol B only: quarters of history kept, None for all of it. The
    # held-out company is the record's own ticker.
    history: int | None = Field(default=None, ge=1)
    ticker: str
    sector: str
    origin_date: date
    target_date: date
    horizon: int = Field(ge=1, le=MAX_HORIZON)
    # The interval level; None for a point forecast without an interval.
    level: UnitInterval | None = None
    y_scaled: float
    y_level: float
    y_hat_scaled: float | None
    y_hat_level: float | None
    lower_scaled: float | None = None
    upper_scaled: float | None = None
    harness_version: str
    data_freeze: str
    git_commit: str
    run_id: str | None = None

    @model_validator(mode="after")
    def _history_belongs_to_protocol_b(self) -> Self:
        if self.protocol == "A" and self.history is not None:
            message = "Protocol A has no history truncation"
            raise ValueError(message)
        return self

    @model_validator(mode="after")
    def _interval_is_ordered(self) -> Self:
        if (
            self.lower_scaled is not None
            and self.upper_scaled is not None
            and self.lower_scaled > self.upper_scaled
        ):
            message = f"lower {self.lower_scaled} exceeds upper {self.upper_scaled}"
            raise ValueError(message)
        return self

    @model_validator(mode="after")
    def _target_follows_origin(self) -> Self:
        if self.target_date <= self.origin_date:
            message = (
                f"target {self.target_date} is not after origin {self.origin_date}"
            )
            raise ValueError(message)
        return self
