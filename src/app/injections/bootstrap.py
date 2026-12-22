from functools import cache

from .production import Container


@cache
def configure_container() -> Container:
    container = Container()
    # Wiring imports every module of a package: "app" would load the notebook's
    # LightGBM, which the image cannot load (spec R10).
    container.wire(packages=["app.api"])  # pylint: disable=no-member
    return container
