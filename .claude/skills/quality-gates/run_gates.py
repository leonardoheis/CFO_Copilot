"""Run the quality gates set in the project's config/quality-gates.yaml.

Usage, from the project root:
    uv run --with pyyaml python <skill-dir>/run_gates.py report   # both gates + .metrics/quality-report.md
    uv run --with pyyaml python <skill-dir>/run_gates.py crap     # crapper's full table only
    uv run --with pyyaml python <skill-dir>/run_gates.py dry      # dryer's candidates only
    uv run --with pyyaml python <skill-dir>/run_gates.py mutate [paths]   # mutator, per file
"""

import argparse
import ast
import json
import os
import re
import shutil
import subprocess  # nosec B404: runs the pinned tool clones with fixed arguments
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

import yaml

DEFAULT_CONFIG = Path("config/quality-gates.yaml")
METRICS = Path(".metrics")
REPORT_PATH = METRICS / "quality-report.md"
LCOV_PATH = "target/coverage/python/lcov.info"
MUTATION_DIR = Path("target/mutation")
# The clones ask for tree-sitter-language-pack>=0.7 and import download/get_parser,
# which 2.0 removed; uvx resolves the newest, so every tool run caps it here.
LANGUAGE_PACK = "tree-sitter-language-pack<2"
MUTATION_FORM = re.compile(r":killed (\d+)\s+:survived (\d+)")
# mutator restamps every snapshot on every run, scored or not.
TESTED_AT = re.compile(r' :tested-at "[^"]*"')

CRAP_ENTRY = re.compile(
    r'\{:name "(?P<name>[^"]*)", :namespace "(?P<namespace>[^"]*)", '
    r":complexity (?P<complexity>\d+), :coverage (?P<coverage>[\d.]+), :crap (?P<crap>[\d.]+)\}"
)
SPAN = r'\{{:file "(?P<{0}_file>[^"]+)", :start-line (?P<{0}_start>\d+), :end-line (?P<{0}_end>\d+)\}}'
DRY_CANDIDATE = re.compile(
    r":score (?P<score>[\d.]+)\s+:language \"[^\"]*\"\s+"
    rf":left {SPAN.format('left')}\s+:right {SPAN.format('right')}"
)


def scan_roots(source: Path, excluded: set[Path]) -> list[Path]:
    """Return the fewest files and folders under ``source`` that leave out every excluded path."""
    if source in excluded:
        return []
    if source.is_file() or not any(path.is_relative_to(source) for path in excluded):
        return [source]
    roots: list[Path] = []
    for child in sorted(source.iterdir()):
        if child.name == "__pycache__" or (child.is_file() and child.suffix != ".py"):
            continue
        roots += scan_roots(child, excluded)
    return roots


def tool_command(gate: str, config: dict) -> list[str]:
    """Return the crapper or dryer command line the config describes."""
    tools_dir = Path(config.get("tools_dir", ".."))
    excluded = {Path(path) for path in config.get("exclude", [])}
    settings = config[gate]
    roots = [
        argument
        for root in scan_roots(Path(config["source"]), excluded)
        for argument in ("-s", root.as_posix())
    ]
    if gate == "crap":
        # No --threshold: the report applies it, so one failing score never hides the rest.
        return ["uvx", "--from", str(tools_dir / "crapper"), "--with", LANGUAGE_PACK, "crapper", "--use-existing-coverage", *roots]
    sizes = [
        part
        for key in ("min_nodes", "min_lines")
        if key in settings
        for part in (f"--{key.replace('_', '-')}", str(settings[key]))
    ]
    return ["uvx", "--from", str(tools_dir / "dryer"), "--with", LANGUAGE_PACK, "dryer", *roots, "--threshold", str(settings["threshold"]), *sizes]


def run_tool(gate: str, config: dict, *, quiet: bool) -> int:
    """Run crapper (after exporting coverage) or dryer; return its exit code."""
    output = subprocess.DEVNULL if quiet else None
    if gate == "crap":
        lcov = subprocess.run(  # nosec B603 B607
            ["uv", "run", "coverage", "lcov", "-o", LCOV_PATH], check=False, stdout=output
        )
        if lcov.returncode != 0:
            print("No coverage data: run the tests first (e.g. `poe test`).", file=sys.stderr)
            return lcov.returncode
    return subprocess.run(tool_command(gate, config), check=False, stdout=output).returncode  # nosec B603 B607


def locate(namespace: str, name: str, source: Path) -> tuple[Path, int] | None:
    """Return the file and line of crapper's ``namespace``/``name``, or None if not found."""
    parts = namespace.split(".")
    for split in range(len(parts), 0, -1):
        module = source.parent.joinpath(*parts[:split])
        for candidate in (module.with_suffix(".py"), module / "__init__.py"):
            if candidate.is_file():
                return candidate, _definition_line(candidate, parts[split:], name)
    return None


