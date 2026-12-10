"""
What a caller types into the reading preset stays inside the selector.

``--attr`` and ``--value`` were pasted into the CSS as given. A value holding
a double quote closed the attribute selector, and the rest became CSS of its
own: ``--value 'x"] {} body {display: none} [a="'`` printed a stylesheet that
hides the whole page. ``*/`` in the value ended the comment that names the
toggle. ``nan`` and ``inf`` are floats, so ``--line-height nan`` printed
``line-height: nan;``, which a browser drops without a word. Found on
2026-12-10; the same builder now answers ``POST /v1/reading-css``, which made
the first one a remote injection as well.

The class is "caller text in generated code", so each test asks for the
property that matters (one rule block per selector list, no stray
declaration) rather than for one escaped string.
"""

from __future__ import annotations

import pytest
from text_spacing_preset import build_preset, main

HOSTILE = 'x"] {} body {display: none} [a="'


def _blocks(css: str) -> int:
    """Rule blocks outside comments: ``{`` that are not inside a CSS string."""
    depth_in_string = False
    count = 0
    i = 0
    while i < len(css):
        ch = css[i]
        if css.startswith("/*", i) and not depth_in_string:
            i = css.index("*/", i + 2) + 2
            continue
        if ch == "\\":
            i += 2
            continue
        if ch == '"':
            depth_in_string = not depth_in_string
        elif ch == "{" and not depth_in_string:
            count += 1
        i += 1
    return count


def test_a_quote_in_the_value_stays_inside_the_selector() -> None:
    plain = build_preset()
    hostile = build_preset(value=HOSTILE)
    assert _blocks(hostile) == _blocks(plain)


def test_a_comment_end_in_the_value_does_not_end_the_comment() -> None:
    css = build_preset(value="a*/b")
    head, _, _ = css.partition("*/")
    assert head.startswith("/*") and "a*/b" not in head
    assert _blocks(css) == _blocks(build_preset())


@pytest.mark.parametrize("attr", ['x"]', "x]{}", "", "1abc", "a b"])
def test_an_attribute_that_is_not_a_name_is_refused(attr: str) -> None:
    with pytest.raises(ValueError):
        build_preset(attr=attr)


@pytest.mark.parametrize("number", [float("nan"), float("inf"), -1.0])
def test_a_spacing_that_is_not_a_length_is_refused(number: float) -> None:
    with pytest.raises(ValueError):
        build_preset(line_height=number)


def test_the_command_line_says_so_with_a_usage_error(capsys) -> None:
    with pytest.raises(SystemExit) as stop:
        main(["--attr", "x]{}"])
    assert stop.value.code == 2
    with pytest.raises(SystemExit) as stop:
        main(["--line-height", "nan"])
    assert stop.value.code == 2


def test_the_api_says_so_with_a_422() -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from sprezzature_accessibility.api import app

    client = TestClient(app)
    assert client.post("/v1/reading-css", json={"attr": "x]{}"}).status_code == 422
    answer = client.post("/v1/reading-css", json={"value": HOSTILE})
    assert answer.status_code == 200
    assert _blocks(answer.json()["css"]) == _blocks(build_preset())
