from collections.abc import Callable
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from click.testing import CliRunner

from app.data import batch
from app.data.batch import (
    IngestOutcome,
    load_completed,
    pending_tickers,
    record_completed,
    reingest_batch,
)
from app.data.exceptions import (
    DataSourceError,
    RateLimitedError,
    TickerNotFoundError,
)

type ScriptedRun = Callable[[list[IngestOutcome]], tuple[list[str], Path]]
type IngestWith = Callable[[Exception | None], tuple[str, list[Path], dict[str, str]]]


def test_pending_skips_tickers_already_in_the_ledger() -> None:
    all_tickers = ("AAPL", "MSFT", "AMZN")

    pending = pending_tickers(all_tickers, {"MSFT": "2026-09-27T00:00:00+00:00"})

    assert pending == ["AAPL", "AMZN"]


def test_pending_is_empty_once_every_company_is_done() -> None:
    all_tickers = ("AAPL", "MSFT")
    completed = dict.fromkeys(all_tickers, "2026-09-27T00:00:00+00:00")

    assert pending_tickers(all_tickers, completed) == []


def test_ledger_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "reingest_ledger.json"
    completed = {"AAPL": "2026-09-27T00:00:00+00:00"}

    record_completed(path, completed)

    assert load_completed(path) == completed


def test_missing_ledger_reads_as_nothing_completed(tmp_path: Path) -> None:
    assert load_completed(tmp_path / "absent.json") == {}


def test_malformed_ledger_reads_as_nothing_completed(tmp_path: Path) -> None:
    path = tmp_path / "reingest_ledger.json"
    path.write_text('["AAPL"]')

    assert load_completed(path) == {}


@pytest.fixture
def ingest_with(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> IngestWith:
    ledger = tmp_path / "reingest_ledger.json"
    store = SimpleNamespace(path_for=lambda ticker: tmp_path / f"{ticker}.parquet")
    monkeypatch.setattr(batch, "ledger_path", lambda: ledger)
    monkeypatch.setattr(batch, "_panel_tickers", lambda: ("AAPL",))
    monkeypatch.setattr(
        batch, "configure_container", lambda: SimpleNamespace(panel_store=lambda: store)
    )

    def run(failure: Exception | None) -> tuple[str, list[Path], dict[str, str]]:
        written: list[Path] = []

        def fetch_panel(*_args: object) -> pd.DataFrame:
            if failure is not None:
                raise failure
            return pd.DataFrame({"revenue_usd_m": [1.0]})

        monkeypatch.setattr(batch, "fetch_panel", fetch_panel)
        monkeypatch.setattr(
            batch, "write_panel", lambda _panel, path: written.append(path)
        )
        result = CliRunner().invoke(reingest_batch, ["--limit", "1", "--quiet"])
        assert result.exit_code == 0, result.output
        return result.output, written, load_completed(ledger)

    return run


def test_a_fetched_panel_is_written_under_its_ticker(
    ingest_with: IngestWith, tmp_path: Path
) -> None:
    _, written, completed = ingest_with(None)

    assert written == [tmp_path / "AAPL.parquet"]
    assert set(completed) == {"AAPL"}


def test_a_spent_quota_stops_without_writing(ingest_with: IngestWith) -> None:
    output, written, completed = ingest_with(RateLimitedError("quota spent"))

    assert "Stopped early" in output
    assert written == []
    assert completed == {}


@pytest.mark.parametrize(
    "failure", [DataSourceError("down"), TickerNotFoundError("unknown")]
)
def test_a_broken_company_fails_without_writing(
    ingest_with: IngestWith, failure: DataSourceError
) -> None:
    output, written, completed = ingest_with(failure)

    assert "Failed 1: AAPL" in output
    assert written == []
    assert completed == {}


@pytest.fixture
def scripted_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ScriptedRun:
    ledger = tmp_path / "reingest_ledger.json"
    monkeypatch.setattr(batch, "ledger_path", lambda: ledger)

    def run(outcomes: list[IngestOutcome]) -> tuple[list[str], Path]:
        attempted: list[str] = []
        remaining = iter(outcomes)

        def fake_ingest_one(
            ticker: str, _start: date, _end: date, *, quiet: bool
        ) -> IngestOutcome:
            assert quiet
            attempted.append(ticker)
            return next(remaining)

        monkeypatch.setattr(batch, "_ingest_one", fake_ingest_one)
        result = CliRunner().invoke(
            reingest_batch, ["--limit", str(len(outcomes)), "--quiet"]
        )
        assert result.exit_code == 0, result.output
        return attempted, ledger

    return run


def test_batch_continues_past_a_broken_company(scripted_run: ScriptedRun) -> None:
    script = [IngestOutcome.FAILED, IngestOutcome.WRITTEN]

    attempted, ledger = scripted_run(script)

    assert len(attempted) == len(script)
    assert set(load_completed(ledger)) == {attempted[1]}


def test_batch_stops_on_a_spent_quota_keeping_what_it_wrote(
    scripted_run: ScriptedRun,
) -> None:
    script = [
        IngestOutcome.WRITTEN,
        IngestOutcome.QUOTA_EXHAUSTED,
        IngestOutcome.WRITTEN,
    ]

    attempted, ledger = scripted_run(script)

    assert len(attempted) == script.index(IngestOutcome.QUOTA_EXHAUSTED) + 1
    assert set(load_completed(ledger)) == {attempted[0]}
