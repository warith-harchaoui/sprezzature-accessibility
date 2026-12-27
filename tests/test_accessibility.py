"""Tests for sprezzature-accessibility."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

# scripts/ uses sys.path insertions at import time (see lint_a11y.py); mirror
# that here so the direct-import tests below can reach lint_a11y and its
# lint_file/fix_file entry points without going through a subprocess.
SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))


def test_import() -> None:
    """The package imports without error."""
    import sprezzature_accessibility  # noqa: F401


def test_lint_a11y_help() -> None:
    """lint_a11y --help exits 0."""
    result = subprocess.run(
        [sys.executable, "scripts/lint_a11y.py", "--help"],
        capture_output=True,
        text=True,
        cwd=Path(__file__).resolve().parent.parent,
    )
    assert result.returncode == 0
    assert "lint" in result.stdout.lower() or "a11y" in result.stdout.lower()


def test_lint_a11y_clean_html() -> None:
    """A well-formed HTML file produces 0 findings."""
    html = textwrap.dedent("""\
        <!DOCTYPE html>
        <html lang="en">
        <head><meta charset="utf-8"><title>Test</title></head>
        <body>
          <img src="chart.png" alt="Monthly revenue bar chart" width="800" height="450">
          <a href="/about">About us</a>
          <button aria-label="Close dialog">X</button>
          <label for="email">Email</label>
          <input id="email" type="email" autocomplete="email">
          <h1>Title</h1>
          <h2>Section</h2>
        </body>
        </html>
    """)
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", delete=False) as f:
        f.write(html)
        tmp = Path(f.name)
    try:
        result = subprocess.run(
            [sys.executable, "scripts/lint_a11y.py", str(tmp)],
            capture_output=True,
            text=True,
            cwd=Path(__file__).resolve().parent.parent,
        )
        assert result.returncode == 0, result.stdout
    finally:
        tmp.unlink(missing_ok=True)


def test_lint_a11y_catches_missing_alt() -> None:
    """An img without alt attribute produces a finding and exit code 1."""
    html = textwrap.dedent("""\
        <!DOCTYPE html>
        <html lang="en">
        <body>
          <img src="photo.jpg">
        </body>
        </html>
    """)
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", delete=False) as f:
        f.write(html)
        tmp = Path(f.name)
    try:
        result = subprocess.run(
            [sys.executable, "scripts/lint_a11y.py", str(tmp)],
            capture_output=True,
            text=True,
            cwd=Path(__file__).resolve().parent.parent,
        )
        assert result.returncode == 1
        assert "img-missing-alt" in result.stdout
    finally:
        tmp.unlink(missing_ok=True)


def _findings_for(html: str) -> list:
    """Write ``html`` to a temp file and return lint_a11y's findings for it.

    Goes through the real :func:`lint_file` entry point (not a reimplemented
    rule loop) so these tests exercise the same code path the CLI uses.
    """
    from lint_a11y import lint_file

    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", delete=False) as f:
        f.write(html)
        tmp = Path(f.name)
    try:
        return lint_file(tmp, ignored=set())
    finally:
        tmp.unlink(missing_ok=True)


def test_check_button_empty() -> None:
    """A <button> with no text and no aria-label triggers button-empty."""
    findings = _findings_for('<button></button>')
    assert any(f.rule == "button-empty" for f in findings)


def test_check_button_with_icon_is_clean() -> None:
    """A <button> whose only content is an <svg> is not flagged."""
    findings = _findings_for('<button><svg></svg></button>')
    assert not any(f.rule == "button-empty" for f in findings)


def test_check_heading_skip() -> None:
    """<h2> directly followed by <h4> is a downward skip."""
    findings = _findings_for("<h1>Title</h1><h2>Section</h2><h4>Sub-sub</h4>")
    assert any(f.rule == "heading-skip" for f in findings)


def test_check_color_only_state() -> None:
    """A red/green Tailwind token with no text or icon is color-only-state."""
    findings = _findings_for('<span class="text-red-500"></span>')
    assert any(f.rule == "color-only-state" for f in findings)


def test_check_color_only_state_with_label_is_clean() -> None:
    """The same token with a text label is not flagged."""
    findings = _findings_for('<span class="text-red-500">Failed</span>')
    assert not any(f.rule == "color-only-state" for f in findings)


def test_check_motion_reduce_guard() -> None:
    """animate-spin without a motion-reduce: peer triggers the guard rule."""
    findings = _findings_for('<div class="animate-spin"></div>')
    assert any(f.rule == "motion-no-reduce-guard" for f in findings)


def test_check_body_text_tracking_tight() -> None:
    """tracking-tight on a <p> (running text) triggers the rule."""
    findings = _findings_for('<p class="tracking-tight">Some paragraph text.</p>')
    assert any(f.rule == "body-text-tracking-tight" for f in findings)


def test_check_body_text_tracking_tighter_on_li() -> None:
    """tracking-tighter on an <li> (also running text) triggers the rule."""
    findings = _findings_for('<li class="tracking-tighter">List item text.</li>')
    assert any(f.rule == "body-text-tracking-tight" for f in findings)


def test_check_body_text_tracking_tight_on_heading_is_clean() -> None:
    """The same utility on a heading (one glance, not running text) is not flagged."""
    findings = _findings_for('<h1 class="tracking-tight">Page title</h1>')
    assert not any(f.rule == "body-text-tracking-tight" for f in findings)


def test_check_body_text_tracking_wide_is_clean() -> None:
    """tracking-wide (positive letter-spacing) is never flagged."""
    findings = _findings_for('<p class="tracking-wide">Some paragraph text.</p>')
    assert not any(f.rule == "body-text-tracking-tight" for f in findings)


def test_fix_tabindex_positive() -> None:
    """--fix demotes a positive tabindex to 0, in place, idempotently."""
    from lint_a11y import fix_file

    html = '<html lang="en"><body><div tabindex="3"></div></body></html>\n'
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", delete=False) as f:
        f.write(html)
        tmp = Path(f.name)
    try:
        applied, skipped, remaining = fix_file(tmp, ignored=set())
        assert applied >= 1
        fixed = tmp.read_text(encoding="utf-8")
        assert 'tabindex="0"' in fixed
        assert 'tabindex="3"' not in fixed
        # Re-running against the now-fixed file must be a no-op.
        applied_again, _, _ = fix_file(tmp, ignored=set())
        assert applied_again == 0
    finally:
        tmp.unlink(missing_ok=True)


def test_fix_motion_reduce_guard() -> None:
    """--fix appends a motion-reduce: peer to an animated element's classes."""
    from lint_a11y import fix_file

    html = '<html lang="en"><body><div class="animate-spin"></div></body></html>\n'
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", delete=False) as f:
        f.write(html)
        tmp = Path(f.name)
    try:
        applied, _, _ = fix_file(tmp, ignored=set())
        assert applied >= 1
        fixed = tmp.read_text(encoding="utf-8")
        assert "motion-reduce:" in fixed
    finally:
        tmp.unlink(missing_ok=True)


