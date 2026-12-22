"""Run: uv run --no-project --with pyyaml --with pytest pytest <skill-dir>/test_run_gates.py"""

import json
from pathlib import Path

import pytest
import run_gates
from run_gates import (
    copy_rescored_snapshots,
    covering_tests,
    crap_findings,
    dry_findings,
    locate,
    mutate_files,
    mutation_tests,
    near_threshold,
    render_report,
    scan_roots,
    tool_command,
)

CONFIG = {
    "source": "src/app",
    "exclude": ["src/app/frontend", "src/app/settings.py"],
    "crap": {"threshold": 10, "near": 8, "blocking": True},
    "dry": {"threshold": 0.82, "min_nodes": 20},
}


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    files = {
        "src/app/data/a.py": (
            "class Store:\n    def save(self):\n        pass\n\n\ndef load():\n    pass\n"
            "\n\ndef load_all():\n    pass\n\n\ndef parse():\n    pass\n"
        ),
        "src/app/frontend/page.py": "def page():\n    pass\n",
        "src/app/settings.py": "",
        "src/app/main.py": "",
        "src/app/notes.md": "",
        "src/app/__pycache__/x.pyc": "",
        ".metrics/crap.edn": (
            '{:entries [\n'
            '  {:name "page", :namespace "app.frontend.page", :complexity 3, :coverage 0.0, :crap 12.0}\n'
            '  {:name "save", :namespace "app.data.a.Store", :complexity 4, :coverage 20.0, :crap 11.5}\n'
            '  {:name "load", :namespace "app.data.a", :complexity 2, :coverage 100.0, :crap 2.0}\n'
            '  {:name "header", :namespace "app.frontend.page", :complexity 9, :coverage 100.0, :crap 9.0}\n'
            '  {:name "parse", :namespace "app.data.a", :complexity 7, :coverage 87.5, :crap 8.0}\n'
            '  {:name "load_all", :namespace "app.data.a", :complexity 10, :coverage 100.0, :crap 10.0}\n'
            "]}\n"
        ),
        ".metrics/dry.edn": (
            "{:candidates [\n"
            ' {:score 1.0\n  :language "python"\n'
            '  :left {:file "src/app/data/a.py", :start-line 6, :end-line 7}\n'
            '  :right {:file "src/app/main.py", :start-line 1, :end-line 2}\n'
            "  :left-nodes 43\n  :right-nodes 43}\n]}\n"
        ),
    }
    for path, text in files.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_excluded_folders_and_files_are_left_out(project: Path) -> None:
    roots = scan_roots(Path("src/app"), {Path("src/app/frontend"), Path("src/app/settings.py")})

    assert roots == [Path("src/app/data"), Path("src/app/main.py")]


def test_the_dry_command_passes_its_size_limits(project: Path) -> None:
    assert tool_command("dry", CONFIG)[-4:] == ["--threshold", "0.82", "--min-nodes", "20"]


@pytest.mark.parametrize("gate", ("crap", "dry"))
def test_a_gate_runs_on_a_language_pack_that_still_has_download(project: Path, gate: str) -> None:
    command = tool_command(gate, CONFIG)

    assert "tree-sitter-language-pack<2" in command


