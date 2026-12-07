from collections.abc import Callable
from pathlib import Path
from typing import cast

import joblib


class SweepStore:
    """Each finished piece of a long sweep on disk, so a rerun resumes it."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def load_or_run[T](self, piece: str, run: Callable[[], T]) -> T:
        """Load ``piece`` if a previous run finished it, else run and save it.

        Returns:
            The piece's result.
        """
        path = self._directory / f"{piece}.joblib"
        if path.exists():
            return cast("T", joblib.load(path))
        result = run()
        self._directory.mkdir(parents=True, exist_ok=True)
        # Renamed only once complete: an interrupted save leaves nothing to resume.
        pending = path.with_suffix(".pending")
        joblib.dump(result, pending)
        pending.replace(path)
        return result
