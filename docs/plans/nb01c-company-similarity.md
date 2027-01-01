# Plan — Do the companies move together, and do they behave alike? (NB01c)

**Status:** started 2026-12-30, after NB05 was merged. The author ran it that
day and the answers are in the notebook and in the thesis. Four rules changed that day, **before
anybody saw a result** (see "Changed before the run").

**Goal.** Understand the 60 companies better, with a small descriptive notebook,
`01c_company_similarity.ipynb`. No spec: nothing else in the project depends on it.

**The question behind it.** NB04 showed that one LightGBM for the 60 companies
beats one per company on all four targets (T1), but not **why**. This notebook looks
for a possible reason in the data: do the companies share the same moments, the same
behaviour, or neither?

**It changes no earlier result.** No model, feature, setting or record changes, and
NB02 to NB05 are not run again. If a finding suggests a new model input, that is a
new experiment with its own spec. PCA here uses all the quarters, so its output
must never become a model input: it would carry the future into the past.

## Three questions

| # | Question | Method | What the author learns |
|---|---|---|---|
| 1 | Do the companies move **at the same time**? | PCA | How much of their changes is one shared movement, and in which years |
| 2 | Is that only a few extreme quarters? | Robust PCA | The shared movement without the shocks, and a list of each company's own shocks |
| 3 | Do they **behave alike**, even at different times? | catch22 features, drawn with PCA, t-SNE and UMAP | A map of the companies: which are similar, and whether a sector stays together |

Questions 1 and 3 are different. Two companies can grow with the same pattern in
different years: PCA on the changes misses it, and the map can show it. Question 3
is the one closest to a global model, which learns patterns that repeat across
companies. A global model does not need the companies to be similar [S6], so no
answer here proves or rejects one.

## Changed before the run (2026-12-30)

| What | Before | Now | Why |
|---|---|---|---|
| Question 2 | Robust PCA alone | Robust PCA, **and** question 1 again without 2020 and 2021 | Robust PCA removes the shocks of one company, not a bad quarter that all of them share. Tested on made-up data: 57 unrelated companies with 3 shared bad quarters gave a "shared movement" of 63 %, 83 % with robust PCA, and 7 % without those quarters |
| Limit for robust PCA | Not written | Each shuffled table goes through robust PCA too | It always makes the shared part look larger, so the plain limit would be too easy to pass |
| "Same behaviour: yes" | The sector rule, or a group in all three maps | **The sector rule alone.** The pairs of companies that are close in all three maps are listed, but decide nothing | The three maps read the same table, so they share some neighbours even without real groups. We found no simple limit for "by chance" |
| catch22 | 22 numbers | 21 | One (`dfa`) cannot be calculated with 64 quarters |

2021 is left out too because the changes are against the year before: a fall in 2020
comes back as a rise in 2021.

## Checked after the run (2026-12-30)

Without 2020 and 2021, operating income passed its limit by 0.006 percentage points
(9.715 % against 9.709 %). The same check with 20,000 shuffled tables instead of 1,000
gave a limit of 9.79 %, so it did not pass; the other three targets passed again. The
rule and the saved result do not change. The author agreed to write operating income
as **not certain without 2020 and 2021**.

## The graphics

NB01 already has the distributions, the box plots, the seasonal profile and the
median over time by group. These are new. Each one has a title that says what to look
for, and a sentence below that says what it shows.

| # | Graphic | What it helps to understand |
|---|---|---|
| **First, see the series** | | |
| G1 | Small line charts, one for each company, by sector | What each series looks like, before any method |
| G2 | One heat map: quarters across, companies down by sector, colour for growth or fall | The whole data in one picture. A vertical stripe is a moment shared by many companies; a horizontal one is a company's own story |
| G3 | Four example companies, each split into trend, season and the rest | The parts of a series. The most seasonal, the least seasonal, the strongest trend and the largest shock: chosen by a rule, not by hand |
| **Question 1** | | |
| G4 | Share explained by each component, beside the shuffled limit | Whether the shared movement is real |
| G5 | The shared movement over time, with the 2020 quarters marked | When the companies moved together |
| G6 | Each company's weight in it, by sector | Who follows the shared movement, and who does not |
| **Question 2** | | |
| G7 | The shared movement on one chart: normal, robust, and without 2020 and 2021 | Whether a few shocks created it |
| G8 | The four example companies, split into shared part, own part and shocks | How much of one company's story is its own |
| **Question 3** | | |
| G9 | The three maps (PCA, t-SNE, UMAP), coloured by sector | Which companies behave alike |
| G10 | Two pairs of series: the closest companies on the features, and the farthest | What "alike" means in real lines. It makes the map easy to believe or to doubt |

G1, G3 and G8 use revenue and operating income only: four targets would repeat the
same message. The others are made for the four targets.

