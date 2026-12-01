"""Run: uv run --no-project --with pyyaml --with pytest pytest <skill-dir>/test_run_gates.py"""

from pathlib import Path

import pytest
from run_gates import crap_findings, dry_findings, locate, render_report, scan_roots, tool_command

CONFIG = {
    "source": "src/app",
    "exclude": ["src/app/frontend", "src/app/settings.py"],
    "crap": {"threshold": 10, "blocking": True},
    "dry": {"threshold": 0.82, "min_nodes": 20},
}


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    files = {
        "src/app/data/a.py": "class Store:\n    def save(self):\n        pass\n\n\ndef load():\n    pass\n",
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


def test_a_method_is_located_through_its_class(project: Path) -> None:
    assert locate("app.data.a.Store", "save", Path("src/app")) == (Path("src/app/data/a.py"), 2)


def test_only_scores_above_the_threshold_outside_exclude_are_findings(project: Path) -> None:
    findings = crap_findings(CONFIG)

    assert [(finding["name"], finding["location"]) for finding in findings] == [
        ("save", (Path("src/app/data/a.py"), 2))
    ]


def test_the_report_links_each_finding(project: Path) -> None:
    report = render_report(CONFIG, crap_findings(CONFIG), dry_findings())

    assert "[src/app/data/a.py:2](../src/app/data/a.py#L2) `save` | 11.5 |" in report
    assert "[src/app/data/a.py:6](../src/app/data/a.py#L6) ↔ [src/app/main.py:1]" in report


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


def test_the_same_inputs_give_the_same_report(project: Path) -> None:
    first = render_report(CONFIG, crap_findings(CONFIG), dry_findings())

    assert render_report(CONFIG, crap_findings(CONFIG), dry_findings()) == first