def _definition_line(path: Path, classes: list[str], name: str) -> int:
    scope: list[ast.stmt] = ast.parse(path.read_text(encoding="utf-8")).body
    for class_name in classes:
        scope = next(
            (node.body for node in scope if isinstance(node, ast.ClassDef) and node.name == class_name),
            [],
        )
    return next(
        (
            node.lineno
            for node in scope
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name
        ),
        1,
    )


def _crap_entries_scoring(config: dict, kept: Callable[[float], bool]) -> list[dict]:
    excluded = [Path(path) for path in config.get("exclude", [])]
    entries = []
    for entry in CRAP_ENTRY.finditer((METRICS / "crap.edn").read_text(encoding="utf-8")):
        if not kept(float(entry["crap"])):
            continue
        location = locate(entry["namespace"], entry["name"], Path(config["source"]))
        if location and any(location[0].is_relative_to(path) for path in excluded):
            continue
        entries.append({**entry.groupdict(), "location": location})
    return sorted(entries, key=lambda entry: -float(entry["crap"]))


def crap_findings(config: dict) -> list[dict]:
    """Return the functions in ``.metrics/crap.edn`` scoring above the threshold, worst first."""
    threshold = float(config["crap"]["threshold"])
    return _crap_entries_scoring(config, lambda score: score > threshold)


def near_threshold(config: dict) -> list[dict]:
    """Return the passing functions scoring from the ``near`` margin up to the threshold, worst first."""
    settings = config["crap"]
    if "near" not in settings:
        return []
    near, threshold = float(settings["near"]), float(settings["threshold"])
    return _crap_entries_scoring(config, lambda score: near <= score <= threshold)


def dry_findings() -> list[dict]:
    """Return the duplicate pairs in ``.metrics/dry.edn``, most similar first."""
    text = (METRICS / "dry.edn").read_text(encoding="utf-8")
    pairs = [match.groupdict() for match in DRY_CANDIDATE.finditer(text)]
    return sorted(pairs, key=lambda pair: (-float(pair["score"]), pair["left_file"], int(pair["left_start"])))


def covering_tests(contexts: dict) -> dict[str, set[str]]:
    """Return each measured file's tests, from ``coverage json --show-contexts``."""
    return {
        path.replace("\\", "/"): {
            context.split("|")[0] for line_contexts in data["contexts"].values() for context in line_contexts if context
        }
        for path, data in contexts["files"].items()
    }


def mutation_tests(source_file: Path, covering: dict[str, set[str]], tests_dir: Path = Path("tests")) -> list[str]:
    """Return the tests a file's mutants run against: the tests that ran it, plus its own test module."""
    ran = covering.get(source_file.as_posix(), set())
    if not ran:
        return []
    # Module-level lines run at import, before any test, so no test is credited with them.
    own = {path.as_posix() for path in tests_dir.rglob(f"test_{source_file.stem}.py")}
    return sorted(own | {test for test in ran if test.split("::")[0] not in own})


def mutate(config: dict, targets: list[Path]) -> int:
    """Mutate a throwaway worktree of the current code, then copy its snapshots back."""
    # Workers symlink the tree, and Path.resolve() follows the links: a mutant that
    # breaks a test's output path writes to the real files of whichever tree it runs in.
    root = Path.cwd()
    tools_dir = Path(config.get("tools_dir", "..")).resolve()
    snapshots = METRICS / "mutate"
    commit = _git("stash", "create") or _git("rev-parse", "HEAD")  # tracked edits, index untouched
    worktree = Path(tempfile.gettempdir()) / f"{root.name}-mutation"
    _git("worktree", "remove", "--force", str(worktree))
    _git("worktree", "add", "--detach", str(worktree), commit)
    try:
        os.chdir(worktree)
        subprocess.run(["uv", "sync", "--frozen", "--all-groups", "-q"], check=True)  # nosec B603 B607
        if (root / snapshots).is_dir():
            shutil.copytree(root / snapshots, snapshots, dirs_exist_ok=True)
        status = mutate_files(config, targets, tools_dir)
        copy_rescored_snapshots(snapshots, root / snapshots)
    finally:
        os.chdir(root)
        _git("worktree", "remove", "--force", str(worktree))
    return status


