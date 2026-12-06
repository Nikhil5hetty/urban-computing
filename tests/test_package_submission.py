"""UC-074: scripts/package_submission.py builds submission/ from a git checkout."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location(
        "package_submission", ROOT / "scripts" / "package_submission.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A tiny repository laid out like the project, with ignored data and results."""
    r = tmp_path / "repo"
    for rel, text in {
        ".gitignore": "data/raw/*\n!data/raw/.gitkeep\nresults/*\n!results/README.md\n"
        "paper/*.pdf\nslides/*.pdf\nsubmission/\n",
        "README.md": "project\n",
        "docs/INSTALL.md": "install\n",
        "docs/USER_MANUAL.md": "manual\n",
        "data/raw/.gitkeep": "",
        "results/README.md": "results\n",
        "src/pkg.py": "x = 1\n",
    }.items():
        (r / rel).parent.mkdir(parents=True, exist_ok=True)
        (r / rel).write_text(text, encoding="utf-8")
    _git(r.parent, "init", "-q", str(r))
    _git(r, "-c", "user.name=t", "-c", "user.email=t@example.org", "add", "-A")
    _git(r, "-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-qm", "init")
    # Untracked and ignored files that must never reach the source zip.
    (r / "data/raw/2026-10-01_istdaten.csv").write_text("secret raw data\n", encoding="utf-8")
    (r / "results/REPORT.md").write_text("# Project evaluation (real data)\n", encoding="utf-8")
    (r / "results/results.json").write_text(json.dumps({"meta": {"sample": False}}))
    (r / "paper").mkdir()
    (r / "paper/main.pdf").write_bytes(b"%PDF-1.5 paper")
    return r


def test_builds_submission_with_paper_report_manuals_and_source(repo: Path) -> None:
    mod = _load()
    out = repo / "submission"
    files = mod.package(repo, out)
    names = sorted(p.name for p in files)
    assert names == [
        "INSTALL.md",
        "MANIFEST.txt",
        "REPORT.md",
        "USER_MANUAL.md",
        "paper.pdf",
        "source.zip",
    ]
    assert (out / "paper.pdf").read_bytes() == b"%PDF-1.5 paper"
    assert (out / "REPORT.md").read_text().startswith("# Project evaluation (real data)")
    manifest = (out / "MANIFEST.txt").read_text()
    assert "commit " in manifest and "paper.pdf" in manifest and "source.zip" in manifest


def test_source_zip_has_tracked_files_only_and_no_data(repo: Path) -> None:
    mod = _load()
    mod.package(repo, repo / "submission")
    with zipfile.ZipFile(repo / "submission" / "source.zip") as z:
        names = z.namelist()
    assert "urban-computing/src/pkg.py" in names
    assert "urban-computing/data/raw/.gitkeep" in names
    assert not any(n.endswith(".csv") or "results/REPORT.md" in n for n in names)
    assert not any(n.endswith(".pdf") for n in names)


def test_slides_pdf_is_included_when_built(repo: Path) -> None:
    mod = _load()
    (repo / "slides").mkdir()
    (repo / "slides/main.pdf").write_bytes(b"%PDF slides")
    files = mod.package(repo, repo / "submission")
    assert "slides.pdf" in {p.name for p in files}


def test_missing_paper_pdf_is_an_error(repo: Path) -> None:
    mod = _load()
    (repo / "paper/main.pdf").unlink()
    with pytest.raises(FileNotFoundError, match="paper"):
        mod.package(repo, repo / "submission")


def test_sample_results_are_refused_unless_allowed(repo: Path) -> None:
    mod = _load()
    (repo / "results/results.json").write_text(json.dumps({"meta": {"sample": True}}))
    with pytest.raises(ValueError, match="synthetic"):
        mod.package(repo, repo / "submission")
    files = mod.package(repo, repo / "submission", allow_sample=True)
    assert "REPORT.md" in {p.name for p in files}


def test_rebuild_replaces_previous_package(repo: Path) -> None:
    mod = _load()
    out = repo / "submission"
    out.mkdir()
    (out / "stale.txt").write_text("old")
    mod.package(repo, out)
    assert not (out / "stale.txt").exists()


def test_sample_report_is_refused_when_results_json_is_missing(repo: Path) -> None:
    mod = _load()
    (repo / "results/results.json").unlink()
    (repo / "results/REPORT.md").write_text("# Project evaluation (sample)\n", encoding="utf-8")
    with pytest.raises(ValueError, match="synthetic"):
        mod.package(repo, repo / "submission")