def test_fix_html_missing_lang() -> None:
    """--fix detects the document's language from its own body text and
    injects it into <html>, in place, idempotently."""
    from lint_a11y import fix_file

    # Enough real English prose (>= 20 non-whitespace chars) for langdetect
    # to have signal. No lang attribute on <html> to start.
    html = textwrap.dedent("""\
        <!DOCTYPE html>
        <html>
        <head><meta charset="utf-8"><title>Welcome</title></head>
        <body>
          <h1>Welcome to our website</h1>
          <p>This page explains how our product helps small teams ship
          software faster, with fewer meetings and clearer priorities.</p>
        </body>
        </html>
    """)
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", delete=False) as f:
        f.write(html)
        tmp = Path(f.name)
    try:
        applied, skipped, remaining = fix_file(tmp, ignored=set())
        assert applied >= 1
        fixed = tmp.read_text(encoding="utf-8")
        assert 'lang="en"' in fixed
        assert not any(f.rule == "html-missing-lang" for f in remaining)
        # Re-running against the now-fixed file must be a no-op.
        applied_again, _, _ = fix_file(tmp, ignored=set())
        assert applied_again == 0
    finally:
        tmp.unlink(missing_ok=True)


def test_fix_html_missing_lang_undetectable_is_left_alone() -> None:
    """When the body has too little text to detect a language, the fixer
    does not inject a default — it leaves the finding unfixed."""
    from lint_a11y import fix_file

    html = "<html><body><p>Hi</p></body></html>\n"
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", delete=False) as f:
        f.write(html)
        tmp = Path(f.name)
    try:
        applied, skipped, remaining = fix_file(tmp, ignored=set())
        # The fixer is registered for this rule but declines to guess: with
        # too little text to detect a language, it leaves the line alone
        # rather than applying a fix (0 applied), and the finding survives
        # into the residual list rather than being silently dropped.
        assert applied == 0
        fixed = tmp.read_text(encoding="utf-8")
        assert "lang=" not in fixed.split(">")[0] + ">"
        assert any(f.rule == "html-missing-lang" for f in remaining)
    finally:
        tmp.unlink(missing_ok=True)