def copy_rescored_snapshots(source: Path, destination: Path) -> None:
    """Copy each snapshot back unless only mutator's ``:tested-at`` stamp changed."""
    destination.mkdir(parents=True, exist_ok=True)
    for snapshot in sorted(source.glob("*.edn")):
        target = destination / snapshot.name
        new = snapshot.read_text(encoding="utf-8")
        if not target.is_file() or TESTED_AT.sub("", new) != TESTED_AT.sub("", target.read_text(encoding="utf-8")):
            target.write_text(new, encoding="utf-8")


def _git(*arguments: str) -> str:
    result = subprocess.run(["git", *arguments], check=False, capture_output=True, text=True)  # nosec B603 B607
    return result.stdout.strip()


def mutate_files(config: dict, targets: list[Path], tools_dir: Path) -> int:
    """Run mutator file by file, each against only the tests that reach that file."""
    settings = config.get("mutate", {})
    markers = settings.get("exclude_markers", [])
    pytest_args = [*settings.get("pytest_args", []), *(["-m", " and ".join(f"not {m}" for m in markers)] if markers else [])]
    data_file, contexts_json = MUTATION_DIR / "contexts.coverage", MUTATION_DIR / "contexts.json"
    (MUTATION_DIR / "args").mkdir(parents=True, exist_ok=True)

    env = {**os.environ, "COVERAGE_FILE": str(data_file)}
    for command in (
        ["uv", "run", "pytest", "-q", "-p", "no:cacheprovider", *pytest_args,
         f"--cov={config['source']}", "--cov-context=test", "--cov-report="],
        ["uv", "run", "coverage", "json", f"--data-file={data_file}", "--show-contexts", "-q", "-o", str(contexts_json)],
        ["uv", "run", "coverage", "lcov", f"--data-file={data_file}", "-q", "-o", LCOV_PATH],
    ):
        status = subprocess.run(command, check=False, env=env, stdout=subprocess.DEVNULL).returncode  # nosec B603 B607
        if status != 0:
            print(f"Failed before mutating: {' '.join(command[:4])}", file=sys.stderr)
            return status
    covering = covering_tests(json.loads(contexts_json.read_text(encoding="utf-8")))

    excluded = {Path(path) for path in config.get("exclude", [])}
    roots = targets or scan_roots(Path(config["source"]), excluded)
    files = sorted({file for root in roots for file in ([root] if root.is_file() else root.rglob("*.py"))})
    survivors, failed = False, []
    for index, file in enumerate(files, start=1):
        tests = mutation_tests(file, covering)
        if not tests:
            continue
        args_file = MUTATION_DIR / "args" / f"{file.as_posix().replace('/', '.')}.txt"
        args_file.write_text("\n".join(["-q", "-x", "-p", "no:cacheprovider", *pytest_args, *tests]) + "\n", encoding="utf-8")
        print(f"[{index}/{len(files)}] {file.as_posix()}: {len(tests)} test targets", flush=True)
        status = subprocess.run(  # nosec B603 B607
            ["uvx", "--from", str(tools_dir / "mutator"), "--with", str(tools_dir / "crapper"), "--with", LANGUAGE_PACK, "mutator",
             file.as_posix(), "--use-existing-coverage",
             "--timeout-factor", str(settings.get("timeout_factor", 10)),
             # --frozen --no-sync: a worker must never re-sync the shared .venv from its overlay.
             "--test-command", f"uv run --frozen --no-sync pytest @{args_file.resolve().as_posix()}"],
            check=False,
        ).returncode
        if status == 2:
            print(f"Baseline or worker failure on {file.as_posix()}; skipped, nothing scored.", file=sys.stderr)
            failed.append(file.as_posix())
        survivors |= status == 3
    if failed:
        print(f"Not scored (baseline or worker failure): {', '.join(failed)}", file=sys.stderr)
        return 2
    return 3 if survivors else 0


def mutation_line() -> str:
    """Return the report's mutation line, scored from the snapshots of the last ``mutate`` run."""
    counts = [
        (int(killed), int(survived))
        for snapshot in sorted((METRICS / "mutate").glob("*.edn"))
        for killed, survived in MUTATION_FORM.findall(snapshot.read_text(encoding="utf-8"))
    ]
    killed, survived = sum(pair[0] for pair in counts), sum(pair[1] for pair in counts)
    if not killed + survived:
        return "- ➖ Mutation: not run yet (`run_gates.py mutate`)"
    icon = "✅" if not survived else "⚠️"
    return (
        f"- {icon} Mutation: {survived} survivor{'' if survived == 1 else 's'} of {killed + survived} mutants, "
        f"score {100 * killed / (killed + survived):.0f} % (report-only, last `mutate` run)"
    )


def _link(path: str, line: int | str) -> str:
    return f"[{path}:{line}](../{path}#L{line})"


