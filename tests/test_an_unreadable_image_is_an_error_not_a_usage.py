"""
test_an_unreadable_image_is_an_error_not_a_usage — no Usage banner for a missing file.

The alt command turned an ``OSError`` (missing file, unreachable URL) into
``click.UsageError``, so a typo in a path printed the Usage banner and the
``--help`` hint as if a flag were wrong. It is a ``click.ClickException``
now: one ``Error:`` line. The exit code stays 2, the one ``main`` documents
for a failure upstream of the model client, since 1 means that client is
missing from the install.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

from sprezzature_accessibility.alt_cli import main


def _exit_code(argv: list[str]) -> int:
    try:
        return main(argv)
    except SystemExit as exc:
        return int(exc.code or 0)


def test_a_missing_image_prints_one_error_line_and_no_usage(tmp_path, capsys):
    missing = tmp_path / "missing.png"
    code = _exit_code(["--lang", "en", "--no-cache", str(missing)])
    err = capsys.readouterr().err
    assert code == 2
    assert "Usage:" not in err
    assert "--help" not in err
    assert "missing.png" in err
