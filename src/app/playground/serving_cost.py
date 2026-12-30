import json
import re
import sys
import time
from pathlib import Path

import joblib


def _peak_memory_mb() -> float:
    """Read the most memory this process ever used, from Linux.

    Returns:
        The megabytes, libraries included.
    """
    status = Path("/proc/self/status").read_text(encoding="utf-8")
    (kibibytes,) = re.findall(r"^VmHWM:\s+(\d+) kB$", status, flags=re.MULTILINE)
    return int(kibibytes) * 1024 / 1e6


def main(started: float, model_file: Path, row_file: Path) -> None:
    """Forecast one row twice and print what it cost, as one JSON line (NB05 R13)."""
    model, row = joblib.load(model_file), joblib.load(row_file)
    model.predict(row)
    start_seconds = time.time() - started

    # The first forecast also prepares the library, so the second one is timed.
    before = time.perf_counter()
    model.predict(row)
    forecast_seconds = time.perf_counter() - before

    cost = {
        "model": model_file.stem,
        "start_seconds": round(start_seconds, 3),
        "forecast_seconds": round(forecast_seconds, 4),
        "peak_memory_mb": round(_peak_memory_mb(), 1),
        "model_mb": round(model_file.stat().st_size / 1e6, 3),
    }
    sys.stdout.write(f"{json.dumps(cost)}\n")


if __name__ == "__main__":
    main(float(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
