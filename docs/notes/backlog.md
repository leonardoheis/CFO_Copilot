# Backlog

Ideas parked for later. Not planned, not specced: each needs a spec before
any code (see `CLAUDE.md`, "Plans and specs").

## AT&T 2018 operating income repeats 2017's

*Parked 2026-11-13, found while building Protocol B.* In the frozen panel
(`data/backups/thesis_2026-10-30/`), T's operating income for 2018-Q1, Q2 and
Q3 equals 2017's exactly: 6,201, 6,466 and 7,269 (`T` panel,
`operating_income_usd_m`). Three identical quarters in a row is almost
certainly an ingestion defect, likely a filing's prior-year comparative column
read as the current quarter.

- **Scale.** A scan for values equal to the same quarter a year earlier (not
  missing, not zero) found 16 in 12 companies across the four targets: T
  operating income 3, TXN free cash flow 2, and one each for MDT and PG
  EBITDA, CL, CMCSA and UPS free cash flow, LMT operating income, and CL, F,
  KMB and LLY revenue. Values are whole millions, so isolated repeats are
  expected by chance; T's run of three is not.
- **Effect.** Small for Protocol A. Under Protocol B it gave T a zero own
  error scale at H = 8, which the sector-peer blend (spec R8) now absorbs.
- **Next.** Check T's 2018 10-Qs against the panel, fix the source rule, and
  re-ingest only after NB02 is tagged (plan, "Before starting"). Record the
  change in the NB00 spec's defect register, as for COP and GE.

## Duplicate policy validator in features and diagnostics

*Found 2026-12-01 by the dryer gate (`.metrics/quality-report.md`).*
`TransformPolicy` (`services/diagnostics/transform_comparison.py:59`) and
`TargetPolicy` (`services/features/transforms.py:52`) each define the same
rule, "a policy's default must be one of its options", in their own
`model_validator` (dryer similarity 1.00). Their lookups by family
(`transform_comparison.py:96` and `transforms.py:76`) also match, but each is
a one-line expression, which "No needless indirection" says to leave.

**Decision (2026-12-02): accepted, not refactored.** The two pairs share a
shape, not a concept, and stay visible in the report as report-only findings.

- **Different concepts.** `TargetPolicy` chooses the target arms models train
  on (`arms`, `default_arm`; master plan D4); `TransformPolicy` chooses the
  level transforms the diagnostics compare (`candidates`, `baseline`; spec T1,
  T6). They live in different packages and change for different reasons.
