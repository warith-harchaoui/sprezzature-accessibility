"""
test_a_tailwind_suffix_in_any_digits_is_read — a non-ASCII digit never crashes the lint.

``"²".isdigit()`` is true and ``int("²")`` raises ``ValueError``, so a class
such as ``leading-²`` or ``w-²`` crashed the whole lint. Tailwind reads only
ASCII digits in a spacing suffix; the lint now does the same, and ignores
anything else as Tailwind ignores it.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

import pytest
from sprezzature_accessibility_scripts.lint_a11y import lint_html

PROSE = (
    "Reading a long paragraph is a different task from reading a short label, "
    "and the evidence behind these rules is about that task alone."
)


@pytest.mark.parametrize("cls", ["leading-²", "w-²", "text-sm/²", "leading-٣", "text-sm/٣"])
def test_a_class_with_a_non_ascii_digit_is_linted_not_crashed(cls: str) -> None:
    page = f'<html lang="en"><body><p class="{cls}">{PROSE}</p></body></html>'
    rules = [f.rule for f in lint_html(page)]
    assert "body-text-leading-tight" not in rules


def test_an_ascii_spacing_suffix_is_still_read() -> None:
    page = f'<html lang="en"><body><p class="text-base leading-4">{PROSE}</p></body></html>'
    assert "body-text-leading-tight" in [f.rule for f in lint_html(page)]