def render_report(config: dict, crap: list[dict], dry: list[dict], near: Sequence[dict] = ()) -> str:
    """Return the Markdown report. Deterministic, so an unchanged baseline leaves it unchanged."""
    crap_settings, dry_settings = config["crap"], config["dry"]
    rows = []
    for finding in crap:
        path, line = finding["location"] or (Path(finding["namespace"]), 1)
        coverage, complexity = float(finding["coverage"]), int(finding["complexity"])
        fix = (
            f"split it (complexity {complexity})"
            if complexity > float(crap_settings["threshold"])
            else f"test the uncovered branches ({coverage:.0f} % covered)"
        )
        rows.append(f"| crap | {_link(path.as_posix(), line)} `{finding['name']}` | {float(finding['crap']):.1f} | {fix} |")
    reviewed = dry_settings.get("reviewed", {})
    for pair in dry:
        where = f"{_link(pair['left_file'], pair['left_start'])} ↔ {_link(pair['right_file'], pair['right_start'])}"
        key = f"{pair['left_file']}:{pair['left_start']} ↔ {pair['right_file']}:{pair['right_start']}"
        fix = f"reviewed, {reviewed[key]}" if key in reviewed else "extract only if it is one rule, not a repeated call"
        rows.append(f"| dry | {where} | {float(pair['score']):.2f} | {fix} |")

    def gate_line(label: str, findings: list[dict], unit: str, condition: str, settings: dict) -> str:
        blocking = settings.get("blocking", False)
        icon = "✅" if not findings else "❌" if blocking else "⚠️"
        count = f"{len(findings)} {unit}{'' if len(findings) == 1 else 's'}"
        return f"- {icon} {label}: {count} {condition}{'' if blocking else ' (report-only)'}"

    failed = any(found and settings.get("blocking", False) for found, settings in ((crap, crap_settings), (dry, dry_settings)))
    lines = [
        "## ❌ Quality gates failed" if failed else "## ✅ Quality gates passed",
        "",
        "**Gates**",
        "",
        gate_line("CRAP", crap, "function", f"above {crap_settings['threshold']}", crap_settings),
        gate_line("Duplication", dry, "pair", f"at similarity ≥ {dry_settings['threshold']}", dry_settings),
        mutation_line(),
        "",
        "Generated by `quality-gates/run_gates.py report`; thresholds in `config/quality-gates.yaml`.",
        "Do not edit: fix the code and commit again.",
        "",
    ]
    if rows:
        lines += ["**Findings**", "", "| Gate | Where | Score | Proposed fix |", "|---|---|---|---|", *rows, ""]
    if near:
        near_rows = []
        for entry in near:
            path, line = entry["location"] or (Path(entry["namespace"]), 1)
            coverage = float(entry["coverage"])
            # Fully covered, CRAP equals complexity: no test can lower it. A warning, not
            # a request to split: the skill proposes a split only above the threshold.
            fix = (
                f"at its floor: only a split lowers it (complexity {entry['complexity']})"
                if coverage == 100
                else f"test the uncovered branches ({coverage:.0f} % covered)"
            )
            near_rows.append(f"| {_link(path.as_posix(), line)} `{entry['name']}` | {float(entry['crap']):.1f} | {fix} |")
        lines += [
            f"**Near the CRAP threshold** ({crap_settings['near']} ≤ CRAP ≤ {crap_settings['threshold']}, passing)",
            "",
            "| Where | CRAP | Proposed fix |",
            "|---|---|---|",
            *near_rows,
            "",
        ]
    return "\n".join(lines)


def report(config: dict) -> int:
    """Run both gates, write the report, and fail only when a blocking gate has findings."""
    for gate in ("crap", "dry"):
        status = run_tool(gate, config, quiet=True)
        if status != 0:
            return status
    crap, dry = crap_findings(config), dry_findings()
    REPORT_PATH.write_text(render_report(config, crap, dry, near_threshold(config)), encoding="utf-8")
    failed = [
        gate
        for gate, findings in (("crap", crap), ("dry", dry))
        if findings and config[gate].get("blocking", False)
    ]
    print(f"crap: {len(crap)} above threshold, dry: {len(dry)} duplicates; see {REPORT_PATH.as_posix()}")
    if failed:
        print(f"Blocking gates failed: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["report", "crap", "dry", "mutate"])
    parser.add_argument("paths", nargs="*", type=Path, help="mutate only: files or folders (default: the source)")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    arguments = parser.parse_args()
    config = yaml.safe_load(arguments.config.read_text(encoding="utf-8"))
    if arguments.command == "report":
        return report(config)
    if arguments.command == "mutate":
        return mutate(config, arguments.paths)
    return run_tool(arguments.command, config, quiet=False)


if __name__ == "__main__":
    sys.exit(main())