- **The cost of sharing.** A generic base (`FamilyPolicy[T]`) needs neutral
  field names (`options`, `default`), losing the domain names ("Schemas vs
  domain", "Naming over commentary"); a shared check function is a
  one-expression helper ("No needless indirection").
- **Little at stake.** The check runs once, at import, on two constants; a
  wrong default fails at startup, never as a wrong forecast.
  `tests/services/test_target_policy.py` covers both copies.
- **Not hidden.** `dry.min_nodes` stays at 50: raising it to drop this pair
  would also hide other small duplicates, a lint suppression by threshold.
- **Revisit when** a third policy with the same rule appears, or the rule
  grows (an order, more than one default), so that a fix would have to be
  made in each copy.

## Harness tests do not pin the scores

*Parked 2026-12-01, from the first mutation baseline (`poe mutate`; 63.8 %
overall, 439 killed, 249 survived).* `services/evaluation/harness.py` scores
21 %: 27 of its 34 mutants survive. Its tests check rows, protocols and
histories, not the numbers the harness computes.

- **Normalised errors.** `(y_hat - y) / scale` (`harness.py:170`) survives as
  `y_hat + y` and as `* scale`: no test checks an error value.
- **Error scales.** All 14 mutants of `_own_scales` (lines 319-332) survive:
  the lookback, the horizon offset, the window sums and the division. No test
  pins a scale.
- **Flags.** Seven `True` → `False` survivors in `_held_out_forecasts`,
  `_held_out_predictions`, `_intervals`, `_jackknife_intervals`,
  `_held_out_rows` and `evaluate_new_companies`: classify each as equivalent
  or as a missing test.
- **Safety today.** The code is right: NB03 step 0 matched the stored NB02
  records exactly. That comparison, not the unit tests, is what would catch a
  regression in the scoring maths, and it takes about 20 minutes per run.
- **Fix.** A tiny panel whose MASE scale and one normalised error are worked
  out by hand, asserted in `tests/services/evaluation/test_harness.py`. These
  tests pass at once (they pin correct code); the check is
  `poe mutate src/app/services/evaluation/harness.py` killing the survivors.
  Scores cannot change, so `nb02-v1.1.0` stands.

**Done 2026-12-02 (branch `test/harness-scores`): 21 % → 65 %, 22 of 34
killed.** Four tests: the own error scale at 8 quarters and at all history,
worked out by hand for revenue at h = 1 and h = 4 and for EBITDA at h = 4; a
short history's scale blended with its peers' full-history scale; and an
interval's half-width as one of the companies' errors in their own scales.
Every `_own_scales` window mutant and both normalised-error mutants are now
killed. The 12 left were reviewed as equivalent, so no test can kill them:

- **`strict=True` → `False`** on `zip` (lines 291, 374, 514): the zipped
  sequences always have the same length; `strict` only names a bug elsewhere.
- **`ignore_index=True` / `drop=True` → `False`** (lines 200, 224, 295, 358,
  379): they only change a frame's index, which nothing downstream reads.
- **`iloc[0]` → `iloc[1]`** for the panel's ticker (line 119): every row of a
  company's panel holds the same ticker.
- **`np.maximum(…, 0)` → `1`** (line 324): the clamp applies only to positions
  before the horizon, and no predicted origin is that early.
- **`counts > 0` → `>= 0` and `np.maximum(counts, 1)` → `0`** (line 332): both
  change only a company with no errors of its own, whose own scale carries
  zero weight in the blend with its peers.

## Trigger ingestion from the API

*Parked 2026-11-04.* Today ingestion runs only from the command line
(`uv run poe ingest-data`, `add-company`, `reingest-batch`,
`probe-alpha-vantage`); the API exposes only `/health`, `/prediction/train`
and `/prediction/predict`.

Idea: a route package (`api/routes/ingestion/`) that reports ingestion status
and, possibly, starts a run.

To settle in the spec:

- **Read-only first?** A status endpoint (last run, companies and quarters
  covered, data freeze in use) is cheap and harmless; firing a run is not.
- **Background work.** A full ingest takes minutes and hits rate limits
  (Alpha Vantage, SEC). The request must return at once and the run continue
  elsewhere (a job id to poll), not block a worker.
- **Who may fire it.** The API is public on Render; firing a run needs
  authentication, and at most one run at a time.
- **Where the data lands.** Render's disk is ephemeral; a run there loses its
  output on redeploy unless it writes to persistent storage.
- **Not while the thesis is frozen.** The harness works on
  `data/backups/thesis_2026-10-30/`; no re-ingest until NB02 is tagged.

## React frontend with StrykerJS mutation testing

*Parked 2026-12-01; the React UI itself is planned for NB09 since 2026-12-25
(master plan, D27).* The Streamlit UI (`src/app/frontend/`) is to be replaced
by a React app. When that happens, its code gets mutation testing from
StrykerJS, next to mutator for the Python code. Today the repository has no
JS/TS files, so nothing is added yet: StrykerJS mutates only JS/TS (and
HTML/Svelte) sources and has no Python port; mutator covers `src/app`.

- **Engine.** `@stryker-mutator/core` with `@stryker-mutator/vitest-runner`
  (10.1.1 when reviewed; pin exact versions in the app's `devDependencies`),
  plus `@stryker-mutator/typescript-checker` if the app is TypeScript.
  Vitest is the test runner this assumes.
- **One threshold file.** The minimum mutation score goes in
  `config/quality-gates.yaml` (a `mutate.stryker` block with the app's path),
  not in Stryker's own `thresholds`. Stryker runs with its JSON reporter, and
  the quality-gates runner applies the threshold and adds the survivors to
  `.metrics/quality-report.md`, as it already does for crapper.
- **When it runs.** Not in the commit hook (minutes per run). A poe task on
  request, as for mutator, and a CI job on PRs that touch the app, which
  mutator cannot have: Stryker is an npm package, so CI can install it, and
  `incremental: true` limits a run to changed code.
- **Differences from mutator.** Stryker mutates a sandbox copy, so it needs
  no throwaway worktree. The quality-gates skill's mutation section gets one
  subsection per engine.
- **Trigger.** The first commit that adds the React app with Vitest tests.
  Review behind the tools: `docs/reviews/unclebob-quality-tools.md`.

### The quality-gauntlet proposal, reviewed

*Reviewed 2026-12-01.* A proposal (`2026-12-01-quality-gauntlet.md`, outside
this repo) adds gates for a JS/TS app. Each gate turns on when a file is
present (the "presence signal"), runs a default `npx` command on the changed
files, can be replaced through a `CP_GAUNTLET_*_COMMAND` variable, and reads
the tool's JSON output.

| Gate | Presence signal | Command | Verdict |
|---|---|---|---|
| coverage | `vitest.config.ts` with `coverage.thresholds` | `vitest run --coverage` on changed files | Keep; run the full suite |
| mutation | `stryker.conf.json` | `stryker run --mutate <changed source files>` | Keep; matches the design above |
| complexity | ESLint config with `complexity`, `max-lines`, `max-lines-per-function` | `eslint --format json <changed files>` | Weak; belongs in the lint step |
| architecture | `.dependency-cruiser.cjs` | `depcruise --validate --output-type json <changed paths>` | Strongest; keep |
| gherkin | cucumber config and `*.feature` files | TBD | TBD |
| drift | a baseline metrics file (TBD) | TBD | TBD |

Problems that cut across the gates:

- **Changed files only.** Coverage thresholds apply to the whole project; a
  partial run leaves files unloaded and the result meaningless (here a
  partial run gave 92 false CRAP findings). Fine for mutation and the
  architecture rules on single files; not for coverage, and not for
  whole-graph rules such as dependency-cruiser's `no-orphans`.
- **Presence turns a gate on.** Deleting or renaming a config file switches
  its gate off with no failure, and the check misses Stryker's other names
  (`stryker.config.mjs`, `.js`, `.json`). Declare gates in
  `config/quality-gates.yaml` instead: a declared gate whose tool is missing
  fails.
- **Override variables.** `CP_GAUNTLET_COVERAGE_COMMAND=true` passes the gate
  without review. Commands belong in a reviewed, committed file.
- **Bare `npx`.** An uninstalled package is downloaded at its latest version,
  which undoes the pinning used for the Uncle Bob tools. Use the app's
  `package.json` scripts or `npx --no-install`.
- **Thresholds in four places** (Vitest, Stryker, ESLint, dependency-cruiser
  configs) against one `config/quality-gates.yaml` here. Pick one before
  building; the runner can read each tool's JSON and apply our numbers, as it
  does for crapper.

Per gate:

- **coverage.** The `json-summary` reporter must be configured or the
  summary file is never written; the presence signal does not check it.
- **mutation.** Drop test files from the changed list; with no changed source
  file, skip rather than mutate everything; enable the json reporter so
  `reports/mutation/mutation.json` exists. Stryker's `incremental` mode may
  make the changed-file list unnecessary.
- **complexity.** ESLint already fails the lint step on these rules at
  `error`. Complexity alone flags well-tested complex code that CRAP would
  pass, and `max-lines` measures length, not risk. Detecting the rules means
  reading the resolved config (`eslint --print-config`), not searching it.
- **architecture.** Layer rules nothing else checks. Its Python counterpart
  is the next entry.
- **Missing: duplication.** No gate replaces dryer for JS/TS; `jscpd` is the
  usual tool.
- **gherkin and drift: open.** Both are declared but undefined. To settle
  before they are built, for example in a grilling session against this
  entry: which behaviour the feature files would own that Vitest tests do not;
  for drift, which metrics form the baseline (the committed `.metrics/` files
  are a candidate), what counts as worse, and how a baseline is accepted.
- **Drift candidate: `pymetrica`** (1.7.2, MIT, reviewed from its README,
  PyPI and GitHub on 2026-12-01; not yet run here). Static AST analysis, so
  deterministic, with JSON output. Its codebase- and layer-level figures move
  slowly, which suits a baseline that must not get worse:
  - **Worth a baseline:** layer instability (Martin's
    efferent ÷ (afferent + efferent) coupling) and ALOC, the share of
    abstraction lines, a measure of over-engineering nothing else here gives.
  - **Not as gates:** cyclomatic complexity is already enforced per function
    (ruff `ALL` with mccabe, pylint `max-complexity = 10`), and pymetrica only
    reports a codebase ratio (`lloc_per_cc`, failing *below* the threshold).
    Maintainability Cost is its own composite of Halstead, CC and size, not a
    published metric ("library first"). Primitive Obsession counts `float`
    annotations, which forecast values legitimately are; the default 10 % is
    likely noise here (unmeasured).
  - **Fit:** thresholds only in `[tool.pymetrica]` in `pyproject.toml`,
    against `config/quality-gates.yaml`; use its JSON report (exit 0) and let
    the runner apply our numbers. One maintainer (325 commits, no other human
    contributor). The established alternative is no safer: radon's last
    release is 2023-03, xenon's 2024-10.
  - **Next:** one read-only run once the user decides whether it needs a
    reviewed clone first, as the Uncle Bob tools did; the run also settles
    whether Primitive Obsession is noise.

## Architecture gate for the Python code

*Parked 2026-12-01, from the quality-gauntlet review above.* The import rules
in `CLAUDE.md` are enforced only by review today. A tool can check them on
every commit and in CI, as dependency-cruiser would for a JS app.

- **Rules it can check.** The layer flow (`api` → `domain` → `services` →
  persistence); `source.py` imports `parsing.py`, never the reverse, in every
  source package; outside code imports `app.data.sources`, never a submodule.
- **Rules it cannot.** Vendor field names staying in their package are string
  literals, not imports; that needs a different check.
- **Candidates** (PyPI and GitHub, checked 2026-12-01; all maintained):

  | Tool | Released | How rules are written | Fit |
  |---|---|---|---|
  | `import-linter` 2.17 | 2026-11-18 | contracts in TOML/INI: `layers` (per container), `forbidden`, `independence` | Best fit for layers and one-way imports; pure Python; the most used |
  | `tach` 0.35.3 | 2026-10-06 | `tach.toml`: module boundaries, declared interfaces, layers | Strongest on the public-surface rule (interfaces); Rust binary, wider scope |
  | `pytestarch` 5.1.1 | 2026-11-08 | rules as pytest tests | Runs with the suite; less declarative |
  | `deply` 1.3.3 | 2026-11-17 | YAML layers, also class and decorator rules | Smaller user base |
  | `pydeps` 3.0.9 | 2026-10-01 | none: draws the graph | Not a gate |

- **The two finalists against the rules:**

  | Rule | `import-linter` | `tach` |
  |---|---|---|
  | Layer flow `api` → `domain` → `services` | `layers` contract | layers |
  | `source.py` → `parsing.py` in every source package | one `layers` contract with `containers` | each file declared as a module, package by package |
  | Outside code imports `app.data.sources` only | a `forbidden` contract listing the submodules | built in: public interfaces |
  | No cycles | not among the contracts above | built in |
  | Exceptions | `ignore_imports` in the config, reviewed | also inline `# tach-ignore`, which "Lint suppressions" in `CLAUDE.md` rules out; forbid by policy |

- **tach notes** (reviewed 2026-12-01; not yet run here). The repository moved
  from `gauge-sh` to `tach-org`; its docs are still at `docs.gauge.sh`.
  `tach show --web` uploads `tach.toml` to draw the graph; use plain
  `tach show`, which writes a local DOT file. It is a Rust binary that also
  pulls in GitPython, networkx and pydot.
- **pymetrica's Architecture Health** also checks layer dependencies (an
  allowlist in `[tool.pymetrica.allowed_layer_dependencies]`), but its layers
  are directories, so it cannot express the file-level or public-surface
  rules. A drift metric, not this gate (see the gauntlet review above).
- **Recommendation.** A short spike: write the three rules for both
  `import-linter` and `tach` and run them against the current code. Pick the
  one with the smaller config that reports the real violations; `tach` if the
  public-surface rule turns out to matter most, `import-linter` otherwise.
  Either is a PyPI package, so it runs in CI with no clones.
- **Next.** The spike, then a spec listing the contracts with the current
  violations each reports; thresholds and config stay in the repo, as for the
  other gates.
