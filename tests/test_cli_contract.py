"""
The command-line contract of lot 7 (2026-12-28), held by every command here.

stdout carries the result alone; JSON is one envelope ``{ok, data, error}``
asked for with ``--json``; a failure from outside the code is one line on
stderr; Ctrl-C exits 130; a bug keeps its traceback. The lint is a yes/no
check that gates CI, so it answers as grep does: 0 clean, 1 faults found,
2 when it could not run.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import click
import lint_a11y
import pytest
import text_spacing_preset
from os_helper import envelope as _envelope

from sprezzature_accessibility.cli import main as front_door

REPO = Path(__file__).resolve().parents[1]
CLEAN = '<html lang="en"><head><title>t</title></head><body><main><p>Hi.</p></main></body></html>'
FAULTY = '<html><body><img src="b.png" width="1" height="1"></body></html>'


def _page(tmp_path: Path, html: str) -> Path:
    page = tmp_path / "p.html"
    page.write_text(html, encoding="utf-8")
    return page


def test_a_clean_page_prints_a_successful_envelope(tmp_path, capsys) -> None:
    assert lint_a11y.main(["--json", str(_page(tmp_path, CLEAN))]) == 0
    envelope = json.loads(capsys.readouterr().out)
    assert envelope == {"ok": True, "data": {"findings_total": 0, "files": []}, "error": None}


def test_faults_found_stay_ok_and_exit_one(tmp_path, capsys) -> None:
    """``ok`` says the lint ran; the answer "no" is in data and in the exit code."""
    assert lint_a11y.main(["--json", str(_page(tmp_path, FAULTY))]) == 1
    envelope = json.loads(capsys.readouterr().out)
    assert envelope["ok"] is True and envelope["error"] is None
    assert envelope["data"]["findings_total"] >= 1


def test_an_unreadable_file_is_a_failed_envelope_and_one_line(
    tmp_path, capsys, monkeypatch
) -> None:
    def unreadable(path: Path, ignored: set[str]) -> list:
        raise OSError(f"cannot read {path}")

    monkeypatch.setattr(lint_a11y, "lint_file", unreadable)
    assert lint_a11y.main(["--json", str(_page(tmp_path, CLEAN))]) == 2
    out, err = capsys.readouterr()
    envelope = json.loads(out)
    assert envelope["ok"] is False and envelope["data"] is None
    assert envelope["error"]["type"] == "OSError"
    assert err.strip().splitlines() == [f"Error: OSError: cannot read {tmp_path / 'p.html'}"]


@pytest.mark.parametrize("code", [1, 2])
def test_a_drafter_that_stops_is_a_failed_envelope_and_exit_two(
    tmp_path, capsys, monkeypatch, code
) -> None:
    """The drafter explains itself on stderr and exits: 2 with no server, 1 with no client.

    ``--json`` then printed nothing at all, and exit 1 is the lint's "faults found".
    """
    import fill_alt

    def no_model(*_args: object, **_kwargs: object) -> tuple[list, list]:
        raise SystemExit(code)

    monkeypatch.setattr(fill_alt, "fill_missing_alt", no_model)
    assert lint_a11y.main(["--json", "--fix-alt", str(_page(tmp_path, FAULTY))]) == 2
    envelope = json.loads(capsys.readouterr().out)
    assert envelope["ok"] is False and envelope["data"] is None
    assert "no alt text drafted" in envelope["error"]["message"]


@pytest.mark.parametrize("flags", [[], ["--fix"], ["--json"]])
@pytest.mark.parametrize(
    "content",
    [b"\xff\xd8\xff\xe0\x00\x10JFIF\x00", FAULTY.encode("utf-16-le")],
    ids=["a JPEG", "UTF-16 with no mark"],
)
def test_a_file_that_is_not_text_is_not_a_clean_page(tmp_path, capsys, content, flags) -> None:
    """Nothing parsed, so the lint said ``0 findings`` and exited 0."""
    page = tmp_path / "p.html"
    page.write_bytes(content)
    assert lint_a11y.main([*flags, str(page)]) == 2
    out, err = capsys.readouterr()
    assert err.startswith("Error: ValueError: ") and "not a text page" in err
    assert page.read_bytes() == content
    assert ("--json" in flags) == bool(out)


def test_an_unwritable_output_is_one_line_and_exit_one(tmp_path, capsys) -> None:
    target = tmp_path / "missing-dir" / "reading.css"
    assert text_spacing_preset.main(["--out", str(target)]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert len(err.strip().splitlines()) == 1 and err.startswith("Error: ")


def test_the_fix_pass_keeps_its_progress_off_stdout(tmp_path, capsys) -> None:
    lint_a11y.main(["--fix", "--json", str(_page(tmp_path, FAULTY))])
    out, err = capsys.readouterr()
    assert json.loads(out)["ok"] is True
    assert "fix(es)" in err and "fix(es)" not in out


def test_ctrl_c_exits_130(tmp_path, capsys, monkeypatch) -> None:
    def interrupted(path: Path, ignored: set[str]) -> list:
        raise KeyboardInterrupt

    monkeypatch.setattr(lint_a11y, "lint_file", interrupted)
    assert lint_a11y.main(["--json", str(_page(tmp_path, CLEAN))]) == _envelope.INTERRUPTED
    assert json.loads(capsys.readouterr().out)["error"]["type"] == "KeyboardInterrupt"


def test_a_bug_keeps_its_traceback(tmp_path, monkeypatch) -> None:
    def buggy(path: Path, ignored: set[str]) -> list:
        raise ZeroDivisionError("a bug")

    monkeypatch.setattr(lint_a11y, "lint_file", buggy)
    with pytest.raises(ZeroDivisionError):
        lint_a11y.main([str(_page(tmp_path, CLEAN))])


def test_format_json_is_refused_with_the_flag_that_replaced_it(tmp_path, capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        lint_a11y.main(["--format", "json", str(_page(tmp_path, CLEAN))])
    assert exc.value.code == 2
    assert "--json" in capsys.readouterr().err


def test_the_front_door_uses_the_envelope_group() -> None:
    assert isinstance(front_door, _envelope.Group)


def _choices(command: click.Command) -> list[tuple[str, list[str]]]:
    found = [
        (f"{command.name} {p.name}", [str(c) for c in p.type.choices])
        for p in command.params
        if isinstance(p.type, click.Choice)
    ]
    for sub in getattr(command, "commands", {}).values():
        found.extend(_choices(sub))
    return found


def test_no_command_offers_json_as_a_format_choice() -> None:
    """At run time over the commands, and in the source for those built lazily."""
    commands = [front_door, lint_a11y._build_cli(), text_spacing_preset._cli]
    offending = [
        name for command in commands for name, values in _choices(command) if "json" in values
    ]
    pattern = re.compile(r"Choice\(\s*\[[^\]]*[\"']json[\"']", re.S)
    sources = [*REPO.glob("sprezzature_accessibility/**/*.py"), *REPO.glob("scripts/*.py")]
    offending += [str(p) for p in sources if pattern.search(p.read_text(encoding="utf-8"))]
    assert offending == []


def test_the_envelope_comes_from_os_helper_and_stays_light() -> None:
    """No copy of the envelope is left, and the CLI imports pull neither requests nor yaml."""
    assert not (REPO / "sprezzature_accessibility" / "_envelope.py").exists()
    probe = (
        "import sys\n"
        "import sprezzature_accessibility.cli, sprezzature_accessibility._contract\n"
        "heavy = sorted(m for m in sys.modules if m.split('.')[0] in ('requests', 'yaml'))\n"
        "print('os_helper.envelope' in sys.modules, heavy)\n"
    )
    done = subprocess.run(
        [sys.executable, "-c", probe], cwd=REPO, capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.strip() == "True []"
