import importlib
import multiprocessing
import sys
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from types import ModuleType


def _import_the_tabular_package_without_optuna() -> None:
    # None in sys.modules makes any later `import optuna` fail.
    sys.modules["optuna"] = cast("ModuleType", None)
    importlib.import_module("app.services.tabular")


def test_the_tabular_package_does_not_need_optuna() -> None:
    # A fresh interpreter: this one has imported Optuna in other tests.
    child = multiprocessing.get_context("spawn").Process(
        target=_import_the_tabular_package_without_optuna
    )

    child.start()
    child.join()

    assert child.exitcode == 0
