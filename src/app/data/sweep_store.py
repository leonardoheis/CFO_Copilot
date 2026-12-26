from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import cast

import joblib
from joblib import Parallel, delayed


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

    def run_all[T](
        self, runs: Mapping[str, Callable[[], T]], *, n_jobs: int
    ) -> Iterator[tuple[str, T]]:
        """Load or run every piece, ``n_jobs`` at a time.

        Yields:
            Each piece's name and result as it finishes, in no fixed order.
        """
        # Unordered, so the caller sees every piece as it finishes, not only those
        # behind the slowest one still running.
        yield from Parallel(n_jobs=n_jobs, return_as="generator_unordered")(
            delayed(_named_piece)(self, piece, run) for piece, run in runs.items()
        )


def _named_piece[T](
    store: SweepStore, piece: str, run: Callable[[], T]
) -> tuple[str, T]:
    return piece, store.load_or_run(piece, run)
