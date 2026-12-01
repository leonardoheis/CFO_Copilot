---
name: quality-gates
description: Run Uncle Bob's crapper (CRAP score = complexity × missing coverage), dryer (structural duplication) and mutator (mutation testing) on a Python project with the thresholds in its config/quality-gates.yaml, write one report of where the findings are, and fix the ones the user picks. Use after a change works and the project's checks are green, or when the user asks for a CRAP report, risky/untested functions, duplicate code, surviving mutants, or "quality gates". Not a replacement for the project's linters or CI.
---

# Quality gates

Deterministic checks run **after** the change works. Three phases: configure
once per project, report, fix what the user picks.

## Rules

- The project's agent rules (CLAUDE.md or equivalent) win over this skill.
- The tools are pinned, reviewed clones of `unclebob/crapper`, `dryer` and
  `mutator` in the config's `tools_dir` (default: beside the project). If they
  are missing, stop and say so; never clone or update them yourself.
- Run them only through `run_gates.py` or `uvx --from <clone> <tool>`. Never
  the clones' own launchers (they `pip install` into the system Python),
  never a bare `uvx crapper` / `dryer` / `mutator` (other packages on PyPI).
- Never commit, push, stage or open a PR. Never add `.metrics/` to
  `.gitignore` unless the user asks.

## 1. Configure (once per project)

Thresholds live in the project's `config/quality-gates.yaml`, never in the
skill and never in `pyproject.toml`. If the file is missing, propose one,
filled from the project (coverage `omit` becomes `exclude`, the test markers
that need the network become `mutate.exclude_markers`):

```yaml
tools_dir: ..                  # holds crapper/, dryer/, mutator/
source: src/<package>
exclude: []                    # never scored; files and folders
crap:   {threshold: 10, blocking: false}   # blocking: the commit hook fails above it
dry:    {threshold: 0.82, min_nodes: 20}   # dryer only reports
mutate: {exclude_markers: [], timeout_factor: 10}
```

Wire it with a task and a commit hook (poe and pre-commit shown):

```toml
quality = ["test", "quality-gates"]   # full suite first: the report never reads partial coverage
quality-gates = "uv run --with pyyaml python <skill-dir>/run_gates.py report"
```

```yaml
-   repo: local
    hooks:
    -   id: quality-gates
        entry: uv run poe quality
        language: system
        types: [python]
        pass_filenames: false
```

Skip the hook wherever the tool clones are absent: add `quality-gates` to
the `SKIP` of the task that runs `pre-commit run --all-files`. In CI, clone
the tools at the same pinned commits beside the checkout and run
`quality-gates` after the test step, so it reads that run's coverage; a
blocking gate then fails the build.

`run_gates.py report` turns `exclude` into the exact files and folders the
tools scan (they have no exclude option), exports coverage to LCOV, runs
crapper and dryer, writes `.metrics/quality-report.md`, and exits 1 only when
a gate with `blocking: true` has findings. `crap` and `dry` print one tool's
raw output. Its tests: `test_run_gates.py`.

## 2. Report (automatic)

Every commit with Python changes runs the full test suite and regenerates
**`.metrics/quality-report.md`** from that coverage. Never run
`quality-gates` alone after a partial test run (one file, or a check that
stopped at lint): functions the run never imported score as 0 % covered and
flood the report. The report opens with a passed/failed headline (failed only
when a blocking gate has findings) and one line per gate, then one row per
finding with a clickable `file:line`, the score and a proposed fix. It is
deterministic, so it changes only when the findings change. Never edit it by
hand; when asked for the report, run the task and read the file.

When a commit's hook rewrites a tracked report, pre-commit stops the commit
("files were modified by this hook"): stage `.metrics/` and commit again, so
each commit carries the report of its own code.

Mutation is not part of it (minutes per module): run section 4 on request and
add its survivors to the summary.

## 3. Fix (only the rows the user picks)

One row at a time: write the failing test first (or make the split), make it
pass, rerun `quality-gates` to confirm the row is gone, then stop. Propose a split only when complexity alone is
over the threshold; extract duplicated code only when it is a genuine rule,
not a repeated call. Run the project's full checks before reporting done.

## 4. mutator (named modules only, throwaway worktree only)

mutator edits source files. Minutes per module.

```bash
W=<scratch-directory>/mut-trial
git worktree add --detach "$W" HEAD
cd "$W" && uv sync --all-groups --frozen
<test command with coverage, excluding mutate.exclude_markers>
uv run --frozen --no-sync coverage lcov -o target/coverage/python/lcov.info
uvx --from <abs tools_dir>/mutator --with <abs tools_dir>/crapper \
  mutator <source>/<module>.py --use-existing-coverage --mutate-all \
  --timeout-factor <mutate.timeout_factor> \
  --test-command '<test command, no coverage, -x, excluding mutate.exclude_markers>'
# read the table, then from the project root:
git worktree remove --force "$W"
```

- A worktree from `HEAD` holds committed code only; for uncommitted changes,
  copy the working tree to the scratch directory instead.
- Use the whole suite, not the module's own test file: other tests also
  exercise the code, and a narrow command reports false survivors.
- Exit 0: all killed. Exit 3: survivors (a finding). Exit 2: baseline or
  worker failure, nothing scored; look for tests that fail only in workers
  and add their marker to `mutate.exclude_markers`.
- mutmut does not run on native Windows (needs WSL).
