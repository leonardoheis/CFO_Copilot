from pathlib import Path
from typing import Never

import pytest

from app.data import SweepStore


class Unsaveable:
    """Breaks ``joblib.dump`` partway through writing a piece."""

    def __reduce__(self) -> Never:
        msg = "cannot be saved"
        raise RuntimeError(msg)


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
