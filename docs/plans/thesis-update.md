# Plan — Update the thesis from a project run (reusable)

Brings `C:\Users\leona\source\repos\cfo-copilot-thesis` (`main.tex`,
`figuras/`, the `RESUMEN_*.md` notes) in line with a finished run of the
project. Run it once per **data freeze**, never after each re-ingest: the
thesis cites one dataset version, and SEC filings keep restating recent
quarters (the 2026-10 Q3 10-Qs changed 14 companies' 2025-Q3 rows).

The first part is the procedure; the last section is a log of rounds, newest
first. Add a round there instead of rewriting the procedure.

## 0. Preconditions

- The notebooks of this round (NB00, NB01, NB01b, later NB02+) were run by the
  author with a restarted kernel and logged to W&B.
- `uv run poe check` is green in `CFO_Copilot`.
- `git status` in the thesis repo is read first. Uncommitted edits there are
  the author's: edit around them, never overwrite or revert them.
- Nothing is committed or pushed in either repo without explicit permission.

## 1. Freeze the dataset

1. Copy `data/processed/`, `data/features/` and `data/reports/` to
   `data/backups/thesis_<YYYY-MM-DD>/` (git-ignored).
2. Record in the round log: the window (`--start`/`--end`), the ingest date,
   the `CFO_Copilot` commit (or "uncommitted"), and the W&B run IDs used.
3. From here on the thesis numbers come only from this copy and these runs.

## 2. Build the change ledger

Compare the frozen outputs with the previous round's frozen copy (or the
copy the last round names). For each quantity the thesis cites, record
old value, new value and cause, in the round log:

| Output | Thesis use |
|---|---|
| `panel_long.parquet` shape, structural-break rows | NB00 section, data dictionary |
| `data/reports/nb01_outlier_register.csv` | register total and per-column counts, top series |
| NB01 decision tables (one per target) | "Decisiones para la etapa de modelado" table |
| NB01 diagnostics (Ljung–Box, seasonality, d) | temporal-behaviour results |
| NB01 correlations, macro sensitivity, feature-group ablation scores | correlations and Feature Engineering results |
| `data/reports/nb01b_transform_comparison.csv` | NB01b table and sector exceptions |
| `src/app/data/sources/fred/source.py`, `data/schema.py` | data dictionary (series IDs, column names) |
| `config/structural_breaks.yaml`, `config/companies.yaml` (withheld quarters) | breaks list, scraper problems, missing-value reasons |

Only a quantity that moved, or a definition that changed, becomes an edit.

## 3. Locate every citation of a changed quantity

For each ledger row, search `main.tex` for the **old** value in the thesis's
formats: decimal comma (`0{,}05`, `1,108`), thin-space thousands (`99\,031`),
percent (`25\,\%`), and the column name with escaped underscores
(`gdp\_yoy`). Also search the conclusions, the appendix and the figure
captions; a number often appears in more than one section. List each hit
(section and line) in the round log before editing.

## 4. Edit `main.tex`

- Spanish, the thesis's existing voice and terms (trimestre `2026-Q2`,
  variable objetivo, quiebre estructural, registro de atípicos).
- One targeted replacement per hit; no rewrites of untouched paragraphs.
- A changed definition (a FRED series, a rule in ingestion) is updated where it
  is defined (method or data dictionary) and wherever a result depends on it.
- A new limitation or accepted defect goes to "Puntos fuertes y limitaciones"
  and, if it changes a modelling decision, to "Decisiones para la etapa de
  modelado".
- Citations through `\parencite{key}`; a new source is added to
  `references.bib`, never inline.

## 5. Refresh the figures

The figures are W&B images logged by the notebooks, stored locally under
`wandb/run-*/files/media/images/<key>_<step>_<hash>.png`. Each run's
`files/config.yaml` holds `target_variable`; take the latest run per
(key, target) from this round's run IDs.