def test_fix_img_redundant_aria_role_presentation() -> None:
    """--fix strips a redundant role="presentation" from a decorative
    <img alt=""> and preserves everything else on the line."""
    from lint_a11y import fix_file

    html = (
        '<html lang="en"><body>'
        '<img src="deco.png" alt="" role="presentation">'
        "</body></html>\n"
    )
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", delete=False) as f:
        f.write(html)
        tmp = Path(f.name)
    try:
        applied, skipped, remaining = fix_file(tmp, ignored=set())
        assert applied >= 1
        fixed = tmp.read_text(encoding="utf-8")
        assert 'role="presentation"' not in fixed
        assert 'src="deco.png"' in fixed
        assert 'alt=""' in fixed
        assert not any(f.rule == "img-redundant-aria" for f in remaining)
        applied_again, _, _ = fix_file(tmp, ignored=set())
        assert applied_again == 0
    finally:
        tmp.unlink(missing_ok=True)


def test_fix_img_redundant_aria_aria_hidden() -> None:
    """--fix strips a redundant aria-hidden="true" from a decorative
    <img alt="">."""
    from lint_a11y import fix_file

    html = (
        '<html lang="en"><body>'
        '<img src="deco.png" alt="" aria-hidden="true">'
        "</body></html>\n"
    )
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", delete=False) as f:
        f.write(html)
        tmp = Path(f.name)
    try:
        applied, _, remaining = fix_file(tmp, ignored=set())
        assert applied >= 1
        fixed = tmp.read_text(encoding="utf-8")
        assert 'aria-hidden="true"' not in fixed
        assert 'src="deco.png"' in fixed
        assert not any(f.rule == "img-redundant-aria" for f in remaining)
    finally:
        tmp.unlink(missing_ok=True)


def test_fix_aria_hidden_interactive() -> None:
    """--fix strips aria-hidden="true" from an interactive element,
    keeping its accessible text intact so it is reachable and announced
    again by assistive technology."""
    from lint_a11y import fix_file

    html = (
        '<html lang="en"><body>'
        '<button aria-hidden="true" class="btn">Submit</button>'
        "</body></html>\n"
    )
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", delete=False) as f:
        f.write(html)
        tmp = Path(f.name)
    try:
        applied, _, remaining = fix_file(tmp, ignored=set())
        assert applied >= 1
        fixed = tmp.read_text(encoding="utf-8")
        assert 'aria-hidden="true"' not in fixed
        assert 'class="btn"' in fixed
        assert ">Submit<" in fixed
        assert not any(f.rule == "aria-hidden-interactive" for f in remaining)
        applied_again, _, _ = fix_file(tmp, ignored=set())
        assert applied_again == 0
    finally:
        tmp.unlink(missing_ok=True)


