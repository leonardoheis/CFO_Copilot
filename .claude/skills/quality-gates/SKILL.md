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
- Run them only through `run_gates.py` or
  `uvx --from <clone> --with "tree-sitter-language-pack<2" <tool>`. The clones
  import `download` and `get_parser`, which tree-sitter-language-pack 2.0
  removed, and allow any version from 0.7. Never the clones' own launchers
  (they `pip install` into the system Python), never a bare `uvx crapper` /
  `dryer` / `mutator` (other packages on PyPI).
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
crap:   {threshold: 10, near: 8, blocking: false}   # blocking: the commit hook fails above it; near: optional early warning
dry:    {threshold: 0.82, min_nodes: 20}   # dryer only reports
mutate: {exclude_markers: [], timeout_factor: 10, pytest_args: []}   # pytest_args: lean options for every mutant run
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
finding with a clickable `file:line`, the score and a proposed fix. With
`crap.near` set, a second table lists the passing functions scoring from
`near` up to the threshold, worst first: an early warning, never a failure.
A fully covered function there is "at its floor" (CRAP equals its complexity,
so no test lowers it); split one only when the user picks it and the extracted
part names a rule, never for a `match` that has one case per enum value. A
partly covered one says "test the uncovered branches": first check the missed
lines are reachable (an `assert_never` guard or a mypy-only check is not). It is
deterministic, so it changes only when the findings change. Never edit it by
hand; when asked for the report, run the task and read the file.

When a commit's hook rewrites a tracked report, pre-commit stops the commit
("files were modified by this hook"): stage `.metrics/` and commit again, so
each commit carries the report of its own code.

Mutation is not part of the commit run (it takes minutes to an hour). The
report's mutation line is scored from the snapshots of the last section 4 run,
committed in `.metrics/mutate/`.

## 3. Fix (only the rows the user picks)

One row at a time: write the failing test first (or make the split), make it
pass, rerun `quality-gates` to confirm the row is gone, then stop. Propose a split only when complexity alone is
over the threshold; extract duplicated code only when it is a genuine rule,
not a repeated call. Run the project's full checks before reporting done.

A duplicate pair you review and keep goes under `dry.reviewed` in the config,
keyed `left.py:line ↔ right.py:line` as the report prints it, with the verdict
as its value: the report shows the verdict instead of the proposed fix. When
either line moves, the key no longer matches and the pair asks for review again.

## 4. Mutation (on request)

```bash
uv run --with pyyaml python <skill-dir>/run_gates.py mutate [files or folders]   # default: all of `source`
```

What `mutate` does, so you can explain a run:

1. Creates a throwaway worktree of the current code (`git stash create`, so
   uncommitted tracked edits are included and the index is untouched) and runs
   `uv sync` there. mutator's workers symlink the tree and `Path.resolve()`
   follows the links, so a mutant that breaks a test's output path writes to
   real files: in the worktree, only to the throwaway copy.
2. Runs the suite once with coverage contexts to learn which tests execute
   each file.
3. Runs mutator file by file, each against only those tests plus the file's
   own `test_<name>.py` (module-level lines run at import and are credited to
   no test). That is about 4x faster than the whole suite per mutant.
4. Copies `.metrics/mutate/*.edn` back. The next run is differential: it
   reruns survivors and changed functions only, so keep the snapshots
   committed and never pass `--mutate-all`.

Exit 0: all killed. Exit 3: survivors (a finding). Exit 2: a file's baseline
failed; that file is skipped and named at the end, the rest still run. A
baseline that fails only here is usually a flaky test (timing, order): fix the
test, or add its marker to `mutate.exclude_markers` when it cannot run in a
worker at all.

Read survivors as leads: open the snapshot's file and line, decide whether the
mutant changes behaviour a test should pin (write that test first), or is
equivalent or cosmetic (plot styling), and say which. mutmut does not run on
native Windows (needs WSL).