| W&B key | Thesis file (`figuras/eda/`) |
|---|---|
| `target_distribution` | `objetivo_distribucion<suffix>.png` |
| `target_by_segment_boxplots` | `objetivo_por_segmento<suffix>.png` |
| `seasonal_strength` | `fuerza_estacional<suffix>.png` |
| `seasonal_profile` | `perfil_estacional<suffix>.png` |
| `median_timeline` | `mediana_temporal<suffix>.png` |
| `feature_ranking_h1`, `feature_ranking_h4` | `ranking_features_h1<suffix>.png`, `ranking_features_h4<suffix>.png` |
| `macro_sensitivity_heatmap` | `sensibilidad_macro_sector<suffix>.png` |
| `change_distributions`, `change_boxplots` | `cambios_interanuales_hist.png`, `cambios_interanuales_box.png` |
| `correlation_heatmap` | `correlacion_spearman.png` |
| `register_counts`, `register_top_series` | `registro_atipicos_conteo.png`, `registro_atipicos_series.png` |
| `categories` | `sectores_regimenes.png` |
| `transform_comparison_boxplots` (NB01b) | `transformaciones_{ingresos,operating_income,ebitda,fcf}.png` |

`<suffix>`: none for revenue, `_operating_income`, `_ebitda`, `_fcf`.
Confirmed on the 2026-10-30 round.

Replace only figures whose underlying output changed (step 2), keeping
the file names, so `\includegraphics` lines do not move.

### The cumulative comparison (every notebook from NB05 to NB08)

`sec:comparacion-acumulada`, the last section of the results chapter, compares
every model so far. A new notebook adds its models there, not in its own
section:

1. Add one `ComparedModel` per registered model (no variants) to `COMPARED` in
   `src/app/playground/model_comparison.py`: name, labels, notebook, run ID,
   minutes over both protocols. Say in both templates' notes how they were
   timed.
2. Regenerate both charts and print them, from a Bash console:

   ```bash
   OUT=../cfo-copilot-thesis/figuras/comparacion
   uv run python -m app.playground.model_comparison_charts
   cp build/model_comparison/*.html "$OUT"
   for chart in clasificacion_modelos comparaciones_modelos; do
     "/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" --headless \
       --no-pdf-header-footer --print-to-pdf="$(cygpath -wa "$OUT/$chart.pdf")" \
       "file:///$(cygpath -ma "$OUT/$chart.html")"
   done
   ```

3. Rewrite the section's reading of the results, its model count and both
   captions. Mean ranks are relative to the models compared: adding one moves
   the others, so never compare ranks between two versions.
4. NB08 replaces "Selección final en NB08" with the decision table, the tests
   and the conclusions.

## 6. Compile and check

```bash
cd /c/Users/leona/source/repos/cfo-copilot-thesis
latexmk -pdf -interaction=nonstopmode -file-line-error main.tex
```

- No `undefined` references or citations in `main.log`; no overfull box new
  to this round in a table that was edited.
- Page count and table/figure lists (`main.lof`, `main.lot`) as expected.
- Search `main.tex` once more for every old value of the ledger: none left,
  unless the text cites it on purpose as "before" (as the register paragraph
  does for corrected defects).

## 7. Write the round summary

A `RESUMEN_<topic>.md` in the thesis repo, in Spanish and in the style of
`RESUMEN_CORRECCIONES_DATOS_Y_EDA.md`: what changed in the data, why, what it
implies for the modelling, and what changed in `main.tex`. Then summarize the
edited files to the author and wait; the author commits.

## Round log

### 2026-12-30 — NB01c, company similarity

**Status:** written, not committed; the author reviews and commits it.

Not a data round: NB01c reads the `thesis_2026-10-30` data. Numbers:
`data/reports/nb01c_company_similarity.csv`; plan: `nb01c-company-similarity.md`.

`main.tex`:

| Location | Change |
|---|---|
| New `sec:met-nb01c` (Metodología) | the three questions, the method of each and the rules fixed before the run |
| New `sec:res-nb01c` (Resultados, after NB01b) | `tab:similitud`, three revenue figures, the reading and the limits |
| Chapter scope | NB01c's run date |

Operating income without 2020 and 2021 is written as not conclusive: it passed by
less than 0.01 percentage points, and not with 20,000 shuffled tables.

`references.bib`, five entries: `jolliffe2016principal`, `candes2011robust`,
`rousseeuw1987silhouettes` (checked at their DOI), `vandermaaten2008tsne` (JMLR) and
`mcinnes2018umap` (arXiv). `lubba2019catch22` was already there.

Figures, `figuras/eda/similitud_*_ingresos.png` (3): the notebook's G2, G4 and G9 for
revenue. Compile: 138 pages, no undefined references; the three overfull boxes are
in the bibliography.

### 2026-12-30 — NB05, the LSTM

**Status:** written, not committed; the author reviews and commits it.

