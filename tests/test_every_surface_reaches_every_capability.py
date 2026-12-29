"""
Each capability of the audit half answers on the library, the command line and
the API (and so on MCP, which republishes the API), under the same names and
defaults.

Before 1.6.1 the mechanical repair and the reading preset were command line
only, the library exported ``lint_file`` but not the ``lint_html`` the API
called, the severity of a rule lived in ``api.py`` so ``--format json`` could
not say which findings a build should fail on, and the command line had no way
to list the rule ids its own ``--ignore`` takes. Found by an audit of the five
surfaces on 2026-12-10.
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest
from lint_a11y import ALL_RULES, main, severity
from text_spacing_preset import _cli as reading_cli

import sprezzature_accessibility as lib

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from sprezzature_accessibility.api import ReadingRequest, app  # noqa: E402

client = TestClient(app)
PAGE = '<html><body><img src="a.png" role="presentation" alt="" width="1" height="1"><img src="b.png" width="1" height="1"></body></html>'


def test_the_library_exports_the_string_entry_points() -> None:
    for name in ("lint_html", "fix_html", "severity", "ALL_RULES", "build_preset"):
        assert name in lib.__all__, name
        assert getattr(lib, name) is not None


def test_the_api_repairs_what_the_command_line_repairs(tmp_path: Path) -> None:
    page = tmp_path / "p.html"
    page.write_text(PAGE)
    assert main(["--fix", str(page)]) == 1
    answer = client.post("/v1/fix", json={"html": PAGE}).json()
    assert answer["html"] == page.read_text()
    assert answer["applied"] == 1
    assert {f["rule"] for f in answer["findings"]} == {"img-missing-alt", "html-missing-lang"}


def test_a_dry_run_over_the_api_changes_nothing() -> None:
    answer = client.post("/v1/fix", json={"html": PAGE, "dry_run": True}).json()
    assert answer["html"] == PAGE
    assert answer["applied"] == 1


def test_the_reading_css_has_the_command_line_defaults() -> None:
    """Every option of the command is a field of the request, with its default."""
    by_name = {
        p.name: p.default for p in reading_cli.params if p.name not in {"out", "version", "help"}
    }
    fields = ReadingRequest.model_fields
    assert set(by_name) == set(fields), (set(by_name) ^ set(fields))
    for name, default in by_name.items():
        assert fields[name].default == default, name
    over_http = client.post("/v1/reading-css", json={}).json()["css"]
    assert over_http == lib.build_preset()


def test_the_command_line_lists_the_rules_the_api_lists(capsys) -> None:
    assert main(["--list-rules"]) == 0
    printed = dict(line.split("\t") for line in capsys.readouterr().out.splitlines())
    served = {r["id"]: r["severity"] for r in client.get("/v1/rules").json()["rules"]}
    assert printed == served
    assert set(printed) == set(ALL_RULES)


def test_the_json_report_carries_the_severity(tmp_path: Path, capsys) -> None:
    page = tmp_path / "p.html"
    page.write_text(PAGE)
    main(["--json", str(page)])
    envelope = json.loads(capsys.readouterr().out)
    assert envelope["ok"] is True and envelope["error"] is None
    rows = envelope["data"]["files"][0]["findings"]
    assert rows and all(r["severity"] == severity(r["rule"]) for r in rows)


def test_fix_html_and_fix_file_take_the_same_arguments() -> None:
    """``ignored`` has a default on both, as on ``lint_html`` and ``lint_file``."""
    for fn in (lib.fix_html, lib.fix_file, lib.lint_html, lib.lint_file):
        assert inspect.signature(fn).parameters["ignored"].default is None, fn.__name__