## Methods

| Method | In plain words | Library | Source |
|---|---|---|---|
| PCA | Finds the few movements that many series share | scikit-learn, installed | — |
| Robust PCA | Splits the table into a shared part and a few large shocks | `pyrpca` 1.0.1, new | [S1] |
| catch22 | Describes each series with up to 22 numbers: its shape, memory, extremes | `pycatch22` 1.0.2, new | [S2] |
| Map of series | Places series with similar features close together | The idea behind question 3 | [S3] |
| t-SNE | Draws a map that keeps close neighbours close | scikit-learn, installed | [S4], [S5] |
| UMAP | The same aim, newer and faster | `umap-learn` 0.6.1, new; its dependency `numba` is already installed | [S7] |

**t-SNE and UMAP do not read a time series directly.** They read a table with one
row per company, here the catch22 features. Three limits [S5]:

- The distance between two groups, and the size of a group, mean little.
- They can show groups in random data.
- With about 57 points, the picture can change with the seed and the settings.

So PCA's map is the main one, and the other two check it. A group is reported only
if it appears in all three.

**Newer methods left out:**

| Method | Why not |
|---|---|
| Dynamic factor model (`DynamicFactorMQ`, in statsmodels) | Its advantage is missing data, and only 0.1 % to 0.2 % is missing here. The closest alternative if question 1 needs more |
| Embeddings from a foundation model | The features could not be explained. It can be looked at again in NB06, where those models are used |
| Autoencoders | About 57 companies are too few to train one |
| Clustering with dynamic time warping | It stretches time to match series, which could hide the calendar quarters |

## Data

- Input: the frozen panels in `data/backups/thesis_2026-10-30`, only read.
- **Changes, not levels:** `pooled_yoy_changes`, as in NB01's section 5. Most levels
  grow for 20 years, so they would all look similar.
- **Window: 2010-Q1 to 2025-Q4, 64 quarters.** Only complete companies are used, and
  the notebook names the ones left out. Nothing is filled in. Measured on 2026-12-27:

  | Target | Complete companies | Missing values |
  |---|---|---|
  | Revenue, operating income, free cash flow | 57 of 60 | 0.1 % to 0.2 % |
  | EBITDA | 56 of 60 | 0.2 % |

- Each company is scaled to mean 0 and standard deviation 1, so a very variable
  company does not decide the result alone.
- The window starts after the 2008 crisis. Revenue alone is repeated from 2008-Q1,
  with 55 complete companies, to see how much the crisis changes the answer.

## Rules decided before looking

| Rule | Value | Reason |
|---|---|---|
| "There is a shared movement" | The first component explains more than in 95 % of 1,000 shuffled tables | Even unrelated series give a first component. Each company is shifted in time by a random number of quarters, which keeps its own pattern and breaks the shared dates |
| Robust PCA's `lambda` | 1 / √(longest side of the table) | The value of the paper [S1] |
| A company's own shock | Its largest 20 values in the sparse part | A list short enough to read. It is compared with NB01's outlier register |
| "The shared movement does not depend on a few quarters" | It passes its limit twice more: with robust PCA, and without 2020 and 2021 | Each check removes a different kind of shock |
| Map quality | `trustworthiness`, 5 neighbours | Says how many close neighbours on the map are really close. In scikit-learn |
| t-SNE perplexity; UMAP neighbours | 5, 10 and 15; three seeds each | Both must be well below the number of companies |
| "A sector stays together" | Its silhouette score is higher than in 95 % of 1,000 random sector labels, on the features and not on a map | A map alone can mislead |

These are descriptions of 57 companies, not official tests. No p-value supports a
claim in the thesis alone.

## The conclusion

The notebook ends with **one paragraph for each target and one table for all four**.
The possible conclusions are written now, so the result chooses the text, and not the
other way round. "Same moments" is yes when question 1 and both checks of question 2
pass their limits. "Same behaviour" is yes when the sector rule passes.

| Same moments? | Same behaviour? | Conclusion |
|---|---|---|
| Yes | Yes | The companies share dates, and those of a sector share patterns. Both could help one model for all |
| Yes | No | They react to the same events, each in its own way. The shared part is about the moment, more than about the kind of company |
| No | Yes | Those of a sector follow similar patterns at different times. This is what a global model can learn, so it is a **possible reason** for T1 |
| No | No | We found no similarity with these methods. T1 must have another reason, such as having many more rows to learn from. This agrees with [S6] |

**A second reading, about the macro variables.** At each date a macro variable has the
same value for all the companies, so it can mostly help to explain a **shared**
movement. NB04 found no gain from them (T2).

"Same moments: no" is the small case, and "yes" the large one.

