import importlib
import multiprocessing
import sys
from typing import TYPE_CHECKING, cast

import pytest

if TYPE_CHECKING:
    from types import ModuleType


def _create_the_api_without(library: str) -> None:
    # None in sys.modules makes any later import of the library fail.
    sys.modules[library] = cast("ModuleType", None)
    # What uvicorn runs: creating the app wires the container too.
    importlib.import_module("app.api").create_app()


@pytest.mark.parametrize("library", ["lightgbm", "torch", "neuralforecast"])
def test_the_api_starts_without_a_research_library(library: str) -> None:
    # A fresh interpreter: this one has imported the library in other tests.
    child = multiprocessing.get_context("spawn").Process(
        target=_create_the_api_without, args=(library,)
    )

    child.start()
    child.join()

    assert child.exitcode == 0
