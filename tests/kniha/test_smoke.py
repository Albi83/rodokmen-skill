"""Offline smoke test: the optional book generator must render a demo HTML book.

Does not download maps, open a browser, create PDF or access real family data.
"""
import subprocess
import sys
from pathlib import Path


SKILL = Path(__file__).resolve().parents[2] / "skills" / "rodokmen"


def _run(*args, cwd=None):
    return subprocess.run(
        [sys.executable, "-I", "-X", "utf8", *map(str, args)],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=45,
    )


def test_demo_book_html_builds_without_network_or_pdf(tmp_path):
    project = tmp_path / "sample"
    create = _run(SKILL / "tools" / "novy_projekt.py", project, "--ukazka")
    assert create.returncode == 0, create.stdout + create.stderr

    book = project / "tools" / "kniha.py"
    setup = _run(book, "init", cwd=project)
    assert setup.returncode == 0, setup.stdout + setup.stderr
    assert (project / "kniha" / "varianty.json").exists()

    render = _run(book, "hlavni", "--bez-pdf", cwd=project)
    assert render.returncode == 0, render.stdout + render.stderr
    html_file = project / "kniha" / "vystup" / "hlavni" / "kniha.html"
    assert html_file.is_file()
    html = html_file.read_text(encoding="utf-8")
    assert "<!DOCTYPE html" in html or "<html" in html
    assert "QQc-1QQ" in html and "QQc-4QQ" in html
    assert not list((project / "kniha" / "vystup").rglob("*.pdf"))