def test_mutation_runs_on_a_language_pack_that_still_has_download(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    contexts = {"files": {"src/app/main.py": {"contexts": {"1": ["tests/test_x.py::test_x|run"]}}}}
    commands: list[list[str]] = []

    def fake_run(command: list[str], **_: object) -> run_gates.subprocess.CompletedProcess[str]:
        if command[:4] == ["uv", "run", "coverage", "json"]:
            Path(command[-1]).write_text(json.dumps(contexts), encoding="utf-8")
        commands.append(command)
        return run_gates.subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(run_gates.subprocess, "run", fake_run)

    mutate_files(CONFIG, [Path("src/app/main.py")], Path("tools"))

    mutator = next(command for command in commands if command[0] == "uvx")
    assert "tree-sitter-language-pack<2" in mutator


def test_a_method_is_located_through_its_class(project: Path) -> None:
    assert locate("app.data.a.Store", "save", Path("src/app")) == (Path("src/app/data/a.py"), 2)


def test_only_scores_above_the_threshold_outside_exclude_are_findings(project: Path) -> None:
    findings = crap_findings(CONFIG)

    assert [(finding["name"], finding["location"]) for finding in findings] == [
        ("save", (Path("src/app/data/a.py"), 2))
    ]


def test_scores_from_near_up_to_the_threshold_outside_exclude_are_near(project: Path) -> None:
    near = near_threshold(CONFIG)

    assert [(entry["name"], entry["location"]) for entry in near] == [
        ("load_all", (Path("src/app/data/a.py"), 10)),
        ("parse", (Path("src/app/data/a.py"), 14)),
    ]


def test_without_a_near_margin_nothing_is_near(project: Path) -> None:
    config = {**CONFIG, "crap": {"threshold": 10, "blocking": True}}

    assert near_threshold(config) == []


def test_the_report_lists_passing_functions_near_the_threshold_with_a_fix(project: Path) -> None:
    report = render_report(CONFIG, crap_findings(CONFIG), dry_findings(), near_threshold(CONFIG))

    assert "**Near the CRAP threshold** (8 ≤ CRAP ≤ 10, passing)\n" in report
    assert "| [src/app/data/a.py:10](../src/app/data/a.py#L10) `load_all` | 10.0 | at its floor: only a split lowers it (complexity 10) |" in report
    assert "| [src/app/data/a.py:14](../src/app/data/a.py#L14) `parse` | 8.0 | test the uncovered branches (88 % covered) |" in report


def test_with_nothing_near_the_report_has_no_near_section(project: Path) -> None:
    assert "Near the CRAP threshold" not in render_report(CONFIG, crap_findings(CONFIG), dry_findings(), [])


def test_the_report_links_each_finding(project: Path) -> None:
    report = render_report(CONFIG, crap_findings(CONFIG), dry_findings())

    assert "[src/app/data/a.py:2](../src/app/data/a.py#L2) `save` | 11.5 |" in report
    assert "[src/app/data/a.py:6](../src/app/data/a.py#L6) ↔ [src/app/main.py:1]" in report


def test_a_reviewed_pair_shows_its_verdict_instead_of_the_proposed_fix(project: Path) -> None:
    reviewed = {"src/app/data/a.py:6 ↔ src/app/main.py:1": "kept: same shape, different rules"}
    config = {**CONFIG, "dry": {**CONFIG["dry"], "reviewed": reviewed}}

    report = render_report(config, [], dry_findings())

    assert "| 1.00 | reviewed, kept: same shape, different rules |" in report
    assert "extract only if" not in report


def test_a_blocking_gate_with_findings_fails_the_report(project: Path) -> None:
    report = render_report(CONFIG, crap_findings(CONFIG), dry_findings())

    assert report.startswith("## ❌ Quality gates failed\n")
    assert "- ❌ CRAP: 1 function above 10\n" in report
    assert "- ⚠️ Duplication: 1 pair at similarity ≥ 0.82 (report-only)\n" in report


def test_report_only_findings_leave_the_report_passed(project: Path) -> None:
    config = {**CONFIG, "crap": {"threshold": 10, "blocking": False}}

    report = render_report(config, crap_findings(config), [])

    assert report.startswith("## ✅ Quality gates passed\n")
    assert "- ⚠️ CRAP: 1 function above 10 (report-only)\n" in report
    assert "- ✅ Duplication: 0 pairs at similarity ≥ 0.82 (report-only)\n" in report


def test_each_source_file_maps_to_the_tests_that_ran_it() -> None:
    contexts = {
        "files": {
            "src\\app\\data\\a.py": {
                "contexts": {
                    "1": [""],
                    "6": ["", "tests/data/test_a.py::test_load|run", "tests/test_main.py::test_x[1]|run"],
                    "7": ["tests/data/test_a.py::test_load|run"],
                }
            }
        }
    }

    assert covering_tests(contexts) == {
        "src/app/data/a.py": {"tests/data/test_a.py::test_load", "tests/test_main.py::test_x[1]"}
    }


def test_a_file_is_mutated_against_its_tests_and_its_own_test_module(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "tests/data").mkdir(parents=True)
    (tmp_path / "tests/data/test_a.py").write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    covering = {"src/app/data/a.py": {"tests/test_main.py::test_x[1]"}}

    assert mutation_tests(Path("src/app/data/a.py"), covering) == ["tests/data/test_a.py", "tests/test_main.py::test_x[1]"]
    assert mutation_tests(Path("src/app/data/b.py"), covering) == []


def test_a_file_whose_baseline_fails_is_skipped_and_the_rest_still_run(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    contexts = {"files": {path: {"contexts": {"1": ["tests/test_x.py::test_x|run"]}} for path in ("src/app/data/a.py", "src/app/main.py")}}
    mutated: list[str] = []

    def fake_run(command: list[str], **_: object) -> run_gates.subprocess.CompletedProcess[str]:
        if command[:4] == ["uv", "run", "coverage", "json"]:
            Path(command[-1]).write_text(json.dumps(contexts), encoding="utf-8")
        if command[0] == "uvx":
            mutated.append(command[command.index("mutator") + 1])
            return run_gates.subprocess.CompletedProcess(command, 2 if len(mutated) == 1 else 0)
        return run_gates.subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(run_gates.subprocess, "run", fake_run)

    status = mutate_files(CONFIG, [], Path("tools"))

    assert mutated == ["src/app/data/a.py", "src/app/main.py"]
    assert status == 2
    assert "src/app/data/a.py" in capsys.readouterr().err


def test_the_report_scores_mutation_from_the_last_run_snapshots(project: Path) -> None:
    (project / ".metrics/mutate").mkdir()
    (project / ".metrics/mutate/app.data.a.edn").write_text(
        '{:version 1\n :source "src/app/data/a.py"\n :forms [{:id "defn/load" :killed 3 :survived 1}\n'
        '         {:id "defn/save" :killed 0 :survived 0}]}\n',
        encoding="utf-8",
    )

    report = render_report(CONFIG, [], [])

    assert "- ⚠️ Mutation: 1 survivor of 4 mutants, score 75 % (report-only, last `mutate` run)\n" in report


def test_without_a_mutation_run_the_report_says_how_to_start_one(project: Path) -> None:
    assert "- ➖ Mutation: not run yet (`run_gates.py mutate`)\n" in render_report(CONFIG, [], [])


def test_a_snapshot_whose_only_change_is_its_timestamp_is_not_copied_back(tmp_path: Path) -> None:
    source, destination = tmp_path / "worktree", tmp_path / "checkout"
    for directory, tested_at, killed in ((source, "2026-12-02", 3), (destination, "2026-12-01", 3)):
        directory.mkdir()
        for name, kills in (("same.edn", killed), ("rescored.edn", killed + (directory == source))):
            (directory / name).write_text(f'{{:version 1 :tested-at "{tested_at}" :killed {kills}}}', encoding="utf-8")

    copy_rescored_snapshots(source, destination)

    assert '"2026-12-01"' in (destination / "same.edn").read_text(encoding="utf-8")
    assert ":killed 4" in (destination / "rescored.edn").read_text(encoding="utf-8")


def test_the_same_inputs_give_the_same_report(project: Path) -> None:
    first = render_report(CONFIG, crap_findings(CONFIG), dry_findings())

    assert render_report(CONFIG, crap_findings(CONFIG), dry_findings()) == first
