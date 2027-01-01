from collections import Counter
from collections.abc import Sequence
from itertools import combinations
from typing import Final, NamedTuple, Protocol, cast

import numpy as np
import numpy.typing as npt
import pandas as pd
from pycatch22 import catch22_all
from scipy.spatial.distance import pdist, squareform
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE, trustworthiness
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from umap.umap_ import UMAP

from app.services.diagnostics.similarity import CHANCE_QUANTILE, SHUFFLES
from app.settings import RANDOM_SEED

# t-SNE's perplexity and UMAP's neighbours; both must stay well below 57 companies.
NEIGHBOUR_COUNTS: Final = (5, 10, 15)
SEEDS: Final = (0, 1, 2)
CLOSE_NEIGHBOURS: Final = 5
_POINT: Final = ["x", "y"]


class _Drawing(Protocol):
    def fit_transform(
        self, values: npt.NDArray[np.float64]
    ) -> npt.NDArray[np.float64]: ...


class _UmapFactory(Protocol):
    """The ``UMAP`` constructor arguments this module passes; it has no types."""

    def __call__(
        self,
        *,
        n_neighbors: int,
        random_state: int,
        n_jobs: int,
        compatibility_layout: bool,
    ) -> _Drawing: ...


_untyped_umap = cast("_UmapFactory", UMAP)


class CompanyMap(NamedTuple):
    """One drawing of the companies; ``neighbours`` and ``seed`` are 0 for PCA."""

    method: str
    neighbours: int
    seed: int
    points: pd.DataFrame
    trustworthiness: float


class SectorCohesion(NamedTuple):
    """How closely each sector stays together, and what chance alone gives."""

    silhouette: float
    chance_limit: float

    @property
    def is_above_chance(self) -> bool:
        return self.silhouette > self.chance_limit


def series_features(changes: pd.DataFrame) -> pd.DataFrame:
    """Describe each company's changes with the catch22 numbers.

    Returns:
        One row per company, one column per feature that its length allows.
    """
    described = {
        ticker: catch22_all(values.tolist(), short_names=True, mask_nans=False)
        for ticker, values in changes.items()
    }
    return pd.DataFrame.from_dict(
        {
            ticker: dict(zip(result["short_names"], result["values"], strict=True))
            for ticker, result in described.items()
        },
        orient="index",
    ).dropna(axis="columns")


def scaled_features(features: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        StandardScaler().fit_transform(features),
        index=features.index,
        columns=features.columns,
    )


def extreme_pairs(features: pd.DataFrame) -> pd.DataFrame:
    """Find the two companies most alike, and the two least alike.

    Returns:
        ``left, right`` for the rows ``closest`` and ``farthest``.
    """
    distances = squareform(pdist(scaled_features(features)))
    rows, columns = np.triu_indices(len(features), k=1)
    of_pair = distances[rows, columns]
    chosen = [int(of_pair.argmin()), int(of_pair.argmax())]
    return pd.DataFrame(
        {
            "left": features.index[rows[chosen]],
            "right": features.index[columns[chosen]],
        },
        index=["closest", "farthest"],
    )


def _umap(*, neighbours: int, seed: int) -> _Drawing:
    # UMAP 0.6 warns unless both are set: a fixed seed needs one thread, and the
    # layout is the one of the versions before it.
    return _untyped_umap(
        n_neighbors=neighbours, random_state=seed, n_jobs=1, compatibility_layout=True
    )


def company_maps(
    features: pd.DataFrame,
    *,
    neighbour_counts: Sequence[int] = NEIGHBOUR_COUNTS,
    seeds: Sequence[int] = SEEDS,
) -> list[CompanyMap]:
    """Draw the companies with PCA, and with t-SNE and UMAP at every setting.

    Returns:
        One map per method, neighbour count and seed, PCA's first.
    """
    scaled = scaled_features(features).to_numpy()
    drawings: list[tuple[str, int, int, _Drawing]] = [
        ("PCA", 0, 0, PCA(n_components=2, random_state=RANDOM_SEED))
    ]
    drawings += [
        ("t-SNE", count, seed, TSNE(perplexity=count, random_state=seed))
        for count in neighbour_counts
        for seed in seeds
    ]
    drawings += [
        ("UMAP", count, seed, _umap(neighbours=count, seed=seed))
        for count in neighbour_counts
        for seed in seeds
    ]
    maps = []
    for method, count, seed, drawing in drawings:
        points = drawing.fit_transform(scaled)
        maps.append(
            CompanyMap(
                method=method,
                neighbours=count,
                seed=seed,
                points=pd.DataFrame(points, index=features.index, columns=_POINT),
                trustworthiness=float(
                    trustworthiness(scaled, points, n_neighbors=CLOSE_NEIGHBOURS)
                ),
            )
        )
    return maps


def _mutual_neighbours(points: pd.DataFrame, neighbours: int) -> set[tuple[str, str]]:
    distances = squareform(pdist(points))
    np.fill_diagonal(distances, np.inf)
    nearest = distances.argsort(axis=1)[:, :neighbours]
    near = {
        str(ticker): set(points.index[positions])
        for ticker, positions in zip(points.index, nearest, strict=True)
    }
    return {
        (left, right)
        for left, right in combinations(sorted(near), 2)
        if right in near[left] and left in near[right]
    }


def pairs_close_in_every_method(
    maps: Sequence[CompanyMap], *, neighbours: int = CLOSE_NEIGHBOURS
) -> pd.DataFrame:
    """List the pairs that PCA, t-SNE and UMAP all draw close together.

    Close means that each is among the other's nearest companies, in more than
    half of the method's maps: one lucky seed is not enough.

    Returns:
        ``left, right``, one row per pair.
    """
    drawn = Counter(company_map.method for company_map in maps)
    close = Counter(
        (company_map.method, pair)
        for company_map in maps
        for pair in _mutual_neighbours(company_map.points, neighbours)
    )
    methods_that_agree = Counter(
        pair for (method, pair), times in close.items() if times > drawn[method] / 2
    )
    pairs = sorted(
        pair for pair, methods in methods_that_agree.items() if methods == len(drawn)
    )
    return pd.DataFrame(pairs, columns=["left", "right"])


def sector_cohesion(
    features: pd.DataFrame, sectors: pd.Series, *, shuffles: int = SHUFFLES
) -> SectorCohesion:
    """Compare the sectors' silhouette with that of shuffled sector labels.

    Measured on the features, not on a map: a map alone can mislead.

    Returns:
        The silhouette and the limit that chance rarely passes.
    """
    distances = squareform(pdist(scaled_features(features)))
    labels = sectors.loc[features.index].astype(str).to_numpy()
    rng = np.random.default_rng(RANDOM_SEED)
    by_chance = [
        float(
            silhouette_score(
                distances,
                rng.permutation(labels),
                metric="precomputed",
                random_state=RANDOM_SEED,
            )
        )
        for _ in range(shuffles)
    ]
    return SectorCohesion(
        silhouette=float(
            silhouette_score(
                distances, labels, metric="precomputed", random_state=RANDOM_SEED
            )
        ),
        chance_limit=float(np.quantile(by_chance, CHANCE_QUANTILE)),
    )
