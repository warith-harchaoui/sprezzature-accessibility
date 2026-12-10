"""``motion-safe:animate-spin`` runs only for visitors who accept motion.

Reported on 2026-12-10 by sprezzature-ui: the lint flagged the opt-in form as
an unguarded animation, so the safest markup had to carry a redundant
``motion-reduce:animate-none`` to pass.
"""

from __future__ import annotations

import pytest
from lint_a11y import lint_html


def _rules(html: str) -> list[str]:
    return [f.rule for f in lint_html(html) if f.rule == "motion-no-reduce-guard"]


@pytest.mark.parametrize(
    "cls",
    [
        "motion-safe:animate-spin",
        "h-4 w-4 motion-safe:animate-ping",
        "md:motion-safe:transition-transform",
        "animate-spin motion-reduce:animate-none",
    ],
)
def test_a_guarded_animation_is_not_flagged(cls: str) -> None:
    assert _rules(f'<html lang="en"><body><div class="{cls}"></div></body></html>') == []


@pytest.mark.parametrize(
    "cls",
    [
        "animate-spin",
        "motion-safe:animate-ping animate-bounce",
        "hover:transition-all",
    ],
)
def test_an_unguarded_animation_is_still_flagged(cls: str) -> None:
    assert _rules(f'<html lang="en"><body><div class="{cls}"></div></body></html>') == [
        "motion-no-reduce-guard"
    ]
