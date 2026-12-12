from pathlib import Path

import joblib

from app.domain import TargetVariable, short_target_name


class ModelStore:
    """Keep each notebook's trained models under one directory (local-models plan).

    Usage::

        store = container.model_store()
        store.save(fits, notebook="nb03", family="ets", variable=variable, horizon=1)
    """

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def path_for(
        self, *, notebook: str, family: str, variable: TargetVariable, horizon: int
    ) -> Path:
        """The master plan's artifact name, ``model_{family}_{variable}_h{h}``.

        Returns:
            The model's file under the notebook's folder.
        """
        target = short_target_name(variable)
        name = f"model_{family}_{target}_h{horizon}.joblib"
        return self._directory / notebook / name

    def save(
        self,
        model: object,
        *,
        notebook: str,
        family: str,
        variable: TargetVariable,
        horizon: int,
    ) -> Path:
        """Write ``model`` under the master plan's artifact name.

        Returns:
            The written file.
        """
        path = self.path_for(
            notebook=notebook, family=family, variable=variable, horizon=horizon
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, path)
        return path
