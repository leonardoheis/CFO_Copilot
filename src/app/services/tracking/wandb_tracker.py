import importlib
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Protocol

import pandas as pd
from matplotlib.figure import Figure
from pydantic import BaseModel, ConfigDict, Field

from app.services.tracking.config import RunConfig, WandbSettings
from app.services.tracking.exceptions import (
    MissingApiKeyError,
    TrackingUnavailableError,
)


class _RawRun(Protocol):
    def log(self, data: dict[str, object]) -> None: ...
    def log_artifact(self, artifact: object) -> None: ...
    def finish(self) -> None: ...


def import_wandb() -> ModuleType:
    """Import wandb on first use so the image runs without the research group.

    Returns:
        The imported ``wandb`` module.

    Raises:
        TrackingUnavailableError: wandb is not installed.
    """
    try:
        return importlib.import_module("wandb")
    except ImportError as error:
        message = "wandb is not installed; run `uv sync --group research`"
        raise TrackingUnavailableError(message) from error


class WandbRun:
    def __init__(self, run: _RawRun, wandb: ModuleType) -> None:
        self._run = run
        self._wandb = wandb

    def log_metrics(self, metrics: Mapping[str, float]) -> None:
        self._run.log(dict(metrics))

    def log_table(self, name: str, table: pd.DataFrame) -> None:
        # wandb.Table accepts only str or int column labels; a cross-tab or pivot
        # over a float or numpy column produces other types.
        self._run.log({name: self._wandb.Table(dataframe=table.rename(columns=str))})

    def log_figure(self, name: str, figure: Figure) -> None:
        self._run.log({name: self._wandb.Image(figure)})

    def log_html(self, name: str, path: Path) -> None:
        self._run.log({name: self._wandb.Html(path.read_text(encoding="utf-8"))})

    def log_dataset(self, name: str, path: Path) -> None:
        self._log_artifact(name, path, kind="dataset")

    def log_model(self, name: str, path: Path) -> None:
        self._log_artifact(name, path, kind="model")

    def _log_artifact(self, name: str, path: Path, *, kind: str) -> None:
        artifact = self._wandb.Artifact(name, type=kind)
        artifact.add_file(str(path))
        self._run.log_artifact(artifact)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _timestamped(name: str, clock: Callable[[], datetime]) -> str:
    return f"{name}-{clock():%Y%m%dT%H%M%SZ}"


class WandbTracker(BaseModel):
    """Start W&B runs; offline mode keeps a tracking outage from blocking work."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    settings: WandbSettings
    clock: Callable[[], datetime] = Field(default=_utc_now, exclude=True)

    @contextmanager
    def start_run(
        self, name: str, config: RunConfig, *, job_type: str
    ) -> Generator[WandbRun]:
        """Open a run and finish it however the body exits.

        ``name`` becomes the W&B group; the display name adds the UTC start time
        so reruns stay grouped yet distinguishable.

        Yields:
            A handle for logging metrics, tables, figures, HTML and datasets.
        """
        with self._opened(
            name=_timestamped(name, self.clock),
            group=name,
            job_type=job_type,
            config=config.model_dump(mode="json"),
        ) as run:
            yield run

    @contextmanager
    def continue_run(self, run_id: str) -> Generator[WandbRun]:
        """Reopen a finished run to add to it, and finish it again.

        Yields:
            A handle for logging to the same run.
        """
        wandb = import_wandb()
        # The run's metadata names the commit that produced its results; the
        # commit that adds to it later must not replace it.
        keep_metadata = wandb.Settings(
            console="off",
            disable_git=True,
            disable_job_creation=True,
            save_code=False,
            x_disable_meta=True,
            x_save_requirements=False,
        )
        with self._opened(id=run_id, resume="must", settings=keep_metadata) as run:
            yield run

    @contextmanager
    def _opened(self, **identity: object) -> Generator[WandbRun]:
        wandb = import_wandb()
        self._login_when_online(wandb)
        self.settings.run_directory.mkdir(parents=True, exist_ok=True)
        run = wandb.init(
            dir=str(self.settings.run_directory),
            project=self.settings.project,
            entity=self.settings.entity,
            mode=self.settings.mode,
            **identity,
        )
        try:
            yield WandbRun(run, wandb)
        finally:
            run.finish()

    def _login_when_online(self, wandb: ModuleType) -> None:
        if self.settings.mode != "online":
            return
        if not self.settings.api_key:
            message = "WANDB_MODE is online but WANDB_API_KEY is empty; set it in .env"
            raise MissingApiKeyError(message)
        wandb.login(key=self.settings.api_key)
