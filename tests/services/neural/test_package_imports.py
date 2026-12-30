import importlib
import multiprocessing
import sys


def _import_the_neural_package_and_look_for_optuna() -> None:
    importlib.import_module("app.services.neural")
    sys.exit("optuna" in sys.modules)


def test_the_neural_package_does_not_need_optuna() -> None:
    # A fresh interpreter: this one has imported Optuna in other tests.
    child = multiprocessing.get_context("spawn").Process(
        target=_import_the_neural_package_and_look_for_optuna
    )

    child.start()
    child.join()

    assert child.exitcode == 0