def test_fix_body_text_tracking_tight() -> None:
    """--fix strips tracking-tight from a paragraph's class list, keeping
    the rest of its classes intact."""
    from lint_a11y import fix_file

    html = (
        '<html lang="en"><body>'
        '<p class="mt-2 tracking-tight text-lg">Some paragraph text.</p>'
        "</body></html>\n"
    )
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", delete=False) as f:
        f.write(html)
        tmp = Path(f.name)
    try:
        applied, _, remaining = fix_file(tmp, ignored=set())
        assert applied >= 1
        fixed = tmp.read_text(encoding="utf-8")
        assert "tracking-tight" not in fixed
        assert "mt-2" in fixed
        assert "text-lg" in fixed
        assert not any(f.rule == "body-text-tracking-tight" for f in remaining)
        applied_again, _, _ = fix_file(tmp, ignored=set())
        assert applied_again == 0
    finally:
        tmp.unlink(missing_ok=True)


def test_text_spacing_preset_default_values() -> None:
    """build_css() emits the four WCAG 1.4.12 minimums by default."""
    from text_spacing_preset import build_css

    css = build_css()
    assert "line-height: 1.5;" in css
    assert "letter-spacing: 0.12em;" in css
    assert "word-spacing: 0.16em;" in css
    assert "margin-bottom: 2.0em;" in css
    assert '[data-text-spacing="comfortable"] p' in css


def test_text_spacing_preset_covers_lint_rule_tags() -> None:
    """Every tag the body-text-tracking-tight rule audits gets a selector."""
    from lint_a11y import BODY_TEXT_TAGS
    from text_spacing_preset import build_css

    css = build_css()
    for tag in BODY_TEXT_TAGS:
        assert f'[data-text-spacing="comfortable"] {tag}' in css


def test_text_spacing_preset_custom_attr_and_values() -> None:
    """Custom attribute/value/spacing numbers flow through to the output."""
    from text_spacing_preset import build_css

    css = build_css(
        attr="data-reading-mode",
        value="on",
        line_height=1.8,
        letter_spacing_em=0.2,
        word_spacing_em=0.3,
        paragraph_spacing_em=2.5,
    )
    assert '[data-reading-mode="on"] p' in css
    assert '[data-text-spacing' not in css
    assert "line-height: 1.8;" in css
    assert "letter-spacing: 0.2em;" in css
    assert "word-spacing: 0.3em;" in css
    assert "margin-bottom: 2.5em;" in css


def test_text_spacing_preset_help() -> None:
    """--help exits 0 on the make-side CLI."""
    result = subprocess.run(
        [sys.executable, "scripts/text_spacing_preset.py", "--help"],
        capture_output=True,
        text=True,
        cwd=Path(__file__).resolve().parent.parent,
    )
    assert result.returncode == 0
    assert "text-spacing" in result.stdout.lower() or "spacing" in result.stdout.lower()


def test_text_spacing_preset_out_file(tmp_path: Path) -> None:
    """--out writes the CSS to a file instead of stdout."""
    out = tmp_path / "reading-mode.css"
    result = subprocess.run(
        [sys.executable, "scripts/text_spacing_preset.py", "--out", str(out)],
        capture_output=True,
        text=True,
        cwd=Path(__file__).resolve().parent.parent,
    )
    assert result.returncode == 0
    assert out.exists()
    assert "letter-spacing: 0.12em;" in out.read_text(encoding="utf-8")


# ── WCAG 1.2 — time-based media ───────────────────────────────────────────


def _findings(html: str) -> set[str]:
    """Rule ids reported for `html`, through the real linter entry point."""
    from lint_a11y import lint_file

    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(html, encoding="utf-8")
        return {f.rule for f in lint_file(page, set())}


def test_video_without_captions_is_reported() -> None:
    """A <video> with audio and no caption track fails WCAG 1.2.2."""
    rules = _findings('<html lang="en"><body><video src="t.mp4" controls></video></body></html>')
    assert "video-missing-captions" in rules


