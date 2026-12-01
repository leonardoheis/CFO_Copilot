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

*Parked 2026-12-01, found by the dryer gate (`.metrics/quality-report.md`).*
`TransformPolicy` (`services/diagnostics/transform_comparison.py:59`) and
`TargetPolicy` (`services/features/transforms.py:52`) each define the same
rule, "a policy's default must be one of its options", in their own
`model_validator` (dryer similarity 1.00). Their lookups by family
(`transform_comparison.py:96` and `transforms.py:76`) also match, but each is
a one-line expression, which "No needless indirection" says to leave.

- **Fix.** One small generic base, for example `FamilyPolicy[T]` with
  `options`, `default` and the validator, that both policies use. The lookup
  pair stays and keeps showing in the report.
- **Safety.** The validator only runs when the two policy constants are built
  at import; no forecast, error or metric depends on it.
  `tests/services/test_target_policy.py` already covers both copies. Scores
  cannot change, so `nb02-v1.1.0` stands; the baseline comparison from NB03
  step 0 can confirm it (about 20 minutes, no notebook).
- **When.** On its own branch from `master`, after the quality-gates branch
  (`research/unclebob-quality-tools`) is merged and before NB03 produces its
  first records, so every NB03 result comes from one code version.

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

*Parked 2026-12-01.* The Streamlit UI (`src/app/frontend/`) is to be replaced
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
