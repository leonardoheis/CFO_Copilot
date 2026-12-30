from collections.abc import Callable
from functools import partial

import optuna
from optuna.samplers import TPESampler

from app.data.sweep_store import SweepStore
from app.services.evaluation import EvaluationError
from app.services.neural.settings import LstmSetting
from app.services.tabular import LstmOptunaConfig
from app.settings import RANDOM_SEED

# Otherwise every try logs a line, those read from disk included.
optuna.logging.set_verbosity(optuna.logging.WARNING)


def optuna_errors(
    error_of: Callable[[LstmSetting], float],
    *,
    search: LstmOptunaConfig,
    tries: SweepStore,
) -> dict[LstmSetting, float]:
    """Search beyond the grid with TPE, for spec NB05 R5's check only.

    Each try is saved. TPE's choices depend only on its seed and the errors so
    far, so a later run reads the saved tries and continues the same search.
    It refuses the tries of another search.

    Returns:
        Every try's error, in the order they were made.
    """
    errors: dict[LstmSetting, float] = {}

    def error_of_try(trial: optuna.Trial) -> float:
        setting = LstmSetting(
            lookback=trial.suggest_int("lookback", *search.lookback),
            hidden_size=trial.suggest_int("hidden_size", *search.hidden_size, log=True),
            learning_rate=trial.suggest_float(
                "learning_rate", *search.learning_rate, log=True
            ),
            steps=trial.suggest_int("steps", *search.steps, log=True),
        )
        name = f"try_{trial.number:02}"
        saved, error = tries.load_or_run(name, partial(_tried, error_of, setting))
        if saved != setting:
            message = f"{name} was saved for another setting: {saved}, not {setting}"
            raise EvaluationError(message)
        errors[setting] = error
        return error

    study = optuna.create_study(sampler=TPESampler(seed=RANDOM_SEED))
    study.optimize(error_of_try, n_trials=search.trials)
    return errors


def _tried(
    error_of: Callable[[LstmSetting], float], setting: LstmSetting
) -> tuple[LstmSetting, float]:
    return setting, error_of(setting)
