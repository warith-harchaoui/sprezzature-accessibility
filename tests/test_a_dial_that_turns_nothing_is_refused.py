"""
An input that changes nothing is refused out loud, on every surface.

Three shapes of one defect, found on 2026-12-10.

1. ``--ignore img-mising-alt`` (one letter short) was accepted and suppressed
   nothing; the API documented the same silence. It reads as a rule that cannot
   be silenced, not as a typo.
2. A directory with no ``*.html`` in it exited 0, "No HTML files found": a CI
   job pointed at the wrong folder passed while linting nothing.
3. A directory of ``.htm`` pages, or of ``INDEX.HTML``, was that empty
   directory: the glob was ``*.html``, case and spelling included.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from lint_a11y import collect_targets, lint_html, main

MISSING_ALT = '<img src="a.png">'


def test_the_library_refuses_an_unknown_rule_id() -> None:
    with pytest.raises(ValueError, match="img-mising-alt"):
        lint_html(MISSING_ALT, {"img-mising-alt"})


def test_the_command_line_refuses_an_unknown_rule_id(tmp_path: Path, capsys) -> None:
    page = tmp_path / "p.html"
    page.write_text(MISSING_ALT)
    with pytest.raises(SystemExit) as stop:
        main(["--ignore", "img-mising-alt", str(page)])
    assert stop.value.code == 2
    assert "img-mising-alt" in capsys.readouterr().err


def test_the_api_refuses_an_unknown_rule_id() -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from sprezzature_accessibility.api import app

    client = TestClient(app)
    for route in ("/v1/lint", "/v1/fix"):
        answer = client.post(route, json={"html": MISSING_ALT, "ignore": ["img-mising-alt"]})
        assert answer.status_code == 422, (route, answer.text)
        assert "img-mising-alt" in answer.text


def test_a_known_rule_id_still_suppresses() -> None:
    """The other half: refusing typos must not refuse the real names."""
    assert "img-missing-alt" in {f.rule for f in lint_html(MISSING_ALT)}
    assert "img-missing-alt" not in {f.rule for f in lint_html(MISSING_ALT, {"img-missing-alt"})}


def test_a_directory_with_no_html_is_a_usage_error(tmp_path: Path, capsys) -> None:
    (tmp_path / "notes.txt").write_text("not a page")
    with pytest.raises(SystemExit) as stop:
        main([str(tmp_path)])
    assert stop.value.code == 2
    assert "no HTML file" in capsys.readouterr().err


@pytest.mark.parametrize("name", ["page.htm", "INDEX.HTML", "doc.xhtml", "a.Html"])
def test_every_spelling_of_an_html_file_is_collected(tmp_path: Path, name: str) -> None:
    (tmp_path / "sub").mkdir()
    page = tmp_path / "sub" / name
    page.write_text(MISSING_ALT)
    (tmp_path / "style.css").write_text("p {}")
    assert collect_targets(tmp_path) == [page]


def test_a_directory_of_htm_pages_is_linted(tmp_path: Path) -> None:
    (tmp_path / "page.htm").write_text(MISSING_ALT)
    assert main([str(tmp_path)]) == 1
