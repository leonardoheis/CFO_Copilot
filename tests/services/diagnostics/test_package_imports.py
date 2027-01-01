import importlib
import multiprocessing
import sys

RESEARCH_LIBRARIES = {"pyrpca", "pycatch22", "umap"}


def _import_the_package_and_look_for_research_libraries() -> None:
    importlib.import_module("app.services.diagnostics")
    sys.exit(bool(RESEARCH_LIBRARIES & set(sys.modules)))


def test_the_diagnostics_package_does_not_need_the_similarity_libraries() -> None:
    # A fresh interpreter: this one has imported them in other tests.
    child = multiprocessing.get_context("spawn").Process(
        target=_import_the_package_and_look_for_research_libraries
    )

    child.start()
    child.join()

    assert child.exitcode == 0
