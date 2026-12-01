"""Run the quality gates set in the project's config/quality-gates.yaml.

Usage, from the project root:
    uv run --with pyyaml python <skill-dir>/run_gates.py report   # both gates + .metrics/quality-report.md
    uv run --with pyyaml python <skill-dir>/run_gates.py crap     # crapper's full table only
    uv run --with pyyaml python <skill-dir>/run_gates.py dry      # dryer's candidates only
"""

import argparse
import ast
import re
import subprocess  # nosec B404: runs the pinned tool clones with fixed arguments
import sys
from pathlib import Path

import yaml

DEFAULT_CONFIG = Path("config/quality-gates.yaml")
METRICS = Path(".metrics")
REPORT_PATH = METRICS / "quality-report.md"
LCOV_PATH = "target/coverage/python/lcov.info"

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
        return ["uvx", "--from", str(tools_dir / "crapper"), "crapper", "--use-existing-coverage", *roots]
    sizes = [
        part
        for key in ("min_nodes", "min_lines")
        if key in settings
        for part in (f"--{key.replace('_', '-')}", str(settings[key]))
    ]
    return ["uvx", "--from", str(tools_dir / "dryer"), "dryer", *roots, "--threshold", str(settings["threshold"]), *sizes]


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


def crap_findings(config: dict) -> list[dict]:
    """Return the functions in ``.metrics/crap.edn`` scoring above the threshold, worst first."""
    threshold = float(config["crap"]["threshold"])
    excluded = [Path(path) for path in config.get("exclude", [])]
    findings = []
    for entry in CRAP_ENTRY.finditer((METRICS / "crap.edn").read_text(encoding="utf-8")):
        if float(entry["crap"]) <= threshold:
            continue
        location = locate(entry["namespace"], entry["name"], Path(config["source"]))
        if location and any(location[0].is_relative_to(path) for path in excluded):
            continue
        findings.append({**entry.groupdict(), "location": location})
    return sorted(findings, key=lambda finding: -float(finding["crap"]))


def dry_findings() -> list[dict]:
    """Return the duplicate pairs in ``.metrics/dry.edn``, most similar first."""
    text = (METRICS / "dry.edn").read_text(encoding="utf-8")
    pairs = [match.groupdict() for match in DRY_CANDIDATE.finditer(text)]
    return sorted(pairs, key=lambda pair: (-float(pair["score"]), pair["left_file"], int(pair["left_start"])))


def _link(path: str, line: int | str) -> str:
    return f"[{path}:{line}](../{path}#L{line})"


def render_report(config: dict, crap: list[dict], dry: list[dict]) -> str:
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
    for pair in dry:
        where = f"{_link(pair['left_file'], pair['left_start'])} ↔ {_link(pair['right_file'], pair['right_start'])}"
        rows.append(f"| dry | {where} | {float(pair['score']):.2f} | extract only if it is one rule, not a repeated call |")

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
        "- ➖ Mutation: not run per commit (minutes per module); run it with the quality-gates skill",
        "",
        "Generated by `quality-gates/run_gates.py report`; thresholds in `config/quality-gates.yaml`.",
        "Do not edit: fix the code and commit again.",
        "",
    ]
    if rows:
        lines += ["**Findings**", "", "| Gate | Where | Score | Proposed fix |", "|---|---|---|---|", *rows, ""]
    return "\n".join(lines)


def report(config: dict) -> int:
    """Run both gates, write the report, and fail only when a blocking gate has findings."""
    for gate in ("crap", "dry"):
        status = run_tool(gate, config, quiet=True)
        if status != 0:
            return status
    crap, dry = crap_findings(config), dry_findings()
    REPORT_PATH.write_text(render_report(config, crap, dry), encoding="utf-8")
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
    parser.add_argument("command", choices=["report", "crap", "dry"])
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    arguments = parser.parse_args()
    config = yaml.safe_load(arguments.config.read_text(encoding="utf-8"))
    if arguments.command == "report":
        return report(config)
    return run_tool(arguments.command, config, quiet=False)


if __name__ == "__main__":
    sys.exit(main())