def test_video_with_captions_is_clean() -> None:
    """Declaring a caption track clears the rule."""
    rules = _findings(
        '<html lang="en"><body><video src="t.mp4" controls>'
        '<track kind="captions" src="c.vtt" srclang="en"></video></body></html>'
    )
    assert "video-missing-captions" not in rules
    assert "track-missing-srclang" not in rules


def test_muted_decorative_video_is_exempt() -> None:
    """A silent background video needs no captions: there is no audio to caption."""
    rules = _findings(
        '<html lang="en"><body><video src="hero.mp4" muted autoplay loop></video></body></html>'
    )
    assert "video-missing-captions" not in rules
    assert "media-missing-controls" not in rules
    assert "media-autoplay-sound" not in rules


def test_autoplay_with_sound_is_reported() -> None:
    """Unmuted autoplay masks a screen reader — WCAG 1.4.2."""
    rules = _findings('<html lang="en"><body><audio src="a.mp3" autoplay controls></audio></body></html>')
    assert "media-autoplay-sound" in rules


def test_track_without_srclang_is_reported() -> None:
    """Captions in an unnamed language cannot be selected by assistive tech."""
    rules = _findings(
        '<html lang="en"><body><video src="t.mp4" controls>'
        '<track kind="captions" src="c.vtt"></video></body></html>'
    )
    assert "track-missing-srclang" in rules


def test_audio_without_transcript_is_reported() -> None:
    """Prerecorded audio needs a text alternative — WCAG 1.2.1."""
    rules = _findings('<html lang="en"><body><audio src="p.mp3" controls></audio></body></html>')
    assert "audio-missing-transcript" in rules


def test_aria_hidden_on_a_duplicate_link_is_not_a_finding() -> None:
    """`aria-hidden="true"` plus `tabindex="-1"` is the correct pattern.

    A card that links twice to the same article — once from the thumbnail,
    once from the title — hides the second copy from assistive technology and
    takes it out of the tab order at the same time. Both halves are needed and
    both are present; the rule fired on the first and never looked at the
    second.

    It cost seventeen false findings on one blog index, every one correct, and
    `--fix` strips `aria-hidden` — so the automatic repair would have made a
    screen reader announce every article on that page twice. A linter whose
    fixer damages correct markup is worse than a missing rule.
    """
    from lint_a11y import lint_html

    correct = (
        '<html lang="en"><body><div>'
        '<a href="/post">A post</a>'
        '<a class="thumb" href="/post" tabindex="-1" aria-hidden="true">'
        '<img src="t.png" alt=""></a>'
        "</div></body></html>"
    )
    assert not [
        f for f in lint_html(correct) if f.rule == "aria-hidden-interactive"
    ], "the documented duplicate-link pattern must not be flagged"


def test_aria_hidden_on_a_reachable_control_is_still_a_finding() -> None:
    """The narrowing must not silence the real defect it was written for."""
    from lint_a11y import lint_html

    for broken in (
        '<button aria-hidden="true">Submit</button>',
        '<a href="/x" aria-hidden="true">Go</a>',
        '<input type="text" aria-label="q" aria-hidden="true">',
    ):
        page = f'<html lang="en"><body>{broken}</body></html>'
        assert [
            f for f in lint_html(page) if f.rule == "aria-hidden-interactive"
        ], f"still focusable and still hidden, and not flagged: {broken}"


def test_the_ways_out_of_the_tab_order_are_each_honoured() -> None:
    """`disabled`, `inert` and an href-less `<a>` all remove focusability."""
    from lint_a11y import lint_html

    for exempt in (
        '<button disabled aria-hidden="true">Submit</button>',
        '<button inert aria-hidden="true">Submit</button>',
        '<a aria-hidden="true">not a link</a>',
    ):
        page = f'<html lang="en"><body>{exempt}</body></html>'
        assert not [
            f for f in lint_html(page) if f.rule == "aria-hidden-interactive"
        ], f"not reachable, so not a finding: {exempt}"
