import numpy as np
import pandas as pd

from app.services.tabular.learners import FittedLightGbm


def contributions(fitted: FittedLightGbm, rows: pd.DataFrame) -> pd.DataFrame:
    """Each feature's share of each forecast: LightGBM's own TreeSHAP (spec R8).

    Returns:
        One column per feature, then ``base_value``, indexed like ``rows``;
        each row sums to its forecast.
    """
    by_tree = np.asarray(
        fitted.model.predict(rows[list(fitted.features)], pred_contrib=True)
    )
    # The forecast is the trees' sum shrunk afterwards, so each share is too.
    return pd.DataFrame(
        fitted.shrinkage * by_tree,
        index=rows.index,
        columns=[*fitted.features, "base_value"],
    )