Not a data round: NB05 ran on the `thesis_2026-10-30` freeze, so steps 1–3 and the
NB00/NB01 figures do not apply. Inputs: run
`run-8f0f8b139ae549a8b15cc4805229e570` at `52ae788` (harness `nb02-v1.3.0`); spec
`nb05-neural-models.md` and note `nb05-results.md`.

`main.tex`:

| Location | Change |
|---|---|
| New `sec:met-nb05` (Metodología) | what the LSTM reads, the settings chosen once, the Optuna check, the 10 groups of 6, the official test, the five seeds, why not NHITS or TFT |
| New `sec:res-nb05` (Resultados) | `tab:prueba-nb05`, `tab:mae-nb05`, `tab:grupos-nb05`, `tab:intervalos-nb05`, `tab:costo-nb05`, two revenue figures, the limits, the failure at 8 quarters and h = 4, four papers |
| Introduction, the LSTM | "ideal for…" softened, with a link to the result |
| `tab:notebooks`, exit criteria, chapter scope | the LSTM only; NB05 added |
| Sin conjunto de validación | corrected: the LSTM chooses its setting once, on data up to 2015 |
| `sec:comparacion-acumulada` | 14 models; the LSTM's place, the 54-against-59 warning, and why its time is not comparable |

- **The LSTM in Protocol B's chart.** R4 of the spec said "never" beside NB04's
  models. It was relaxed for this descriptive section only, after the results were
  read; the reasons are in R4.
- **The interval table** was computed from the stored records: Protocol A, 80 %
  level, 953 to 956 rows per model and target at h = 1, Winkler on the common scale.
- **ETS's costs** were measured for this round (`nb05-results.md`, 4.6).

