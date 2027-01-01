"""
``--check-alt`` reviews the alt text that is present, with no model: a file
name, a placeholder, a bare word naming the kind of image, an opening "image
of", pixel dimensions, or the alt of the image beside it. Reported as
``alt-poor``, beside the lint's rules, which it does not add to.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from fill_alt import check_alt, poor_alt  # noqa: E402
from lint_a11y import ALL_RULES, main  # noqa: E402


@pytest.mark.parametrize(
    ("alt", "src", "why"),
    [
        ("hero.jpg", "img/hero.jpg", "file name"),
        ("DSC_0042", "a.jpg", "file name"),
        ("TODO", "a.jpg", "placeholder"),
        ("logo", "a.png", "kind of image"),
        ("Image of a lake at dawn", "a.jpg", "image of"),
        ("Photo de Serre-Ponçon", "a.jpg", "image of"),
        ("Banner 1200x630", "a.jpg", "pixel dimensions"),
    ],
)
def test_an_alt_that_says_nothing_is_named(alt: str, src: str, why: str) -> None:
    assert why in (poor_alt(alt, src) or "")


@pytest.mark.parametrize("alt", ["", "Serre-Ponçon in July, the water low", "Warith HARCHAOUI"])
def test_a_real_description_or_a_decorative_image_passes(alt: str) -> None:
    assert poor_alt(alt, "a.jpg") is None


def test_twin_alts_side_by_side_are_reported_once(tmp_path: Path) -> None:
    page = tmp_path / "p.html"
    page.write_text(
        '<html lang="en"><body><div><img src="a.jpg" alt="A chart of sales">'
        '<img src="b.jpg" alt="A chart of sales"></div></body></html>'
    )
    found = check_alt(page)
    assert [f.rule for f in found] == ["alt-poor"] and "repeats" in found[0].message


def test_the_review_adds_no_rule_and_rides_on_the_lint(tmp_path: Path, capsys) -> None:
    assert "alt-poor" not in ALL_RULES
    page = tmp_path / "p.html"
    page.write_text(
        '<html lang="en"><head><title>t</title></head><body><main><img src="x.png" alt="x.png" width="10" height="10"></main></body></html>'
    )
    assert main([str(page)]) == 0
    assert main([str(page), "--check-alt"]) == 1
    assert "alt-poor" in capsys.readouterr().out
