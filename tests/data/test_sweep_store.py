from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Never

import pytest

from app.data import SweepStore

if TYPE_CHECKING:
    from collections.abc import Callable


class Unsaveable:
    """Breaks ``joblib.dump`` partway through writing a piece."""

    def __reduce__(self) -> Never:
        msg = "cannot be saved"
        raise RuntimeError(msg)


def _refuse() -> int:
    msg = "a finished piece ran again"
    raise AssertionError(msg)


def test_a_finished_piece_is_read_back_instead_of_run_again(tmp_path: Path) -> None:
    store = SweepStore(directory=tmp_path)
    store.load_or_run("ets_revenue", lambda: [1.0, 2.0])

    resumed = store.load_or_run("ets_revenue", lambda: [3.0])

    assert resumed == [1.0, 2.0]


def test_pieces_are_kept_apart_by_name(tmp_path: Path) -> None:
    store = SweepStore(directory=tmp_path)
    store.load_or_run("ets_revenue", lambda: [1.0])

    other = store.load_or_run("theta_revenue", lambda: [2.0])

    assert other == [2.0]


def test_a_piece_that_fails_to_save_is_run_again(tmp_path: Path) -> None:
    store = SweepStore(directory=tmp_path)
    with pytest.raises(RuntimeError, match="cannot be saved"):
        store.load_or_run("ets_revenue", lambda: [1.0, Unsaveable()])

    rerun = store.load_or_run("ets_revenue", lambda: [3.0])

    assert rerun == [3.0]


@pytest.mark.parametrize("n_jobs", [1, 2])
def test_a_run_resumes_its_finished_pieces(tmp_path: Path, n_jobs: int) -> None:
    store = SweepStore(directory=tmp_path)
    store.load_or_run("ets", partial(int, 1))
    runs: dict[str, Callable[[], int]] = {"ets": _refuse, "theta": partial(int, 2)}

    pieces = dict(store.run_all(runs, n_jobs=n_jobs))

    assert pieces == {"ets": 1, "theta": 2}
