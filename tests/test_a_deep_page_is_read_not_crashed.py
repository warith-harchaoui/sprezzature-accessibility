"""
How deep a page nests is the author's choice; the lint has to follow it.

Two defects of one class, both found on 2026-12-10 by feeding the shipped
command a page of unclosed ``<div>`` tags.

1. **Recursion.** :func:`lint_a11y.walk` was a recursive generator and
   ``_words`` a recursive function, one Python frame per level. A page nested
   a thousand deep raised ``RecursionError``: a traceback, no report.
2. **Climbing to the root from every element.** The cascade answered an
   inherited value by walking up to the root, and ``_shown`` did the same for
   visibility, once per element, per property, per breakpoint. With the
   recursion gone a page 2,000 deep took 28 seconds, 5,000 deep a minute.

The second half is measured by counting calls rather than by timing them: a
time threshold measures the machine, a call count measures the code. Doubling
the depth doubles the work of a linear walk and quadruples a quadratic one.
"""

from __future__ import annotations

import sys

import lint_a11y
from lint_a11y import lint_html


def _nested(depth: int, inner: str) -> str:
    """``depth`` unclosed ``<div>`` tags around ``inner``, as authors write them."""
    return '<html lang="en"><body>' + "<div>" * depth + inner


def test_a_page_deeper_than_the_recursion_limit_is_linted() -> None:
    """Three times the interpreter's limit, and the finding inside is still reported."""
    depth = sys.getrecursionlimit() * 3
    page = _nested(depth, '<p class="italic">' + "word " * 40 + '</p><img src="a.png">')
    rules = {f.rule for f in lint_html(page)}
    assert "img-missing-alt" in rules
    assert "body-text-italic-long" in rules


def _calls(monkeypatch, owner: object, name: str, depth: int) -> int:
    """How many times ``owner.name`` runs while linting a page ``depth`` deep."""
    original = getattr(owner, name)
    count = 0

    def counting(*args: object, **kwargs: object) -> object:
        nonlocal count
        count += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(owner, name, counting)
    lint_html(_nested(depth, "<p>" + "word " * 20 + "</p>"))
    monkeypatch.setattr(owner, name, original)
    return count


def test_inherited_values_are_not_climbed_again_from_every_element(monkeypatch) -> None:
    """Twice as deep costs about twice the cascade lookups, not four times."""
    shallow = _calls(monkeypatch, lint_a11y._Cascade, "own", 200)
    deep = _calls(monkeypatch, lint_a11y._Cascade, "own", 400)
    assert deep < 3 * shallow, (shallow, deep)


def test_visibility_is_not_climbed_again_from_every_element(monkeypatch) -> None:
    """The same for ``_shown``: each ancestor's visibility is asked once."""
    shallow = _calls(monkeypatch, lint_a11y, "_visible", 200)
    deep = _calls(monkeypatch, lint_a11y, "_visible", 400)
    assert deep < 3 * shallow, (shallow, deep)