`references.bib`, five entries: `choi2021boosting` (read at the workshop's site),
`makridakis2018statistical` and `greff2017lstm` (checked at their DOI),
`kohavi1995crossvalidation`, `olivares2022neuralforecast` (from the library's README).

Figures, `figuras/nb05/` (2): copies of W&B run `t1tcym48`'s `seeds_15` and
`7u5v5ohe`'s `mae_by_history_15`. Compile: 135 pages, no undefined references; the
three overfull boxes are bibliography URLs. Summary for the author:
`cfo-copilot-thesis/RESUMEN_NB05_REDES_NEURONALES.md`.

Open: the final choice, the confidence intervals of the finalists and the full
discussion of the literature wait for NB08.

### 2026-12-21 — NB04, the pooled models

**Status:** committed in the thesis repository as `0badf32`; the author's
terminology edits followed in `a7e2254`.

Not a data round: NB04 ran on the `thesis_2026-10-30` freeze, so steps 1–3 and
the NB00/NB01 figures do not apply. Inputs: run
`run-5a974f3077d44be4b470fc4f7446a8f7` at `81b7e7e` (harness `nb02-v1.3.0`);
spec `nb04-ml-models.md` and note `nb04-results-and-model-comparison.md`.

`main.tex`:

| Location | Change |
|---|---|
| New `sec:met-nb04` (Metodología) | one model for 60 companies, features and the naive anchor, missing values, tuning and the grid's reasons (R13), the Optuna check (R12), T1 and T2 with Holm, the variants |
| New `sec:res-nb04` (Resultados) | `tab:mae-nb04`, `tab:hipotesis-nb04`, `tab:ablacion-nb04`, `tab:historia-nb04`, two figures, intervals, limits |
| New `sec:catboost` | why CatBoost is not used; never "worse", it was not run |
| Sin conjunto de validación | Ridge and ElasticNet moved to the models that tune |
| Method opening, results opening | they cover NB00 to NB04; NB04's exit criterion |
| NB02 results | the two questions left to NB04 are answered: Technology revenue, and the scale window (full history kept) |
| `sec:res-nb03`, h = 4 | points to NB04 for the direct model |
| `ap:atributos` | NB04 drops the seasonality regime and adds the naive anchor |
| Acronyms | SHAP |

`references.bib`, ten entries, each checked 2026-12-21 at its DOI, its
publisher's page or R's manual (Holm): `friedman2001greedy`,
`hastie2009elements`, `hoerl1970ridge`, `zou2005elasticnet`,
`friedman2010glmnet`, `bates1969combination`, `clark2009combining`,
`akiba2019optuna`, `holm1979simple`, `prokhorenkova2018catboost`.

Figures, `figuras/nb04/` (2): byte-identical to W&B run `oarn2qyt`'s
`shap_by_feature_13` and `mae_by_sector_12`.

Checked: the MAEs, T1, T2, the ablations, the comparison with ETS by history,
coverage and widths at the 80 % level were recomputed from the stored records
and match. The rest comes from the results note. Compile: 126 pages, no
undefined references; the three overfull boxes are bibliography URLs. Summary for
the author: `cfo-copilot-thesis/RESUMEN_NB04_MODELOS_SOBRE_ATRIBUTOS.md`.

Open: "Puntos fuertes y limitaciones" and the conclusion are still placeholders;
NB04's limits are in its results section until then.

### 2026-12-21 — The cumulative comparison

**Status:** committed in the thesis repository (`2c3720b`, then `81873f0` with
the chart PDFs and the restated SEC values' limitation).

At the author's request, NB03's "Clasificación de modelos" and "Comparaciones y
selección de modelos" moved to `sec:comparacion-acumulada`, at the end of the
results chapter, with NB04's three registered models added (13 in all). The
paragraph on NB08's selection moved unchanged.

- Both charts are now generated from the stored records. With NB02's and
  NB03's ten models alone they reproduce the published charts' ranks, win
  shares and winners.
- The R² column is merged with RMSE: within a task both rank the models alike.
- The files in `figuras/nb03/` stay on disk, no longer used by `main.tex`.
- Compile: 127 pages, no undefined references; the three overfull boxes are
  bibliography URLs.

### 2026-12-14 — NB03, the corrected N8 pair's provenance

Not a data round. Inputs: run `run-5f15862118424c99b7cf0d52e292e6ca`
(`nb02-v1.3.0`, `ec02062`) and `docs/plans/nb03-corrected-pair-execution.md`.
The author had written `sec:res-nb03` from the 2026-12-10 draft. Its
records equal the stored run exactly (plan step 4), so no number changed.

`main.tex`:

| Location | Change |
|---|---|
| `sec:met-nb03` | the controls' re-run harness: `nb02-v1.3.0`, not `nb02-v1.2.0` |
| `cap:resultados` intro | re-run on 10 and 12 December |
| `sec:res-nb03`, opening | the 12 December sweep reproduced the 10 December records and is the published one; harness `nb02-v1.3.0` and what it changes; commit `ec02062` and the run ID. The draft's base commit, working-tree fingerprint and run ID are removed: never published |
| `sec:res-nb03`, exit result | R8 against SNaive-G: +41.5 %, DM 7.87, p one-sided 1.0 (was MAEs only) |
| `fig:clasificacion-nb03` caption | "identical records on 10 and 12 December" |
| Whole file (author's request) | "log-verosimilitud" → `\textit{log-likelihood}` (5) and "máxima verosimilitud" → `\textit{maximum likelihood}` (4); articles unchanged |

Checked, not changed: `tab:mae-nb03`, the N8 p-values, the BMY and GIS
paragraphs, `tab:hmv-nb03`. The two NB03 PNGs are the author's renderings;
their values match the corrected W&B revenue runs (`6oc3jjm4`, `3uh5hftc`).
Compile: 117 pages, no undefined references; the three overfull boxes are
bibliography URLs.

Open, unchanged: "Puntos fuertes y limitaciones" is still a placeholder; the
statsforecast #1372 / `e501f7d` follow-up.

### 2026-12-09 — NB03, the statistical models

Not a data round: NB03 ran on the `thesis_2026-10-30` freeze, so steps 1–3
and the NB00/NB01 figures do not apply. Inputs: the author's run
`run-d1f95425707e453584aaae0c96ce01d0` at `f6280f8`, finished 2026-12-08
(two runs, records identical; harness `nb02-v1.1.0`); its records
(`data/results/run_id=run-d1f9…`), final fits (`models/trained/nb03/`) and
eight W&B runs (`wandb/run-20261208_0247*` to `_0256*`); spec
`nb03-statistical-models.md` (N1–N8) and note
`nb03-results-and-model-comparison.md`. Plan step 11 of
`nb03-statistical-models.md`.

`main.tex`, written in this round:

| Location | Change |
|---|---|
| `tab:notebooks` | NB03 lists ETS, Theta, automatic ARIMA/SARIMA and SARIMAX |
| Contribuciones principales | `\label{sec:contribuciones}`; a paragraph on the two statsforecast defects: #1371 reported by the author, fix #1372 by another contributor in review; `arCheck` fixed by another contributor (#1212, `e501f7d`); neither released |
| Trabajos presentados | one item: issue #1371, open, fix in review |
| Variable objetivo (method) and NB01b results | "ARIMA/SARIMA" dropped from the models that predict a transformed change: NB03 fits log revenue and signed levels |
| Sin conjunto de validación | NB03's models select in-sample by AICc, not "nada que seleccionar" |
| New `sec:met-nb03` (Metodología) | per-company fits, gaps, the models, iterated forecasts (N5), SARIMAX regressors and lag (N1, N2), order chosen once (R5), the two control models (N8), statsforecast deviations (N6, N7, AICc), missing predictions, minimum viable H, exit criterion |
| `sec:res-nb03` | opening: units sentence ("tables × 100, text on the common scale"); `\tabcolsep` 4pt in `tab:mae-nb03` and `tab:hmv-nb03` (were 3–4 pt overfull) |
| Acronyms | AICc, CSS, ETS, SARIMAX |

Already in the working tree when the round reached Resultados (author's
edits; checked here, not written): `sec:res-nb03` (`tab:mae-nb03`,
`tab:salida-nb03`, `tab:ordenes-nb03`, `tab:hmv-nb03`, two figures), the
results intro naming NB03, the NB03 exit-criterion sentence after
`tab:notebooks`, and `figuras/nb03/` in `\graphicspath`. Checked against the
records: pooled MAEs; `tab:ordenes-nb03` and GE's orders from the 160 saved
SARIMAX fits (`arma` is `(p, q, P, Q, m, d, D)`); one order for every
horizon; "ETS or Theta best in 7 of 9 sectors" (IE included); Protocol B
0.0930 / 0.0906 / 0.5075; 80 % widths 0.177 / 0.336. All matched.

`references.bib`: `garza2022statsforecast`, `hyndman2008automatic`,
`hyndman2002state`, `assimakopoulos2000theta`, `fiorucci2016models`,
`marcellino2006comparison` (checked on the journals' index records;
`hyndman2002state`'s DOI built from its ScienceDirect PII), and
`heis2026issue1371`, `beehtrix2026pr1372`, `morales2026pr1212` (GitHub,
read 2026-12-09: #1371 and #1372 open, latest release 2.1.1). Figures:
`figuras/nb03/` (2), byte-identical to W&B images `mae_by_sector_6` (run
`zj2t33zy`) and `error_by_history_6` (run `dlezywiz`). Compile: 114 pages,
no undefined references; the three overfull boxes are bibliography URLs.
Summary for the author: `cfo-copilot-thesis/RESUMEN_NB03_MODELOS_ESTADISTICOS.md`.

Status: the author committed the thesis edits as `53e3a4f` (2026-12-09);
uncommitted there: the summary and the two status dates moved to 9 December
after GitHub was read again. In `CFO_Copilot`: this entry and plan step 11.

Open:

- "Puntos fuertes y limitaciones" is still a placeholder; NB03's limits wait
  for it: revised macro values (an upper bound), 16 origins in one regime,
  the three failed likelihood fits.
- When #1372 merges or a release includes `e501f7d`, update the
  contributions paragraph, the Trabajos presentados item and the
  `sec:met-nb03` deviations paragraph together.

### 2026-11-18 — NB02, the evaluation harness

Not a data round: NB02 ran on the `thesis_2026-10-30` freeze, so steps 1–3
and the NB00/NB01 figures do not apply. Inputs: the author's NB02 run of
2026-11-17 at `741affa` (records committed in `490ddda`, outputs in
`c6b3bae`); numbers from its W&B tables (`wandb/run-20261117_1507*` and
`_1508*`, eight runs); the notes `validation-set-rationale.md`,
`metric-choices-rationale.md`, `interval-and-significance-rationale.md` and
`foundation-model-selection-rationale.md`.

`main.tex`:

| Location | Change |
|---|---|
| Intro, model list | four baselines; foundation models core (TabPFN-TS, Chronos-2, TimesFM, TabICLv2) |
| Diseño experimental | "once notebooks", no optional one; `tab:notebooks` NB02 without MAPIE, NB06 without "opcional"; NB00–NB02 exit criteria |
| New `sec:fundacionales` | the four entry rules; TimeGPT and Moirai-2 excluded; local and offline |
| New `sec:arnes` (Metodología) | protocols, error scale, baselines, metrics, no validation set, intervals, DM, reproducibility |
| Results intro, hypotheses | NB02 added; hypotheses "NB03 a NB08" |
| New `sec:res-nb02` (Resultados) | `tab:referencia`, `tab:referencia-sector`, `tab:cobertura-nb02`, `fig:cobertura-nb02`, `fig:error-historia` |

`references.bib`: `buhlmann2005credibility`, `qu2026tabiclv2`,
`erickson2025tabarena` (authors checked on arXiv). Figures: `figuras/nb02/`
(new, in `\graphicspath`). Compile: 106 pages, no undefined references; the
three overfull boxes are bibliography URLs. A corrupted `main.aux` (null
bytes) stopped one rebuild; deleting it fixed it. Checking the text against
the data corrected three claims, and the same sector miscount in the NB02
spec (R8). Summary for the author:
`cfo-copilot-thesis/RESUMEN_NB02_ARNES_DE_EVALUACION.md`.

### 2026-10-30 — Wave 2 O1–O4 and the Q3 2026 filings

Inputs: re-ingest of 2026-10-28 (window 2006-06-30 → 2026-06-30) and the
author's NB00, NB01 and NB01b runs of 2026-10-28; ledger already measured in
`docs/plans/output-sensitive-fixes.md` ("Verification record (2026-10-28)").
H1 of `docs/specs/hon-separation-and-reverse-split.md` was applied on
2026-10-30 (HON 2025-Q3 withheld, HON re-ingested); the notebooks must be
rerun **before** step 1, and their runs replace the 2026-10-28 ones. H2 is
deferred: no model feature uses EPS, market cap or P/E, so it goes to the
limitations.

Freeze (step 1, 2026-10-30): `data/backups/thesis_2026-10-30/` (processed,
features, reports; 96 files). Window 2006-06-30 → 2026-06-30; ingest
2026-10-28, HON re-ingested 2026-10-30; `CFO_Copilot` at `f37208f` plus
uncommitted O1–O4 and H1. W&B runs: NB00 `5qo4anfj`; NB01 `fk4v1k3k` →
`160gjfh2` (2026-10-30 18:13–18:19); NB01b `l3gnhk3v`, `q2pf4aoq`,
`2tbrq4ec`, `4fqj30o4`.

Decision-table values of this freeze, for the thesis table: weak groups —
revenue none, operating income F and C, EBITDA none (C on the floor), FCF F
and C; Kruskal–Wallis p — operating income 0.636, EBITDA 0.296, FCF 0.849
(revenue unchanged from 2026-10-28); forecastable 52, 51, 54, 57 of 60. NB01b
scores 58 companies for the revenue-scaled targets (HON and OXY drop out,
see the HON plan).

Status: steps 1–7 done 2026-10-30; nothing committed in either repo. Summary
for the author: `cfo-copilot-thesis/RESUMEN_ACTUALIZACION_2026-10-30.md`.

Edits made in `main.tex`. Line numbers are approximate, taken after the edit.

| Location | Old → new |
|---|---|
| Problemas encontrados (≈L620) | two new items: dividend-yield window, HON separation and reverse split |
| Results intro (≈L792) | run date 12 → 30 Oct 2026 |
| NB00 missing values (≈L800) | three → four withheld quarters, adding HON 2025-Q3 |
| NB01 intro (≈L825) | HON added to the companies with 80 quarters |
| Audit, missing (≈L828) | 0,2 % → 0,3 % (13 of 4 860); opex 5,2 → 5,3 % |
| Register paragraph (≈L838) | 817 → 796; opex 157 → 155; dividend yield now balanced (15 up, 14 down) |
| Top-series paragraph (≈L847) | top four are now GOOGL EPS, HON EPS, COST dividend yield, SLB net margin; OXY dividend yield is sixth |
| `tab:objetivo` | available share 93,4/94,5/94,4/90,8/94,5 → 93,3/94,4/94,3/90,7/94,4; FCF h4 kurtosis 203,7 → 203,6 |
| Macro by sector (≈L977) | GDP added (Energy 0,51 revenue, 0,46 OI/EBITDA, 0,39 FCF; Industrials 0,28); Healthcare "least sensitive" |
| `tab:diferenciacion` | OI 8/40/12 → 8/41/11; EBITDA 8/43/9 → 8/42/10 |
| `tab:export` | every count, from the frozen `export_summary` |
| FE text | FCF h1 ρ −0,28 → −0,29 |
| `tab:grupos-res` | seven values; OI F 0,004 bold; EBITDA C 0,005 not bold; margins order "(0,10 y 0,09)" |
| NB01b intro and caption | 59 → 58 companies (HON and OXY); 15 → 16 % |
| `tab:transformaciones` and text | every value from the frozen `transform_summary` |
| `tab:decisiones` | EBITDA C → Ninguno; Kruskal–Wallis 0,726 / 0,636 / 0,296 / 0,849 |
| Pendientes and the limits paragraph | HON withheld; four limits instead of two; hypothesis drops "solo el calendario en el EBITDA" |
| Data dictionary | `gdp\_yoy` series A191RO1Q156NBEA; `dxy` → `usd\_broad\_index` |

Checked against the freeze and left unchanged:

- the correlation paragraph (recomputed: 0,71, −0,30, −0,53; maxima 0,30, 0,20, 0,08);
- seasonal strength;
- the h1 and h4 rankings;
- provenance 77/12/11 %;
- the flag table;
- Ford's seven unexplained cells.

Figures: all 42 in `figuras/eda/` were copied from this round's runs by the
step 5 mapping, and 39 changed. The mapping held except for one key: the
segment figure is logged as `target_by_segment_boxplots`. Compile: 93 pages,
no undefined references; the three overfull boxes are in the bibliography.

Candidates listed before the search, kept for the record:

| Thesis location | Old | New or change |
|---|---|---|
| Data dictionary, `gdp\_yoy` | "anualizado (A191RL1Q225SBEA)" | year-over-year growth, `A191RO1Q156NBEA` |
| Data dictionary, `dxy` | `dxy` | `usd\_broad\_index` (same series, DTWEXBGS) |
| Atributos del modelo (macro list) | `gdp\_yoy` … | check the column list still matches the feature files |
| Registro de atípicos, result | 817 entries; per-column counts | 807; recount per column (revenue 5, operating income 43, EBITDA 42, FCF 3); dividend-yield entries of 2006-09-30 gone |
| Correlaciones, result | dollar and macro correlations, "como máximo 0,30 … 0,08" | recompute from the new run (GDP moved most) |
| Sensibilidad macro por sector | text and figures | GDP correlations rose (revenue, Energy 0.08 → 0.51); two FCF signs flipped |
| Diagnóstico temporal / decision table | Ljung–Box p-values, if quoted | decisions unchanged (52, 51, 54, 57 of 60); p-values of the 46 d = 2 series changed |
| NB01b table and sector exceptions | shares and λ quoted in the text | recheck against the 2026-10-30 NB01b tables; decisions unchanged, 59 companies for the revenue-scaled targets |
| Decision table (`tab:decisiones`) | EBITDA "C"; Kruskal–Wallis 0,638 / 0,294 / 0,861 | EBITDA none; 0,636 / 0,296 / 0,849 |
| Scraper problems / Mercado y macro | dividend yield description | the quarter-end fix: no false zero in 2006-Q3; missing, not zero, without a price |
| Limitations | — | HON 2025-Q3 (withheld or accepted) and the data-freeze rule |
| Figures | `correlacion_spearman`, `sensibilidad_macro_sector*`, `registro_atipicos_*`, `transformaciones_*` | refresh per step 5 |

### 2026-10-31 — Metrics, roster and notebook numbering converged

Not a data round: no freeze, no figures. The thesis and the master plan now
agree on master plan D25 (metrics: RMSE, MAE and MASE for all targets, MAPE for
revenue only, out-of-sample R² against the baseline to beat) and D26 (core
roster; AutoGluon-TimeSeries replaces PyCaret; MAPIE for conformal intervals).
The evidence is in the NB02 spec, "Facts".

`main.tex`: the intro model list; the models and metrics section; `tab:notebooks`
(NB02–NB10, NB06 optional); notebook references (validation → NB02, ablation →
NB04, "NB02 a NB05" → "NB02 a NB08"); the acronyms MAE, MAPE, MASE and RMSE.
`references.bib`: `campbell2008predicting`, `taquet2022mapie`. Compile: 95
pages, no undefined references or citations. Summary for the author: section 6
of `RESUMEN_ACTUALIZACION_2026-10-30.md`.
