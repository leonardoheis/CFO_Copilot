import importlib
import multiprocessing
import sys
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from types import ModuleType


def _create_the_api_without_lightgbm() -> None:
    # None in sys.modules makes any later `import lightgbm` fail.
    sys.modules["lightgbm"] = cast("ModuleType", None)
    # What uvicorn runs: creating the app wires the container too.
    importlib.import_module("app.api").create_app()


def test_the_api_starts_without_lightgbm() -> None:
    # A fresh interpreter: this one has imported LightGBM in other tests.
    child = multiprocessing.get_context("spawn").Process(
        target=_create_the_api_without_lightgbm
    )

    child.start()
    child.join()

    assert child.exitcode == 0
