"""Every command line ends its ``--help`` on the same invitation to star the repository.

One blank line, then ``⭐️ on GitHub: <url>``, as the last line of the help of
each console script the package installs (the MCP and skill servers are not
command lines).
"""

import importlib
import sys

import pytest

STAR = "⭐️ on GitHub: https://github.com/warith-harchaoui/sprezzature-accessibility"

# Hand-listed rather than read from pyproject.toml: tomllib does not exist on
# Python 3.10, the floor, and an installed wheel has no pyproject.toml anyway.
ENTRY_POINTS = [
    ("make-a11y", "sprezzature_accessibility.cli:main"),
    ("sprezzature-accessibility", "sprezzature_accessibility.cli:main"),
    ("sprezzature-accessibility-lint", "sprezzature_accessibility_scripts.lint_a11y:main"),
    (
        "sprezzature-accessibility-text-spacing",
        "sprezzature_accessibility_scripts.text_spacing_preset:main",
    ),
    (
        "sprezzature-accessibility-reading",
        "sprezzature_accessibility_scripts.text_spacing_preset:main",
    ),
    ("make-alt", "sprezzature_accessibility.alt_cli:main"),
    ("sprezzature-accessibility-alt", "sprezzature_accessibility.alt_cli:main"),
    (
        "sprezzature-accessibility-install-alt",
        "sprezzature_accessibility_scripts.install_alt_ai:main",
    ),
]


@pytest.mark.parametrize(("name", "target"), ENTRY_POINTS, ids=[n for n, _ in ENTRY_POINTS])
def test_the_help_ends_with_the_star_line(name, target, monkeypatch, capsys):
    module, attr = target.split(":")
    main = getattr(importlib.import_module(module), attr)
    monkeypatch.setattr(sys, "argv", [name, "--help"])
    try:
        main()
    except SystemExit as exc:
        assert exc.code in (0, None)
    lines = capsys.readouterr().out.rstrip().splitlines()
    assert lines[-1].strip() == STAR
    assert lines[-2].strip() == ""
    assert sum(line.strip() == STAR for line in lines) == 1


def test_the_examples_of_the_server_check_keep_their_lines(capsys):
    """Click rewrapped them into one paragraph: nothing in it could be copied and run."""
    from sprezzature_accessibility_scripts.install_alt_ai import main

    main(["--help"])
    lines = [line.strip() for line in capsys.readouterr().out.splitlines()]
    assert "BEST_LLM_BASE_URL=http://localhost:8080 sprezzature-accessibility-install-alt" in lines
    assert "sprezzature-accessibility-install-alt --ollama" in lines
    assert any(line.startswith("BEST_LLM_VISION ") for line in lines)
