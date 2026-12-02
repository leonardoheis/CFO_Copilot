# unclebob quality tools

Reviewed on 2026-12-01 against `master` at `e304ed1`. Four public repositories
by Robert C. Martin were read at the commits listed in [Sources](#sources), and
three of them were run on a throwaway worktree of this repository. No tracked
file in this repository was changed. Every number below comes from a run on
this machine (Windows 11, 12 cores, Python 3.12, uv 0.8.9) or from a cited
file. Anything not verified says so.

## Summary

| Tool | What it does | Works on this repo? | Recommendation | Effort |
|---|---|---|---|---|
| [crapper](#crapper) | CRAP score per function: McCabe complexity joined with that function's test coverage | **Tried.** Works on Windows when you hand it the coverage report. Its own coverage runner was not run (see risks). | **Try**: report-only, local or from a skill. No CI gate yet. | Small |
| [mutator](#mutator) | Mutation testing; flips operators and literals, reruns tests, reports survivors | **Tried** on 2 modules. Works with an explicit test command. The 10 cassette (VCR) tests fail inside its workers. | **Try**, one module at a time, in a throwaway worktree only. Compare with mutmut before committing to either. | Medium |
| [dryer](#dryer) | Structural near-duplicate finder (Jaccard over normalised syntax trees) | **Tried.** Works. 5 candidates, all small. | **Skip** as a gate. Optional on demand (3 s). | Small |
| [ub-mode](#ub-mode) | Agent skill: a list of engineering rules that tells the agent to "use" the three tools | Not applicable (a Markdown file). Read in full. | **Do not install as-is.** It conflicts with CLAUDE.md. Write a project skill instead ([proposal](#proposal-a-project-skill-that-runs-the-tools)). | Small |

The three tools are about two months old, have no releases, and are written
and maintained mostly by one author with Cursor agents. They are honest,
readable code with their own tests, but they are not yet "established" in the
sense CLAUDE.md's *library first* rule means.

## Repository facts

| Repo | SHA read | Created | Commits | Releases / tags | Licence | Stars | Own tests | Open PRs / issues |
|---|---|---|---|---|---|---|---|---|
| crapper | `fdd0c01` | 2026-09-30 | 30 | 0 / 0 | 0BSD | 259 | 220 test functions | 24 / 22 |
| mutator | `264dc96` | 2026-09-30 | 28 | 0 / 0 | 0BSD | 137 | 140 | 22 / 25 |
| dryer | `ad371d4` | 2026-09-30 | 17 | 0 / 0 | 0BSD | 104 | 104 | 16 / 13 |
| ub-mode | `3da62bf` | 2026-10-25 | 5 | 0 / 0 | MIT | 9131 | none (Markdown only) | 7 / 9 |

Source: `gh api repos/unclebob/<repo>` and the clones, on 2026-12-01.
Committers in `git log`: Robert C. Martin, "Cursor Agent", `cursor[bot]`.

Shared traits of the three tools:

- Each is a small Python package (`requires-python >=3.11`) whose only
  dependencies are `tree-sitter>=0.24` and `tree-sitter-language-pack>=0.7`,
  both unpinned ([crapper pyproject](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/pyproject.toml#L9-L12)).
  The resolver picked `tree-sitter-language-pack` 1.28.0.
- On first use the parser **downloads a native grammar at runtime**:
  `parser_for` calls `download([language])`
  ([crapper treesitter.py](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/src/crapper/languages/treesitter.py#L7-L12),
  [dryer treesitter.py](https://github.com/unclebob/dryer/blob/ad371d460854b937039410d2c3889a4da94a753a/src/dryer/treesitter.py#L7-L11)).
  On this machine that wrote
  `%LOCALAPPDATA%\tree-sitter-language-pack\v1.28.0\libs\tree_sitter_python_orchard.dll`
  (836 KB). The download host was not verified.
- The launcher is a POSIX `sh` script that creates `.venv/bin/python` and
  `pip install -e` ([crapper launcher](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/crapper)).
  It does not work on Windows as written. `uvx --from <clone>` works instead
  and was used for every run here.
- None of the code mentions Windows (`grep` for `windows`, `win32`,
  `sys.platform`, `os.name` found nothing).
- **Name collision on PyPI.** `mutator` (0.0.1, a dictionary helper) and
  `dryer` (1.0a1, a serialisation library) on PyPI are unrelated packages
  (checked `pypi.org/pypi/<name>/json`). `uvx mutator` or `pip install dryer`
  would install the wrong thing. Always install from the reviewed clone.
- All three write their results to `.metrics/` in the project root
  ([crapper metrics.py](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/src/crapper/metrics.py#L8-L9)).
  This repository's `.gitignore` ignores `target/` but not `.metrics/`, so the
  trial left `.metrics/` as an untracked directory.

---

## crapper

### What it is

A CLI that scores each function with
`CRAP = CC² × (1 − coverage)³ + CC`, the formula of crap4clj/crap4java
([README L5-L11](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/README.md#L5-L11)).
The user's "crap2python" is not a separate script: Python is one of seven
language modules in the same package,
[`languages/python.py`](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/src/crapper/languages/python.py).

- **Complexity source**: its own tree-sitter walk, not radon or mccabe. It
  counts `if`, `elif`, `for`, `while`, `except`, each `match` case, a
  comprehension filter, a conditional expression, and each `and`/`or`.
  Nested functions are charged to the enclosing function; methods are
  namespaced `module.Class`
  ([python.py L24-L41, L82](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/src/crapper/languages/python.py#L24-L41);
  [README L71](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/README.md#L71)).
- **Coverage input**: LCOV from coverage.py, read from
  `target/coverage/**/lcov.info` or `coverage/**/lcov.info`
  ([coverage.py L831-L834](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/src/crapper/coverage.py#L831-L834)).
  When the LCOV has branch records inside a function, it uses branch coverage;
  otherwise line coverage. It does **not** read `coverage.xml`.
- **Default coverage run**: `coverage run [--source=…] -m pytest`, then
  `coverage lcov`, written to `target/coverage/python/lcov.info`
  ([README L90](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/README.md#L79-L93)).
  The interpreter is `.venv/bin/python`, else `venv/bin/python`, else
  `python3` ([runners.py L338-L343](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/src/crapper/runners.py#L338-L343)),
  and it `pip install`s `coverage` and `pytest` into that interpreter when they
  are missing ([runners.py L395-L406](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/src/crapper/runners.py#L395-L406)).
- **Output**: a table on stdout, worst first, and `.metrics/crap.edn`, the EDN
  snapshot that unclebob's uml-viewer (a Clojure GUI) reads
  ([README L19-L45](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/README.md#L19-L45)).
- **Useful flags**: `--no-coverage`, `--use-existing-coverage`,
  `--coverage-command <cmd>`, `--changed` (git-modified files only),
  `--threshold N` (exit 2 when the worst score is above N), `-s <dir>`
  ([cli.py L39-L91](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/src/crapper/cli.py#L39-L91)).
  There is no exclude option.
- A function the coverage report does not mention scores **0%**, not N/A
  ([README L45](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/README.md#L45),
  [analyze.py L12-L25](https://github.com/unclebob/crapper/blob/fdd0c01387e4211c74b23c2cdd11c06d90883838/src/crapper/analyze.py#L12-L25)).

### Trial run

All runs from the throwaway worktree, `-s src/app`.

| Run | Command (abridged) | Wall time | Result |
|---|---|---|---|
| Baseline suite | `uv run pytest` (project addopts, with coverage) | 152 s (pytest: 105.6 s) | 740 passed, 1 xfailed |
| LCOV export | `uv run coverage lcov -o target/coverage/python/lcov.info` | ~1 s | 213 files |
| Complexity only | `crapper --no-coverage -s src/app` | 1 s | 521 functions, CRAP N/A |
| Existing coverage | `crapper --use-existing-coverage -s src/app` | 15 s (incl. first build and grammar download) | 521 functions scored |
| End to end | `crapper -s src/app --threshold 10 --coverage-command "uv run … pytest … && uv run … coverage lcov -o target/coverage/python/lcov.info"` | 109 s | Same 521 rows as above; exit 2 (worst 12.0 > 10) |

Distribution: complexity tops out at 10 (2 functions), consistent with
pylint's `max-complexity = 10` already enforced in `pyproject.toml`.
4 functions score above CRAP 10, 43 score 5 or more, none above 30.

Top 10 by CRAP:

| # | Function | File:line | CC | Cov% | CRAP | Reading |
|---|---|---|---|---|---|---|
| 1 | `health_page` | [src/app/frontend/pages/health.py:7](../../src/app/frontend/pages/health.py#L7) | 3 | 0.0 | 12.0 | **False positive.** `frontend/*` is omitted in `[tool.coverage.run]`, so it scores 0%. |
| 2 | `_overlap_errors` | [src/app/data/coverage.py:130](../../src/app/data/coverage.py#L130) | 9 | 75.0 | 10.3 | Real: lines 146, 150, 160 uncovered in the same run. |
| 3 | `_find_annual_minus_three_quarters` | [src/app/data/sources/sec_edgar/xbrl.py:366](../../src/app/data/sources/sec_edgar/xbrl.py#L366) | 10 | 90.0 | 10.1 | At the complexity cap and not fully covered. |
| 4 | `_ingest_one` | [src/app/data/batch.py:77](../../src/app/data/batch.py#L77) | 3 | 7.7 | 10.1 | Real: lines 84-96 (both `except` paths and the write) never run in tests. |
| 5 | `fill_eps_from_net_income` | [src/app/data/sources/alpha_vantage/parsing.py:105](../../src/app/data/sources/alpha_vantage/parsing.py#L105) | 10 | 100 | 10.0 | Fully covered; score is complexity alone. |
| 6 | `_find_native_fact` | [src/app/data/sources/sec_edgar/xbrl.py:284](../../src/app/data/sources/sec_edgar/xbrl.py#L284) | 9 | 90.0 | 9.1 | |
| 7 | `_find_ytd_fact` | [src/app/data/sources/sec_edgar/xbrl.py:319](../../src/app/data/sources/sec_edgar/xbrl.py#L319) | 9 | 90.0 | 9.1 | |
| 8 | `FeatureBuilder.build` | [src/app/services/features/builder.py:143](../../src/app/services/features/builder.py#L143) | 9 | 100 | 9.0 | |
| 9 | `baseline_levels` | [src/app/services/evaluation/baselines.py:46](../../src/app/services/evaluation/baselines.py#L46) | 8 | 87.5 | 8.1 | |
| 10 | `add_company` | [src/app/data/add_company.py:29](../../src/app/data/add_company.py#L29) | 8 | 100 | 8.0 | Tied with `_tag_chain_records` (chains.py:124) and `quarterly_facts_from_facts` (xbrl.py:103). |

60 entries score 0% coverage. They are mostly not test gaps: `Protocol`
method stubs (`Forecaster.fit`, `MLModel.predict`, the `_AdfResult` family in
`services/diagnostics/series.py`), `settings.py` properties and `frontend/`
(both omitted from coverage on purpose). Each still scores CRAP 2.0, so they do
not reach the top of the list, but `--threshold` would trip on `health_page`.

Complexity cross-check with radon 6.0.1 (`uvx --python 3.12 radon cc src/app -n C`):
radon gives `fill_eps_from_net_income` 12 and
`_find_annual_minus_three_quarters` 11, where crapper and pylint give 10.
The tools count boolean operators differently. Note: radon under uvx's default
interpreter failed on 3 files with PEP 695 syntax; it needs `--python 3.12`.

### How it would apply here

```bash
uv run poe test                                         # writes .coverage (pytest-cov)
uv run coverage lcov -o target/coverage/python/lcov.info
uvx --from C:/Users/leona/source/repos/crapper crapper --use-existing-coverage -s src/app
```

- **Local / skill**: yes. 15 s after the test run you already do.
- **pre-commit**: no. It needs a fresh coverage run (~2 min).
- **CI**: possible as a step after `poe test` in the `test` job, report-only.
  A `--threshold` gate needs the frontend false positive solved first; there
  is no exclude flag, so you would list the source trees with `-s` and leave
  `src/app/frontend` out.

### Overlap and gap

| Existing | Overlap | Gap crapper fills |
|---|---|---|
| pylint `mccabe` (`max-complexity = 10`) | Same metric family; CI already caps CC at 10. | Nothing on complexity alone. |
| pytest-cov + SonarCloud coverage | Same coverage data. | Neither joins coverage **per function** with complexity. That ranking is the one new thing. |
| radon / xenon | Complexity per function, mature (radon: 2,046 stars, MIT, last push 2024-10-20). | They do not read coverage. |

### Risks

- **Windows**: the default coverage path looks for `.venv/bin/python`, which
  does not exist on Windows, falls back to `python3` (here the Microsoft Store
  Python 3.12.10) and would `pip install` coverage and pytest into it. Not run
  for that reason. Always pass `--use-existing-coverage` or `--coverage-command`.
- Coverage-omitted files score 0%; no exclude flag.
- Maturity: two months old, no releases, unpinned tree-sitter, runtime grammar
  download.
- Licence: 0BSD (no conditions).

### Recommendation

**Try**, report-only. It is cheap once coverage exists, and it surfaced two
real gaps (`_ingest_one`, `_overlap_errors`) that the 98% total hides. Do not
gate CI on it yet.

---

## mutator

### What it is

A mutation tester for the same languages. Mutants are killed when tests fail
or time out and survive when tests pass; uncovered sites are not run; the
score is killed / (killed + survived)
([README L7](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/README.md#L7)).

- **Python mutations**: "the Java set, spelled `and`/`or`, `not`, and
  `True`/`False`" ([README L103](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/README.md#L96-L104)):
  `+`↔`-`, `*`↔`/`, `<`↔`<=`, `>`↔`>=`, `==`↔`!=`, `and`↔`or`, delete `not`
  and unary `-`, `True`↔`False`, `0`↔`1`
  ([sites.py L15-L33, L73](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/src/mutator/sites.py#L15-L33)).
  Sites are found with crapper's parser, so mutator **needs crapper**
  importable, either installed or as a sibling checkout `../crapper`
  ([crapper_link.py L18-L29](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/src/mutator/crapper_link.py#L18-L29)).
- **Target selection**: files under the paths you name (test files skipped);
  sites on lines the LCOV does not hit are marked uncovered and not run. After
  the first run it is differential: it reruns survivors and every site in a
  function whose text changed; `--mutate-all` ignores history
  ([README L17-L32](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/README.md#L17-L32)).
- **Source files are not edited in place.** Each worker is a directory under
  `target/mutation-workers/` holding a private copy of the mutated file, with
  the rest of the tree symlinked
  ([README L38-L42](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/README.md#L36-L42)).
  Python imports the copy because mutator prepends the worker's `src` to
  `PYTHONPATH` ([runner.py L52-L64](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/src/mutator/runner.py#L52-L64)).
  Two caveats: the symlinks point at the real tree, so a test that writes
  files writes into the real tree; and a non-scan run restores any files left
  under `target/mutator-backup/` into the tree
  ([engine.py L17-L31](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/src/mutator/engine.py#L17-L31)).
- **How it runs tests**: the baseline runs once in the real tree, then once in
  an unmutated worker; then one worker per core, each running the whole test
  command per mutant. Timeout is 10× the baseline, at least 2 s
  ([README L110](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/README.md#L108-L120)).
  The default Python command is the project's `.venv/bin/python -m pytest`,
  else mutator's own interpreter
  ([runner.py L155-L179](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/src/mutator/runner.py#L155-L179)).
  The repo documents the bug this fallback causes
  ([bugs/python-tests-run-with-mutators-virtualenv.md](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/bugs/python-tests-run-with-mutators-virtualenv.md)).
- **Exit codes**: 0 all killed, 2 baseline or worker failure, 3 a mutant
  survived ([README L34](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/README.md#L34)).
- **Output**: `.metrics/mutate/<namespace>.edn` plus a table on stdout.

### Trial run

Installed with `uvx --from <mutator clone> --with <crapper clone> mutator`
(a plain `uvx --from` fails: it cannot find the sibling crapper inside uv's
cache). Coverage came from the LCOV produced for crapper
(`--use-existing-coverage`). Every run passed an explicit `--test-command`
using the worktree's environment:
`uv run --project <worktree> --frozen --no-sync pytest -o addopts= -q -x -p no:cacheprovider --block-network --allowed-hosts=127.0.0.1 …`.
Windows symlinks worked on this machine.

| Run | Tests per mutant | Wall time | Killed | Survived | Uncovered | Score |
|---|---|---|---|---|---|---|
| `--scan src/app` (no tests) | — | 4 s | — | — | 158 of 870 sites | — |
| `dates.py`, only `tests/data/test_dates.py` | 1 file | 34 s | 2 | 5 | 5 | 28.6% |
| `dates.py`, whole `tests/` | 740 | 80 s, 89 s | — | — | — | Exit 2: worker build failed |
| `dates.py`, `tests/ -m "not vcr"`, `--mutate-all` | 730 | 121 s | 5 | 2 | 5 | 71.4% |
| `scale.py`, `tests/ -m "not vcr"` | 730 | 139 s | 9 | 0 | 0 | 100% |

What the runs show:

- **Narrow test commands lie.** With only `test_dates.py`, 3 of 5 survivors
  were killed once the whole suite ran: `nearest_quarter_end` is exercised by
  the SEC tests, not by `test_dates.py`.
- **A real gap.** Both survivors in
  [`inclusive_history_end`](../../src/app/data/dates.py#L76) (`+`→`-` and
  `1`→`0`) survive the whole suite. Its only caller passes the result as
  yfinance's exclusive `end`
  ([fetching.py:51](../../src/app/data/sources/yfinance_source/fetching.py#L51)),
  and no test asserts that argument. A test that checks the `end` passed to
  `history()` would kill both.
- **One real uncovered line**: [dates.py:65](../../src/app/data/dates.py#L65),
  the empty-series branch of `align_series_to_quarters` (LCOV `DA:65,0`).
- **Four false "uncovered" sites**: lines 42 and 44 sit inside a multi-line
  tuple whose statement coverage.py records on line 41. mutator's
  start-line rule did not catch this case.
- **Cassette tests fail inside workers.** With the whole suite, the unmutated
  worker failed on `tests/data/sources/test_fred.py::test_fetch_macro_series_returns_data`
  (`CannotOverwriteExistingCassetteException`; the request still carried
  `api_key`), and in a narrower run on
  `test_sec_edgar.py::test_resolve_cik_raises_for_unknown_ticker`. The same
  command passes in the real tree, and it also passed in a hand-made symlink
  overlay with mutator's `PYTHONPATH`. **Root cause not found.** mutator
  handled it correctly: it refused to count anything and exited 2.
  Excluding the 10 `@pytest.mark.vcr` tests (`-m "not vcr"`) was the
  workaround.
- Suite time without coverage: 63 s for all 740 tests, 29 s for the 730
  non-VCR tests.

**Extrapolation (not measured).** The scan found 870 sites in 133 files; 712
are covered, in 64 files. Files run one at a time; inside a file up to 12
mutants run at once. Using the two measured files (about 60 s of baseline and
worker check, plus about 75 s per batch of up to 12 mutants), the 94 batches
come to about **3 hours** for `src/app` on this machine with the non-VCR
suite. Later runs are differential and only rerun survivors and changed
functions.

### How it would apply here

Only in a throwaway worktree, one file at a time, from a skill or by hand.
Not in pre-commit (minutes per file). In CI, at most a manual
`workflow_dispatch` job on a few files; not on every PR.

### Overlap and gap

Nothing in the project measures test strength today; coverage only measures
execution. That gap is real. The established alternatives:

| Tool | Facts (from its repo, 2026-12-01) | Status here |
|---|---|---|
| mutmut | 1,615 stars, BSD-3-Clause, release 3.8.0 (2026-09-12). README: "runs on Linux, macOS and Windows… Windows has no `fork`, so there mutmut starts a new Python process for every mutant, which is slower." | **Not tried.** |
| cosmic-ray | 669 stars, MIT, last push 2026-11-26 | **Not tried.** |

mutator's advantages: differential reruns keyed on function text, and the
same function names as crapper. Its disadvantages for this project: Python is
one of seven languages, no Windows handling, no releases.

### Risks

- **Windows**: on a timeout it calls `os.killpg(process.pid, signal.SIGKILL)`
  ([runner.py L111-L115](https://github.com/unclebob/mutator/blob/264dc965fa79b60942018143e7e323b517635a69/src/mutator/runner.py#L107-L117)).
  Both are POSIX-only, so a timed-out mutant would likely crash the run on
  Windows. Found by reading the code; no mutant timed out in the trial.
- Default test command and default coverage both pick the wrong interpreter
  on Windows (`.venv/bin/python` lookups). Always pass `--test-command` and
  `--use-existing-coverage`.
- Symlink overlays touch the real tree; cassette tests fail in workers.
- Licence: 0BSD.

### Recommendation

**Try**, narrowly: one module at a time, in a throwaway worktree, with the
whole non-VCR suite as the test command. Before adopting it as the project's
mutation tool, run mutmut on the same two modules and compare. On *library
first* grounds, mutmut is the default choice unless mutator shows a clear
advantage.

---

## dryer

### What it is

A near-duplicate finder. It normalises each function (keeps call and method
names, operators and tree shape; drops locals, field names, literals and
keywords) and scores pairs by Jaccard similarity of subtree fingerprints
([README L7-L13, L49](https://github.com/unclebob/dryer/blob/ad371d460854b937039410d2c3889a4da94a753a/README.md#L7-L13);
[shape.py L104](https://github.com/unclebob/dryer/blob/ad371d460854b937039410d2c3889a4da94a753a/src/dryer/shape.py#L104)).
For Python a candidate is a function or method; nested functions are not
separate candidates
([README L110](https://github.com/unclebob/dryer/blob/ad371d460854b937039410d2c3889a4da94a753a/README.md#L101-L111)).
Defaults: threshold 0.82, at least 4 lines and 20 normalised nodes
([README L71-L76](https://github.com/unclebob/dryer/blob/ad371d460854b937039410d2c3889a4da94a753a/README.md#L70-L77)).
It compares all pairs within a language
([scan.py L64-L91](https://github.com/unclebob/dryer/blob/ad371d460854b937039410d2c3889a4da94a753a/src/dryer/scan.py#L64-L91)),
which is quadratic but fine at this size. It writes `.metrics/dry.edn` and
always exits 0 after a report, so it cannot gate anything by itself
([README L117](https://github.com/unclebob/dryer/blob/ad371d460854b937039410d2c3889a4da94a753a/README.md#L117)).
No coverage or tests needed.

### Trial run

`uvx --from <dryer clone> dryer -s src/app`: **3 s**.

| Threshold | Candidates |
|---|---|
| 0.82 (default) | 5 |
| 0.80 (ub-mode's rule) | 5 |
| 0.70 | 14 |
| 0.60 | 39 |

All 5 default candidates score 1.00:

| Pair | Reading |
|---|---|
| [data/exceptions.py:73-77](../../src/app/data/exceptions.py#L73) ↔ [services/diagnostics/exceptions.py:15-19](../../src/app/services/diagnostics/exceptions.py#L15) | Two `__str__` methods returning an f-string. Noise. |
| [diagnostics/figures.py:251-254](../../src/app/services/diagnostics/figures.py#L251) ↔ [:256-259](../../src/app/services/diagnostics/figures.py#L256) | Two one-line wrappers over `_heatmap`. Noise. |
| [diagnostics/transform_comparison.py:59-63](../../src/app/services/diagnostics/transform_comparison.py#L59) ↔ [features/transforms.py:52-56](../../src/app/services/features/transforms.py#L52) | Two "default is among the options" validators. |
| [transform_comparison.py:96-102](../../src/app/services/diagnostics/transform_comparison.py#L96) ↔ [transforms.py:76-82](../../src/app/services/features/transforms.py#L76) | `candidates_for` / `arms_for`: same lookup `POLICIES[target_family(v)].field`. |
| [transform_comparison.py:105-111](../../src/app/services/diagnostics/transform_comparison.py#L105) ↔ [transforms.py:100-106](../../src/app/services/features/transforms.py#L100) | `baseline_transform` / `default_arm`: same lookup again. |

The last three pairs are one signal: two parallel policy tables
(`TRANSFORM_POLICIES`, `TARGET_POLICIES`) keyed by `target_family`, each with
a "candidates" field and a "default" field and a validator tying them. That
may be intended (diagnostics vs. features); it is worth one look. None of the
five is worth a helper under CLAUDE.md's *No needless indirection* rule.

### Overlap and gap

| Tool | Result on `src/app` |
|---|---|
| pylint `duplicate-code` (min 6 lines, ignore comments/docstrings/signatures, as in `pyproject.toml`) | 0 findings, 6 s |
| jscpd 4.0.5 (`npx jscpd src/app --format python`, defaults) | 0 clones in 123 files, 13 s |
| SonarCloud duplication | **Not checked** (dashboard not opened in this review). |
| dryer | 5 candidates, all ≤ 7 lines |

dryer sees renamed-variable clones that token tools miss. On this codebase
that only found small, deliberate parallels.

### Risks

Same as crapper: young, unpinned tree-sitter, runtime grammar download, POSIX
launcher. Licence: 0BSD.

### Recommendation

**Skip** as a gate. The codebase is already DRY by the measures above. It costs
3 s, so a skill may run it on demand when a change adds code in an area with
parallel structures.

---

## ub-mode

### What it is

Two files that matter: a README and a 152-line `SKILL.md`
([README](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/README.md),
[SKILL.md](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/SKILL.md)).
Install by copying `SKILL.md` to `~/.claude/skills/ub-mode/SKILL.md` (or the
Cursor/Grok equivalent) and invoking `/ub-mode`
([README L18-L20](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/README.md#L18-L20)).
Its frontmatter has only `name` and `description`; it declares no allowed
tools, scripts or hooks.

### How it wires the tools into the agent

It does not wire them. It only **names** them:

- `## Crapper`: "Use the crapper tool. Reduce each function under CRAP 10 by
  splitting it, by testing it, or both."
  ([SKILL.md L108-L112](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/SKILL.md#L108-L112))
- `## Dryer`: "eliminate duplication that rank 0.8 or above"
  ([L114-L116](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/SKILL.md#L114-L116))
- `## Mutator`: "Cover the uncovered. Kill the survivors. Delete dead code."
  ([L118-L123](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/SKILL.md#L118-L123))

There is no command, path, install step, threshold flag or output format.
The agent is expected to find `./crapper` etc. on its own. The README lists
the repos as "companion tools" ([README L9-L16](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/README.md#L9-L16)).
Its thresholds also drift from the tools: dryer's default is 0.82, ub-mode
says 0.8.

### Interaction with this repo's CLAUDE.md

| ub-mode says | CLAUDE.md / memory says | Effect |
|---|---|---|
| "Commit often, in small ordered commits… Push to the main line at the end." ([L148-L152](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/SKILL.md#L148-L152)) | Never commit, push or open a PR without explicit permission; never stage. | **Direct conflict.** Pushing to `master` here also triggers deploy. |
| "Worktree Cleanup… reclaim the disk" ([L143-L146](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/SKILL.md#L143-L146)) | Deleting files is a hard-to-reverse act that needs approval. | Conflict unless scoped to throwaway worktrees. |
| "Kill the survivors", "Reduce each function under CRAP 10" | Do the work, run `poe check`, summarise, wait. | Compatible if the tool output becomes proposals, not unrequested edits. |
| "Use the crapper/mutator tool" | Run Python only through uv. | The tools' launchers use `python3 -m venv` and `pip`; the agent would break the rule unless told the uv command. |
| TDD, Fix Root Causes, Do not silence the compiler ([L29-L34](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/SKILL.md#L29-L34), [L79](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/SKILL.md#L79)) | Lint suppressions, typing and error-handling rules | Aligned; CLAUDE.md is already stricter and more specific. |
| "Keep a log… report it" ([L133-L136](https://github.com/unclebob/ub-mode/blob/3da62bf3fcfd2034de41f30d920d2739e566171f/SKILL.md#L133-L136)) | Summarise what changed and which files | Aligned. |

CLAUDE.md is loaded every session; a user-level skill is loaded on demand.
When both apply, the agent sees contradictory instructions, and the
commit/push rule is where that would cost most.

### Recommendation

**Do not install as-is.** Keep its useful idea (run deterministic gates after
the change works) in a project skill that states the exact commands and
defers to CLAUDE.md. Licence: MIT.

---

## Proposal: a project skill that runs the tools

*Proposal only. Nothing below has been created.*

**Where.** `C:\Users\leona\source\repos\CFO_Copilot\.claude\skills\quality-gates\SKILL.md`.
The commands are specific to this repository (poe tasks, VCR marker, coverage
omits), and `.claude/skills/` is already tracked here next to
`pep8-check` and `pytest-testing`, so the skill travels with the repo. A user
skill in `~/.claude/skills/` would suit only rules that apply to every
project. The tool clones stay outside the repo, in
`C:\Users\leona\source\repos\<tool>` (see [Final steps](#final-steps)).

**What it runs.**

1. **Coverage once, then crapper** (read-only on source):
   ```bash
   uv run poe test
   uv run coverage lcov -o target/coverage/python/lcov.info
   uvx --from C:/Users/leona/source/repos/crapper crapper --use-existing-coverage -s src/app
   ```
   Report functions above CRAP 10, ignoring `src/app/frontend` and
   `settings.py` (omitted from coverage). Use `--changed` to limit the report
   to files the current change touched.
2. **dryer on demand** (read-only on source, 3 s):
   `uvx --from C:/Users/leona/source/repos/dryer dryer -s src/app`. Report
   candidates in files the change touched.
3. **mutator, only for named modules, only in a throwaway worktree**:
   ```bash
   git worktree add <scratchpad>/mut HEAD --detach
   cd <scratchpad>/mut && uv sync --all-groups && uv run poe test
   uv run coverage lcov -o target/coverage/python/lcov.info
   uvx --from C:/Users/leona/source/repos/mutator --with C:/Users/leona/source/repos/crapper \
     mutator --use-existing-coverage \
     --test-command "uv run --project <scratchpad>/mut --frozen --no-sync pytest -o addopts= -q -x -p no:cacheprovider --block-network --allowed-hosts=127.0.0.1 -m \"not vcr\" tests" \
     src/app/<module>.py
   # copy .metrics/mutate/*.edn out, then:
   git worktree remove --force <scratchpad>/mut
   ```
   A worktree from `HEAD` tests committed code only. For uncommitted changes,
   copy the working tree to the scratchpad instead.

**How it respects CLAUDE.md** (to be written into the skill):

- Python only through `uv run` / `uvx --from <clone>`. Never the tools' `./crapper`
  launchers, never `pip`, never a bare `uvx mutator` or `uvx dryer` (PyPI
  name collision).
- Always pass `--use-existing-coverage`, and `--test-command` for mutator; the
  defaults pick the wrong interpreter on Windows.
- Never commit, push, stage, or open a PR. The skill ends with a summary and
  stops. This overrides ub-mode's "Commit and Push" if both are installed.
- Mutation only in a throwaway worktree or copy; never in the real checkout.
- No edits to tracked files without approval. Findings become a list of
  proposed tests or splits with `file:line`; the agent applies them only when
  the user's request already covers that change.
- Notebooks under `src/app/playground/` are out of scope (they contain no
  functions the tools see today, only `__init__.py`).

**Optional, needs approval:** add `.metrics/` to `.gitignore` so local runs do
not leave untracked files; add a poe task, for example
`crap = { shell = "uv run coverage lcov -o target/coverage/python/lcov.info && uvx --from ../crapper crapper --use-existing-coverage -s src/app" }`.

## Proposed adoption order

*Proposals, cheapest first.*

1. **crapper, local.** Clone, review, run the three commands above after a
   normal `poe test`. Act on the real gaps (`_ingest_one`, `_overlap_errors`).
2. **Project skill** with the crapper and dryer steps. Add `.metrics/` to
   `.gitignore` in the same change.
3. **Mutation testing pilot.** Run mutator on `dates.py` and `scale.py` again,
   and mutmut on the same two files. Compare survivors, time and Windows
   behaviour. Pick one. Add the mutator step to the skill only if it wins.
4. **CI, report-only** (only after 1-3 prove useful): in `lint_and_test.yml`'s
   `test` job, after "Run Tests", add a step that exports LCOV and runs crapper
   from a pinned clone, uploading `.metrics/crap.edn` as an artifact. No
   `--threshold` until the frontend false positive is handled.
5. **Skip** dryer as a gate and ub-mode as an installed skill.

## Final steps

For the user to run. Not performed in this review.

### a. Clone each repo, pinned to the reviewed commit

```bash
cd /c/Users/leona/source/repos
git clone https://github.com/unclebob/crapper.git && git -C crapper checkout fdd0c01387e4211c74b23c2cdd11c06d90883838
git clone https://github.com/unclebob/mutator.git && git -C mutator checkout 264dc965fa79b60942018143e7e323b517635a69
git clone https://github.com/unclebob/dryer.git   && git -C dryer   checkout ad371d460854b937039410d2c3889a4da94a753a
git clone https://github.com/unclebob/ub-mode.git && git -C ub-mode checkout 3da62bf3fcfd2034de41f30d920d2739e566171f
```

Each checkout leaves a detached `HEAD`. To update later, `git fetch` and review
`git diff <old-sha> <new-sha>` before checking out the new commit.

### b. Review before first use

| Repo | Read | Why |
|---|---|---|
| all three tools | `pyproject.toml` | Only deps: unpinned `tree-sitter`, `tree-sitter-language-pack`. Decide whether to pin them (for example run with `--with tree-sitter-language-pack==1.28.0`). |
| all three tools | `src/<tool>/…/treesitter.py` (`parser_for`) | Downloads a native grammar DLL at runtime to `%LOCALAPPDATA%\tree-sitter-language-pack\`. Network call plus native code. |
| all three tools | the launcher script (`crapper`, `mutator`, `dryer` at repo root) | Creates `.venv` with `python3` and runs `pip install -e`. Do not use it; use `uvx --from`. |
| all three tools | `cli.py` (`_git`, `_changed_files`) | Runs `git status` / `git rev-parse` for `--changed`. Read-only. |
| crapper | `src/crapper/runners.py` (`_python_executable`, `_ensure_python_module`, `_cover_python`, `run_shell`, `_clean_*`) | Default coverage: picks `python3` on Windows, `pip install`s into it, deletes old reports, runs `--coverage-command` through a shell. |
| crapper | `src/crapper/metrics.py` | Writes `.metrics/crap.edn`. |
| crapper | `uml` (zsh) | Launches the Clojure uml-viewer in the background. Not needed; ignore. |
| mutator | `src/mutator/workers.py` (`SKIP_LINK`, `symlink`, `create_workers`, `delete_tree`) | Builds symlink overlays into the real tree under `target/mutation-workers/` and deletes them after. |
| mutator | `src/mutator/engine.py` (`restore_backups`, `_restore_if_dirty`) | Can write into source files: restores `target/mutator-backup/` copies. |
| mutator | `src/mutator/runner.py` (`CommandRunner.run`, `_project_interpreter`) | Runs your test command via a shell; `os.killpg` on timeout (POSIX-only); sets `PYTHONPATH`. |
| mutator | `src/mutator/crapper_link.py` | Imports crapper from the environment or `../crapper/src`. |
| mutator | `bugs/python-tests-run-with-mutators-virtualenv.md` | Known Python interpreter bug. |
| dryer | `src/dryer/report.py` | Writes `.metrics/dry.edn`; otherwise read-only. |
| ub-mode | `SKILL.md` (all 152 lines) | Plain Markdown. Note L148-L152 (commit and push to main line). |
| all | `LICENSE` | 0BSD for the three tools, MIT for ub-mode. |

Nothing in the three tools runs on import beyond normal module loading; the
network and file effects above happen when a command runs.

### c. Point the skill and commands at the clones

- Use `uvx --from C:/Users/leona/source/repos/<tool> <tool> …`, run from the
  CFO_Copilot root (or from the throwaway worktree for mutator).
- mutator needs crapper too: `uvx --from …/mutator --with …/crapper mutator …`.
  The sibling-directory lookup does not work through uv's cache.
- `uvx --from <path>` builds a cached copy. After moving a clone to a new
  commit, add `--reinstall` once so uv rebuilds it.
- Reference the clone paths, never the PyPI names.

### d. Adoption order

Follow [Proposed adoption order](#proposed-adoption-order): crapper locally,
then the project skill (crapper + dryer, `.metrics/` ignored), then a
mutator-vs-mutmut pilot, then a report-only CI step.

## What was not verified

- crapper's and mutator's **default** coverage runners (would `pip install`
  into the system `python3`).
- mutator on a **timed-out** mutant on Windows (`os.killpg`).
- Root cause of the VCR cassette failures inside mutator workers.
- mutmut and cosmic-ray: facts from their repos only, not run.
- SonarCloud's duplication and coverage numbers for this project.
- The host that `tree-sitter-language-pack` downloads grammars from.
- The 3-hour full mutation estimate is an extrapolation from two files.

## Sources

| Source | Commit / version |
|---|---|
| https://github.com/unclebob/crapper | `fdd0c01387e4211c74b23c2cdd11c06d90883838` |
| https://github.com/unclebob/mutator | `264dc965fa79b60942018143e7e323b517635a69` |
| https://github.com/unclebob/dryer | `ad371d460854b937039410d2c3889a4da94a753a` |
| https://github.com/unclebob/ub-mode | `3da62bf3fcfd2034de41f30d920d2739e566171f` |
| https://github.com/boxed/mutmut (README) | `15e84f4288782214ad32e1864c9fc5610639ee9c` |
| https://github.com/sixty-north/cosmic-ray (metadata) | `be11371def3d7c9509ebead581cf04ee5dd044e6` |
| https://github.com/rubik/radon (metadata; run 6.0.1) | `54b88e5878b2724bf4d77f97349588b811abdff2` |
| https://github.com/kucherenko/jscpd (metadata; run 4.0.5) | `45390947bd3c77ed2c0a9a5863852197505a6821` |
| https://pypi.org/pypi/mutator/json, https://pypi.org/pypi/dryer/json | name-collision check, 2026-12-01 |
| This repository | `e304ed1` (`pyproject.toml`, `.pre-commit-config.yaml`, `.github/workflows/lint_and_test.yml`, `.gitignore`) |