| Shared movement | How it fits with T2 |
|---|---|
| Small | It agrees: there is little for a macro variable to explain |
| Large | It raises a question: the companies do move together, but these macro variables, known one quarter before, did not anticipate it |

**What the author can say in the thesis,** in this order: how much of the changes is
shared, with its number and its limit; whether that depends on a few quarters; whether
sectors stay together; and the row of the table that applies.

**What cannot be said:**
- That similarity **causes** the better forecasts. This notebook does not test it, so
  the words are "a possible reason" and "it agrees with".
- That a different sector or company would behave the same: these are 57 companies.
- That a model must change. NB02 to NB05 stay as they are.

## Steps

### Step 1 — the calculations (test first)

- [x] `uv add --group dev pyrpca pycatch22 umap-learn`. They stay out of the app and
  of the Docker image.
- [x] `src/app/services/diagnostics/similarity.py`, not exported by the package's
  `__init__.py`, as with `optuna_search.py`, so the app never imports them:
  - `complete_changes(panels, *, variable, start, end) -> pd.DataFrame`: quarters by
    companies, scaled
  - `shared_movement(changes) -> SharedMovement`: share explained by each component,
    the first component over time, each company's weight, and the shuffled limit
  - `own_shocks(changes, *, largest) -> pd.DataFrame`: ticker, date and size
  - `series_features(changes) -> pd.DataFrame`: one row per company, 21 columns. The
    features, the maps and the sector rule are in `similarity_maps.py`
- [x] Tests in `tests/services/diagnostics/test_similarity.py`, written first:
  - `test_companies_that_move_together_share_one_component`
  - `test_unrelated_companies_stay_under_the_shuffled_limit`
  - `test_a_single_shock_is_found_and_leaves_the_shared_part_alone`
  - `test_a_company_with_a_gap_is_left_out`
  - `test_the_same_pattern_in_other_years_gives_similar_features`

### Step 2 — the figures

- [x] G1 to G10, in `src/app/services/diagnostics/similarity_figures.py`, with a test
  each. G3 uses NB01's STL settings, so both notebooks show the same parts.

### Step 3 — the notebook

- [x] A first section to see the series (G1 to G3). Then one short section per
  question: the question in plain words, one table, its graphics, and a cell for the
  answer. The four targets.
- [x] A last section, "Conclusion", with both tables above filled in by the results.
- [x] The last cells save `data/reports/nb01c_company_similarity.csv` and send every
  table and figure to W&B, one run per target, `nb01c-similarity-{variable}`.
- [x] **The author runs it.** It trains nothing and needs no GPU.

### Step 4 — write it down

- [x] The answers go to the notebook and to a short paragraph in the thesis's EDA
  chapter, with its limits. The graphics for the thesis are G2, G4 and G9.
- [x] `uv run poe check` passes. Proposed commit: `feat(nb01c): compare the companies`.

## Done when

- The three questions have an answer, "no" included, by the rules above.
- Each target has its row of the conclusion table, and a person who did not see the
  code can explain it from the graphics.
- `git diff` shows no change in the results store, in `config/models.yaml` or in
  notebooks 01 to 05.
- The app starts without the three new libraries.

## Sources

| ID | Source | Link |
|---|---|---|
| S1 | Candès, E. J., Li, X., Ma, Y., Wright, J. (2011). Robust principal component analysis? *Journal of the ACM* 58(3), 11 | https://arxiv.org/abs/0912.3599 |
| S2 | Lubba, C. H. et al. (2019). catch22: CAnonical Time-series CHaracteristics. *Data Mining and Knowledge Discovery* 33(6), 1821–1852. Its series have 24 to 3,750 values; ours have 64 | https://arxiv.org/abs/1901.10200 |
| S3 | Kang, Y., Hyndman, R. J., Smith-Miles, K. (2017). Visualising forecasting algorithm performance using time series instance spaces. *International Journal of Forecasting* 33(2), 345–358 | https://robjhyndman.com/publications/ts-feature-space/ |
| S4 | van der Maaten, L., Hinton, G. (2008). Visualizing data using t-SNE. *Journal of Machine Learning Research* 9, 2579–2605 | https://jmlr.org/papers/v9/vandermaaten08a.html |
| S5 | Wattenberg, M., Viégas, F., Johnson, I. (2016). How to use t-SNE effectively. *Distill* | https://distill.pub/2016/misread-tsne/ |
| S6 | Montero-Manso, P., Hyndman, R. J. (2021). Principles and algorithms for forecasting groups of time series: locality and globality. *International Journal of Forecasting* 37(4), 1632–1653 | https://arxiv.org/abs/2008.00444 |
| S7 | McInnes, L., Healy, J., Melville, J. (2018). UMAP: uniform manifold approximation and projection for dimension reduction | https://arxiv.org/abs/1802.03426 |
