#!/usr/bin/env python3
"""
lint_a11y
=========

Accessibility linter for HTML emitted by (or for) the ``sprezzature``
skill. "Accessible" here means concretely: can someone using a screen
reader, a keyboard alone (no mouse), or a browser's reduced-motion
setting still use the page, and can someone with dyslexia read it
without losing their line? The forty-four rules below each check for
one source-level defect that breaks that experience, for example an
``<img>`` with no ``alt`` text, which is as invisible to a screen
reader as if the image were missing from the page entirely.

The linter is **static**: it never opens a browser, never builds a DOM
(the tree of elements a browser assembles while rendering a page,
which is what a screen reader actually reads from), never runs
JavaScript. It only reads the HTML text, so it drops straight into a
code-emit pipeline or a pre-commit hook with no Chromium to install.

The forty-four rules cover the violations that account for the bulk of
real-world WCAG (Web Content Accessibility Guidelines, the W3C
standard that defines what "accessible" means for the web) and
WAI-ARIA (Web Accessibility Initiative, Accessible Rich Internet
Applications, the attribute vocabulary like ``role`` and
``aria-label`` that lets custom widgets describe themselves to a
screen reader) failures. Every one of them is decidable from the HTML
source alone; none needs the runtime DOM.

Rule catalogue
--------------
========================  =====================================================
``img-missing-alt``         ``<img>`` with no ``alt`` attribute. Empty
                            ``alt=""`` is correct for decorative images;
                            *omitting* the attribute is not.
``img-redundant-aria``      ``alt=""`` plus ``role="presentation"`` or
                            ``aria-hidden="true"``: redundant.
``a-missing-href``          ``<a>`` without ``href`` (use ``<button>``).
``a-empty``                 ``<a>`` with no text and no accessible name.
``button-empty``            ``<button>`` with no text, no ``aria-label`` or
                            ``aria-labelledby``, and no ``<svg>`` / ``<img>``.
``div-onclick``             ``<div>`` / ``<span>`` with ``onclick`` but no
                            ``role="button"`` and ``tabindex``.
``input-missing-label``     ``<input>`` not wrapped in a ``<label>``, not
                            referenced by a ``<label for=>``, and with neither
                            ``aria-label`` nor ``aria-labelledby``.
``dialog-missing-close``    ``<dialog>`` without a close affordance
                            (``<button>``, ``value="cancel"``, ``[autofocus]``).
``html-missing-lang``       ``<html>`` without ``lang``.
``tabindex-positive``       ``tabindex`` ≥ 1.
``aria-hidden-interactive`` ``aria-hidden="true"`` on a button / link / input that
                            is **still focusable**. Paired with ``tabindex="-1"``,
                            ``disabled`` or ``inert`` it is the correct way to hide
                            a duplicate control, and is not flagged.
``heading-skip``            Headings out of order (e.g. ``<h2>`` → ``<h4>``).
``color-only-state``        Tailwind ``*-red-*`` / ``*-green-*`` on a span
                            with no icon, label, or text sibling. Catches the
                            "red is bad / green is good" anti-pattern.
``motion-no-reduce-guard``  ``animate-{spin,ping,pulse,bounce}``,
                            ``transition-transform`` or ``transition-all``
                            without a ``motion-reduce:`` peer.
``body-text-tracking-tight`` Tailwind ``tracking-tight`` / ``tracking-tighter``
                            (negative letter-spacing) on a body-text element
                            (``p``, ``li``, ``dd``, ``blockquote``, ``td``,
                            ``figcaption``). Reduced letter-spacing is exactly
                            the anti-pattern a 2012 Zorzi et al. study found
                            slows reading for dyslexic readers; the same
                            tokens on a heading or nav label are unflagged.
``video-missing-captions``  ``<video>`` with no ``<track kind="captions">`` or
                            ``kind="subtitles"`` (WCAG 1.2.2). A ``muted``
                            video without ``controls`` is decorative, exempt.
``audio-missing-transcript`` ``<audio>`` with no track and no accessible name
                            pointing at a transcript (WCAG 1.2.1).
``track-missing-srclang``   ``<track>`` without ``srclang``.
``media-missing-controls``  ``<video>`` / ``<audio>`` without ``controls``
                            (WCAG 2.1.1). Decorative video exempt.
``media-autoplay-sound``    ``autoplay`` without ``muted`` (WCAG 1.4.2).
``body-text-justified``     Justified running text (WCAG 1.4.8, F88; BDA).
``body-text-centered-long`` A centred paragraph of 30 words or more (BDA).
``body-text-italic-long``   15 words or more in italic (BDA; Rello &
                            Baeza-Yates 2013).
``body-text-all-caps-long`` 15 words or more in capitals, transformed or typed.
``body-text-leading-tight`` Line height under 1.5 on running text (WCAG 1.4.8).
``body-text-line-too-long`` Lines over 80 characters (WCAG 1.4.8).
``text-underline-not-link`` Underlined text that is not a link (BDA).
========================  =====================================================

The other seventeen come from the Vercel Web Interface Guidelines; they are in
``references/lint-rules.md`` with the rest. ``--list-rules`` prints every id.

Output
------
Plain-text report by default; use ``--json`` for one JSON envelope ``{ok, data, error}``.
Exit code ``1`` on any finding (unless ``--ignore`` covers it), ``2`` on a
usage error such as a path that does not exist, ``0`` otherwise. The script can be pointed at a single file or a directory.

Usage
-----
::

    # Lint a single page
    python lint_a11y.py public/index.html

    # Lint a tree
    python lint_a11y.py public/

    # JSON output for CI
    python lint_a11y.py --json public/index.html

    # Suppress two rules
    python lint_a11y.py --ignore heading-skip,motion-no-reduce-guard public/

Notes
-----
* Python 3.10+, the standard library plus click (``html.parser``, ``pathlib``,
  and click for the command line).
* The parser is forgiving: it walks documents that contain mixed-case
  tags, missing closures, and inline scripts without raising.
* This linter is a *first pass*, not a replacement for ``axe-core`` or
  manual screen-reader testing. It catches the violations easiest to fix.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

import re
import sys
from pathlib import Path as _PathHelper

# Shared click helpers: prog name, -h/--help, -V/--version, argparse exit codes.
sys.path.insert(0, str(_PathHelper(__file__).resolve().parent))
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from _lang import detect_text_language, extract_body_text  # noqa: E402

# ── Data structures ────────────────────────────────────────────────────────

@dataclass
class Element:
    """
    Minimal representation of one HTML element captured during parsing.

    Attributes
    ----------
    tag : str
        Lower-cased tag name (``"img"``, ``"button"``, …).
    attrs : dict
        Attribute map. Boolean attributes resolve to the empty string.
    line : int
        1-based source line of the element's opening tag.
    text : str
        Concatenated text content of the element (children stripped).
    children : list of Element
        Direct element children, in source order.
    parts : list of str or Element
        Text chunks and children interleaved in source order, so the words of
        ``<li><a>title</a>, date</li>`` read "title , date", not "date title".
    parent : Element or None
        Parent element, or ``None`` for the synthetic root.
    """

    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    line: int = 0
    text: str = ""
    children: list[Element] = field(default_factory=list)
    parts: list[str | Element] = field(default_factory=list, repr=False, compare=False)
    parent: Element | None = None
    #: Memo for ``_shown``: ``None`` until asked.
    shown: bool | None = field(default=None, repr=False, compare=False)


@dataclass
class Finding:
    """
    One reported accessibility violation.

    Attributes
    ----------
    rule : str
        Rule identifier (e.g. ``"img-missing-alt"``).
    line : int
        1-based source line of the offending element.
    message : str
        Human-readable explanation suitable for a console line.
    """

    rule: str
    line: int
    message: str


# ── HTML walker ────────────────────────────────────────────────────────────

# Void elements that never have a closing tag in HTML5; ``html.parser`` does
# not flag them, so the walker maintains an explicit list.
VOID_ELEMENTS: frozenset[str] = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "keygen", "link", "meta", "param", "source", "track", "wbr",
})


class TreeBuilder(HTMLParser):
    """
    Build a lightweight element tree from an HTML string.

    The parser is intentionally forgiving — case-folding tag names, treating
    void elements as self-closing, and collecting source line numbers so
    findings can be reported usefully.
    """

    def __init__(self) -> None:
        # ``convert_charrefs=True`` so a character reference is text. With
        # False, html.parser hands ``&times;`` to ``handle_entityref``, which
        # nothing here implements, and the character was lost: a close button
        # whose whole label is ``&times;`` was reported as having no name.
        """Initialise the audit parser's element and text accumulators."""
        super().__init__(convert_charrefs=True)
        # The root is a synthetic ``html`` element so the tree always has a
        # single entry point; the real ``<html>`` becomes its only child.
        self.root: Element = Element(tag="root", line=0)
        self.stack: list[Element] = [self.root]

    # html.parser hooks --------------------------------------------------

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # ``getpos()`` returns (line, column) for the current token; only
        # the line is preserved.
        """Record an opening tag and its attributes for later rule checks."""
        line, _ = self.getpos()
        elem = Element(
            tag=tag.lower(),
            attrs={k.lower(): (v or "") for k, v in attrs},
            line=line,
            parent=self.stack[-1],
        )
        self.stack[-1].children.append(elem)
        self.stack[-1].parts.append(elem)
        # Void elements never push onto the stack — they would otherwise leak
        # if the source forgets a trailing ``/``.
        if tag.lower() not in VOID_ELEMENTS:
            self.stack.append(elem)

    def handle_endtag(self, tag: str) -> None:
        # Pop until we hit a matching open tag (or the root). This handles
        # documents with mismatched closes without raising.
        """Record a closing tag for structural (nesting / heading) checks."""
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag.lower():
                del self.stack[i:]
                return

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # Self-closing form (``<br />``); treat as a leaf.
        """Record a self-closing tag (e.g. ``<img/>``, ``<input/>``)."""
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID_ELEMENTS:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        # Append text to the *currently open* element. Whitespace-only text
        # outside any element is ignored.
        """Accumulate visible text for rules that inspect element content."""
        if self.stack and data.strip():
            self.stack[-1].text += data
            self.stack[-1].parts.append(data)


def walk(elem: Element) -> Iterator[Element]:
    """
    Depth-first iterator over every descendant of ``elem`` (excluding the root).

    Parameters
    ----------
    elem : Element
        Root of the subtree to traverse.

    Yields
    ------
    Element
        Each descendant in document order.
    """
    # An explicit stack, not ``yield from walk(child)``: a recursive generator
    # costs one Python frame per level, so a page nested a thousand elements
    # deep (unclosed ``<div>`` tags are enough) raised RecursionError and
    # crashed the lint with a traceback instead of a report.
    stack: list[Element] = list(reversed(elem.children))
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.children))


def accessible_name(elem: Element) -> str:
    """
    Best-effort accessible name for an element.

    The function picks the first non-empty source from:

    1. ``aria-label`` (explicit override).
    2. ``title`` (tooltip fallback).
    3. Concatenated text content of the element AND every descendant.
       This is what a screen reader announces by default — the simple
       direct-text-only view misses the common ``<a><span>Label</span></a>``
       shape.
    4. ``aria-labelledby``, whose value is returned as it stands. It names
       ids rather than words, so it comes last: every caller but the
       ``<dialog>`` one only asks whether a name exists, and that one
       compares words, which an id must not shadow.

    Parameters
    ----------
    elem : Element
        Element under inspection.

    Returns
    -------
    str
        The accessible name, or ``""`` when none is present.
    """
    for attr in ("aria-label", "title"):
        if elem.attrs.get(attr, "").strip():
            return elem.attrs[attr].strip()

    # Aggregate text from this element and every descendant.
    parts: list[str] = [elem.text]
    parts.extend(d.text for d in walk(elem))
    name = " ".join(p.strip() for p in parts if p and p.strip()).strip()
    return name or elem.attrs.get("aria-labelledby", "").strip()


def has_descendant(elem: Element, tag: str) -> bool:
    """Return ``True`` when ``elem`` contains any descendant of ``tag``."""
    return any(d.tag == tag for d in walk(elem))


# ── Rule implementations ──────────────────────────────────────────────────

def check_html_lang(root: Element) -> list[Finding]:
    """Rule ``html-missing-lang`` — the ``<html>`` element must declare ``lang``."""
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag == "html" and not elem.attrs.get("lang", "").strip():
            findings.append(Finding(
                rule="html-missing-lang",
                line=elem.line,
                message="<html> missing required lang attribute.",
            ))
    return findings


def _has_redundant_aria(elem: Element) -> bool:
    """An ``<img alt="">`` that also carries a redundant role or aria-hidden."""
    return (
        elem.tag == "img"
        and elem.attrs.get("alt") == ""
        and (
            elem.attrs.get("role", "") == "presentation"
            or elem.attrs.get("aria-hidden", "") == "true"
        )
    )


def check_img(root: Element) -> list[Finding]:
    """Rules ``img-missing-alt`` and ``img-redundant-aria``."""
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag != "img":
            continue
        if "alt" not in elem.attrs:
            findings.append(Finding(
                rule="img-missing-alt",
                line=elem.line,
                message='<img> missing alt attribute. Use alt="" for decorative images.',
            ))
            continue
        # ``role="presentation"`` and ``aria-hidden`` are redundant with
        # an explicit empty ``alt`` per W3C / WAI guidance.
        if _has_redundant_aria(elem):
            findings.append(Finding(
                rule="img-redundant-aria",
                line=elem.line,
                message='Decorative <img alt="">: drop role="presentation" / aria-hidden="true" (redundant).',
            ))
    return findings


def check_links(root: Element) -> list[Finding]:
    """Rules ``a-missing-href`` and ``a-empty``."""
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag != "a":
            continue
        # ``<a>`` without ``href`` is not a link — it has no role, no
        # keyboard handling. Use ``<button>``.
        if "href" not in elem.attrs:
            findings.append(Finding(
                rule="a-missing-href",
                line=elem.line,
                message="<a> without href is not a link. Use <button>.",
            ))
        # An empty link has no accessible name and no destination preview.
        if not accessible_name(elem) and not has_descendant(elem, "img"):
            findings.append(Finding(
                rule="a-empty",
                line=elem.line,
                message="<a> has no accessible name.",
            ))
    return findings


def check_buttons(root: Element) -> list[Finding]:
    """Rule ``button-empty``: every ``<button>`` needs an accessible name."""
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag != "button":
            continue
        if not accessible_name(elem) and not has_descendant(elem, "img") and not has_descendant(elem, "svg"):
            findings.append(Finding(
                rule="button-empty",
                line=elem.line,
                message="<button> has no accessible name. Add text or aria-label.",
            ))
    return findings


def check_divspan_onclick(root: Element) -> list[Finding]:
    """Rule ``div-onclick``: ``<div>`` / ``<span>`` with ``onclick`` must be a button."""
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag not in {"div", "span"}:
            continue
        if "onclick" not in elem.attrs:
            continue
        # If the author opted into ``role="button"`` and a ``tabindex``,
        # they've at least done the keyboard / AT plumbing. Still suboptimal
        # vs. a real <button> but not a violation worth flagging.
        if elem.attrs.get("role", "") == "button" and "tabindex" in elem.attrs:
            continue
        findings.append(Finding(
            rule="div-onclick",
            line=elem.line,
            message=f"<{elem.tag}> with onclick: prefer <button>, or add role=\"button\" + tabindex.",
        ))
    return findings


def check_input_label(root: Element) -> list[Finding]:
    """Rule ``input-missing-label``: every focusable ``<input>``, ``<select>`` and ``<textarea>`` needs a label."""
    findings: list[Finding] = []
    # Collect every ``for=...`` so we can answer "is this input referenced?".
    referenced_ids: set[str] = set()
    for elem in walk(root):
        if elem.tag == "label" and elem.attrs.get("for", "").strip():
            referenced_ids.add(elem.attrs["for"].strip())

    for elem in walk(root):
        # ``<select>`` and ``<textarea>`` need a name as much as ``<input>``
        # (Vercel Web Interface Guidelines: "Form controls need ``<label>``
        # or ``aria-label``"); until 1.9 only ``<input>`` was read.
        if elem.tag not in ("input", "select", "textarea"):
            continue
        # Hidden / submit / button / image inputs don't need a label.
        if elem.tag == "input" and elem.attrs.get("type", "text").lower() in {
            "hidden", "submit", "button", "reset", "image",
        }:
            continue
        # A wrapped <label><input/></label> is fine — walk parents.
        wrapped: bool = False
        parent = elem.parent
        while parent is not None and parent.tag != "root":
            if parent.tag == "label":
                wrapped = True
                break
            parent = parent.parent

        if wrapped:
            continue
        if elem.attrs.get("id", "") in referenced_ids:
            continue
        if elem.attrs.get("aria-label", "").strip():
            continue
        if elem.attrs.get("aria-labelledby", "").strip():
            continue
        findings.append(Finding(
            rule="input-missing-label",
            line=elem.line,
            message=f"<{elem.tag}> has no associated <label>, no aria-label and no aria-labelledby.",
        ))
    return findings


def check_dialog_close(root: Element) -> list[Finding]:
    """Rule ``dialog-missing-close``: every ``<dialog>`` needs a way out."""
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag != "dialog":
            continue
        # A close button with ``value="cancel"`` is the conventional pattern;
        # the browser closes the dialog when it's clicked.
        ok: bool = False
        for descendant in walk(elem):
            if descendant.tag == "button" and (
                descendant.attrs.get("value", "") in {"cancel", "close"}
                or "autofocus" in descendant.attrs
                or accessible_name(descendant).lower() in {
                    "close", "cancel", "fermer", "annuler", "schließen",
                }
            ):
                ok = True
                break
        if not ok:
            findings.append(Finding(
                rule="dialog-missing-close",
                line=elem.line,
                message="<dialog> has no obvious close affordance (button value=cancel / autofocus / 'Close' / 'Cancel').",
            ))
    return findings


def _has_positive_tabindex(elem: Element) -> bool:
    """An element whose ``tabindex`` is a whole number of 1 or more."""
    try:
        return int(elem.attrs.get("tabindex", "")) >= 1
    except ValueError:
        return False


def check_tabindex_positive(root: Element) -> list[Finding]:
    """Rule ``tabindex-positive``: ``tabindex`` ≥ 1 is an anti-pattern."""
    findings: list[Finding] = []
    for elem in walk(root):
        if not _has_positive_tabindex(elem):
            continue
        value = int(elem.attrs["tabindex"])
        findings.append(Finding(
            rule="tabindex-positive",
            line=elem.line,
            message=f"<{elem.tag} tabindex=\"{value}\">: positive tabindex breaks DOM order.",
        ))
    return findings


#: Tags that can take focus, and therefore can be tabbed into.
_FOCUSABLE_TAGS: frozenset[str] = frozenset(
    {"button", "a", "input", "select", "textarea"}
)


def _is_focusable(elem: Element) -> bool:
    """Whether this element can still be reached with the Tab key.

    ``aria-hidden="true"`` is only a failure on something a keyboard can land
    on: the user tabs into a control that announces nothing. Paired with
    ``tabindex="-1"`` it is the opposite — the documented way to hide the
    *second* copy of a link that already exists next to it, which is what a
    card with both a thumbnail link and a title link needs.

    This rule flagged seventeen such pairs on one blog index, every one of them
    correct, and ``--fix`` would have stripped the ``aria-hidden`` from all of
    them and made a screen reader announce every article twice. A linter whose
    automatic repair damages correct markup is worse than a missing rule.

    Four ways out of the tab order are recognised: ``tabindex="-1"``,
    ``disabled`` on a form control, ``inert``, and an ``<a>`` with no ``href``,
    which is not a link at all.
    """
    if elem.attrs.get("tabindex", "").strip() == "-1":
        return False
    if "inert" in elem.attrs:
        return False
    if elem.tag == "a":
        return bool(elem.attrs.get("href", "").strip())
    return "disabled" not in elem.attrs


def _hides_a_focusable_control(elem: Element) -> bool:
    """A control a keyboard can reach, marked ``aria-hidden="true"``."""
    return (
        elem.tag in _FOCUSABLE_TAGS
        and elem.attrs.get("aria-hidden", "") == "true"
        and _is_focusable(elem)
    )


def check_aria_hidden_interactive(root: Element) -> list[Finding]:
    """Rule ``aria-hidden-interactive``: hidden interactive elements are unreachable."""
    findings: list[Finding] = []
    for elem in walk(root):
        if not _hides_a_focusable_control(elem):
            continue
        findings.append(Finding(
            rule="aria-hidden-interactive",
            line=elem.line,
            message=(
                f'<{elem.tag} aria-hidden="true"> is still in the tab order: '
                f"a keyboard lands on a control that announces nothing. Add "
                f'tabindex="-1" if it is a duplicate of a neighbouring control.'
            ),
        ))
    return findings


HEADING_TAGS: tuple[str, ...] = ("h1", "h2", "h3", "h4", "h5", "h6")


def check_heading_order(root: Element) -> list[Finding]:
    """Rule ``heading-skip``: heading levels must not skip downward."""
    findings: list[Finding] = []
    previous: int = 0
    for elem in walk(root):
        if elem.tag not in HEADING_TAGS:
            continue
        current: int = HEADING_TAGS.index(elem.tag) + 1
        # Skipping *up* is fine (h3 → h2). Skipping *down* by more than one
        # is the anti-pattern (h2 → h4 skips h3).
        if previous and current > previous + 1:
            findings.append(Finding(
                rule="heading-skip",
                line=elem.line,
                message=f"<{elem.tag}> follows <h{previous}>: heading levels skip downward.",
            ))
        previous = current
    return findings


# Compiled patterns reused across calls.
_COLOR_STATE_PAT: re.Pattern[str] = re.compile(
    r"(?:text|bg|border|ring)-(?:red|green|emerald|rose|crimson)-\d+"
)
_MOTION_PAT: re.Pattern[str] = re.compile(
    r"\b(animate-(?:spin|ping|pulse|bounce)|transition-transform|transition-all)\b"
)
_TIGHT_TRACKING_PAT: re.Pattern[str] = re.compile(r"\btracking-tight(?:er)?\b")

#: Type big enough to be display rather than running text. Tailwind's scale
#: puts ``text-3xl`` at 30px; the arbitrary form ``text-[34px]`` is read too,
#: because a design system that pins exact sizes should not lose the
#: exemption for doing so.
_DISPLAY_SIZE_PAT: re.Pattern[str] = re.compile(
    r"\btext-(?:[3-9]xl|[1-9][0-9]*xl)\b|\btext-\[(\d+(?:\.\d+)?)(px|rem)\]"
)


def _is_display_type(cls: str) -> bool:
    """Whether these Tailwind classes describe display type, not running text.

    The tracking rule's evidence is about *continuous reading*: narrower
    letter-spacing slows dyslexic readers through a paragraph. A 4xl figure in
    a dashboard tile is not a paragraph — it is one glance — and tightening it
    is ordinary typography rather than a readability cost.

    The rule's docstring already promised this exemption for headings and nav
    labels; it could not see it inside a ``<p>``. A KPI number marked up as a
    paragraph is the common case, and it is what made this package's own
    sibling fail its own lint.
    """
    match = _DISPLAY_SIZE_PAT.search(cls)
    if match is None:
        return False
    if match.group(1) is None:
        return True  # a named step, text-3xl and up
    size = float(match.group(1))
    return size >= (30.0 if match.group(2) == "px" else 1.875)

#: Elements that carry continuous body text a reader scans line by line, as
#: opposed to a short heading or label read as one glance. Zorzi et al.
#: (2012) found dyslexic children read 20% faster once letter-spacing was
#: widened, not narrowed, across a paragraph of running text; the same
#: negative-tracking utility on a one-line heading has no comparable evidence
#: of harm, so headings, buttons, and nav labels are deliberately excluded.
BODY_TEXT_TAGS: frozenset[str] = frozenset({
    "p", "li", "dd", "blockquote", "td", "figcaption",
})


def check_color_only_state(root: Element) -> list[Finding]:
    """Rule ``color-only-state``: a red/green token alone is not a state cue."""
    findings: list[Finding] = []
    for elem in walk(root):
        cls: str = elem.attrs.get("class", "")
        if not _COLOR_STATE_PAT.search(cls):
            continue
        # Skip if the element has accompanying text or icon content; a state
        # banner with an icon + label is fine.
        if elem.text.strip():
            continue
        if has_descendant(elem, "svg") or has_descendant(elem, "img"):
            continue
        findings.append(Finding(
            rule="color-only-state",
            line=elem.line,
            message=f"<{elem.tag}> uses a red/green token but has no icon or text. State must not rely on color alone.",
        ))
    return findings


def _missing_motion_guards(cls: str) -> list[str]:
    """The ``motion-reduce:`` classes that would stop what ``cls`` animates.

    An animation written ``motion-safe:animate-spin`` runs only when the
    visitor has not asked for reduced motion: it is the opt-in form, safer
    than a ``motion-reduce:`` peer, and needs no guard. Any peer silences the
    rule but one: ``motion-reduce:transform-none`` leaves a keyframe animation
    running (measured in Chrome, 2027-01-02), and ``--fix`` used to write it.
    """
    guards = {t.split(":")[-1] for t in cls.split() if "motion-reduce" in t.split(":")[:-1]}
    missing: list[str] = []
    for token in cls.split():
        *variants, base = token.split(":")
        if not _MOTION_PAT.fullmatch(base) or "motion-safe" in variants:
            continue
        keyframes = base.startswith("animate-")
        if guards - {"transform-none"} if keyframes else guards:
            continue
        guard = f"motion-reduce:{'animate' if keyframes else 'transition'}-none"
        if guard not in missing:
            missing.append(guard)
    return missing


def _animates_unguarded(elem: Element) -> bool:
    """An animation class with no ``motion-reduce:`` peer that stops it."""
    return bool(_missing_motion_guards(elem.attrs.get("class", "")))


def check_motion_reduce(root: Element) -> list[Finding]:
    """Rule ``motion-no-reduce-guard``: animations need a reduced-motion peer."""
    findings: list[Finding] = []
    for elem in walk(root):
        if not _animates_unguarded(elem):
            continue
        findings.append(Finding(
            rule="motion-no-reduce-guard",
            line=elem.line,
            message=f"<{elem.tag}> animates without a motion-reduce: peer (prefers-reduced-motion ignored).",
        ))
    return findings


def _is_tight_body_text(elem: Element) -> bool:
    """Running text set with ``tracking-tight`` or ``tracking-tighter``."""
    cls: str = elem.attrs.get("class", "")
    return (
        elem.tag in BODY_TEXT_TAGS
        and bool(_TIGHT_TRACKING_PAT.search(cls))
        and not _is_display_type(cls)  # display type, not running text
    )


def check_body_text_tracking(root: Element) -> list[Finding]:
    """Rule ``body-text-tracking-tight``: don't narrow letter-spacing on running text.

    Static proxy for the readability finding behind WCAG 1.4.12 (Text
    Spacing): reading speed for dyslexic readers improves with *wider*
    letter-spacing on continuous text, not narrower. Flags Tailwind's
    ``tracking-tight``/``tracking-tighter`` (negative ``letter-spacing``)
    only on elements that carry a paragraph's worth of running text
    (:data:`BODY_TEXT_TAGS`) — the same utility on a heading or nav label is
    a display-type choice with no comparable evidence of harm and is not
    flagged. Nor is display *type*: a ``<p>`` set at ``text-3xl`` or larger is
    a figure in a tile, not a paragraph, and the evidence behind this rule is
    about continuous reading. That exemption was promised by this docstring
    before it was implemented, and the gap made a sibling package's own
    shipped card fail this lint for a KPI number.

    **Known limit**: this only catches the Tailwind utility class;
    a literal ``letter-spacing`` CSS declaration in a ``<style>`` block or
    external stylesheet is invisible to this static, class-attribute-only
    check.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        if not _is_tight_body_text(elem):
            continue
        findings.append(Finding(
            rule="body-text-tracking-tight",
            line=elem.line,
            message=f"<{elem.tag}> uses tracking-tight/tighter on running text: "
                    "narrow letter-spacing slows reading for dyslexic readers.",
        ))
    return findings


# ── Reading comfort: dyslexia and other reading difficulties ───────────────
#
# Seven rules, all warnings, all about one question: does the page set its
# running text the way the evidence says a dyslexic reader reads best?
#
# Sources, cited once here and per rule below:
#
# * WCAG 2.2 success criterion 1.4.8 Visual Presentation (level AAA): blocks of
#   text are not justified, are no wider than 80 characters, and have a line
#   spacing of at least space-and-a-half within paragraphs. Failure technique
#   F88 is "using text that is justified".
# * British Dyslexia Association, Dyslexia Style Guide (2023 edition; the
#   layout and emphasis rules are unchanged from earlier editions): left
#   aligned with a ragged right edge; avoid underlining and italics, which make
#   the text "appear to run together", and use bold instead; avoid text in
#   block capitals; line spacing of 1.5; lines of 60 to 70 characters.
# * Rello & Baeza-Yates (2013), "Good fonts for dyslexia", ASSETS '13: italic
#   type significantly impaired reading performance for readers with dyslexia
#   (eye-tracking, 48 participants).
#
# What is NOT here, on purpose: a rule asking for a "dyslexia font". Wery &
# Diliberto (2017, Annals of Dyslexia) found no gain in reading rate or
# accuracy with OpenDyslexic, and Kuster et al. (2018, Annals of Dyslexia) none
# with Dyslexie. A linter that demanded one would enforce a myth.
#
# The cascade is read the way a browser would read it, within what a static
# linter can see: Tailwind utilities on the element and its ancestors (with
# their breakpoint prefixes), ``style=""`` attributes, legacy ``align=``, the
# default italic of ``<em>``/``<i>``/``<cite>``, and simple selectors in the
# page's own ``<style>`` blocks. A linked stylesheet is not read.

#: A passage at least this many words long is "running text" for the italic,
#: capitals, justification and line-height rules. Fifteen words is more than
#: one line on a phone and roughly one line at a comfortable desktop measure,
#: which is where the evidence starts to apply: one glance at a short label is
#: not continuous reading.
LONG_PASSAGE_WORDS: int = 15

#: A centred paragraph is flagged from this many words. Higher than
#: :data:`LONG_PASSAGE_WORDS` on purpose: a centred lead of one or two lines
#: under a hero heading is a settled convention, and the cost the BDA names
#: (a ragged left edge, so each new line starts somewhere else) grows with the
#: number of lines. Thirty words is about three lines at 70 characters.
CENTERED_LONG_WORDS: int = 30

#: WCAG 1.4.8: "width is no more than 80 characters or glyphs".
MAX_LINE_CHARS: int = 80

#: WCAG 1.4.8 and the BDA: line spacing of at least 1.5 within paragraphs.
MIN_LINE_HEIGHT: float = 1.5

#: Average advance of one character of running text, in ``em``. Measured
#: Latin text in common sans faces sits between 0.45 and 0.5 em per character
#: including the space; the upper end is taken, so a width converted to
#: characters is never overestimated and the line-length rule errs quiet.
AVG_CHAR_EM: float = 0.5

#: Tailwind breakpoints, mobile first, and the widest viewport each one covers.
#: ``None`` is "no upper bound" (2xl and wider).
_BREAKPOINTS: tuple[str, ...] = ("", "sm", "md", "lg", "xl", "2xl")
_BP_INDEX: dict[str, int] = {name: i for i, name in enumerate(_BREAKPOINTS)}
_BP_VIEWPORT_MAX_PX: tuple[float | None, ...] = (640.0, 768.0, 1024.0, 1280.0, 1536.0, None)
_BP_MIN_PX: tuple[float, ...] = (0.0, 640.0, 768.0, 1024.0, 1280.0, 1536.0)

#: Variants that do not change typography or layout, read as if absent.
_NEUTRAL_VARIANTS: frozenset[str] = frozenset({"dark"})

#: Tailwind v3 default font sizes, in px, with the line height each one sets
#: on the same element (also px). ``text-sm`` is 14px on a 20px line: 1.43,
#: under 1.5 — a fact of Tailwind's defaults that the leading rule reports.
_FONT_SIZES: dict[str, tuple[float, float | None]] = {
    "xs": (12.0, 16.0), "sm": (14.0, 20.0), "base": (16.0, 24.0),
    "lg": (18.0, 28.0), "xl": (20.0, 28.0), "2xl": (24.0, 32.0),
    "3xl": (30.0, 36.0), "4xl": (36.0, 40.0), "5xl": (48.0, None),
    "6xl": (60.0, None), "7xl": (72.0, None), "8xl": (96.0, None), "9xl": (128.0, None),
}
_LEADING_RATIOS: dict[str, float] = {
    "none": 1.0, "tight": 1.25, "snug": 1.375, "normal": 1.5, "relaxed": 1.625, "loose": 2.0,
}
_MAX_W_REM: dict[str, float] = {
    "xs": 20, "sm": 24, "md": 28, "lg": 32, "xl": 36, "2xl": 42, "3xl": 48,
    "4xl": 56, "5xl": 64, "6xl": 72, "7xl": 80,
}
_SCREEN_PX: dict[str, float] = {"sm": 640, "md": 768, "lg": 1024, "xl": 1280, "2xl": 1536}
_FRACTION_RE: re.Pattern[str] = re.compile(r"^(?:w|basis)-(\d+)/(\d+)$")
_LENGTH_RE: re.Pattern[str] = re.compile(r"^(-?\d*\.?\d+)(px|rem|em|ch|%)?$")

#: Elements a browser sets in italic, underlined or centred by default.
_ITALIC_TAGS: frozenset[str] = frozenset({"em", "i", "cite", "dfn", "var", "address"})
_UNDERLINE_TAGS: frozenset[str] = frozenset({"u"})
#: Subtrees whose text a sighted reader does not read as page prose.
_NON_PROSE_TAGS: frozenset[str] = frozenset({
    "script", "style", "template", "noscript", "svg", "math", "code", "pre", "kbd", "samp",
})
#: Block containers that end a running-text unit: the text inside them is
#: counted for the inner element, not again for the outer one.
_BLOCK_TAGS: frozenset[str] = frozenset({
    "div", "section", "article", "aside", "header", "footer", "main", "nav",
    "ul", "ol", "dl", "table", "figure", "form", "details", "fieldset",
    "h1", "h2", "h3", "h4", "h5", "h6",
}) | BODY_TEXT_TAGS


Value = Any  # a typed CSS value: str, float, or ("ratio"|"px", float)


@dataclass
class _CssRule:
    """One rule from a ``<style>`` block, reduced to what the reading rules read."""

    selector: list[tuple[str, str, frozenset[str], str]]  # (combinator, tag, classes, id)
    specificity: tuple[int, int, int]
    order: int
    decls: dict[str, Value]


def _split_variants(token: str) -> tuple[list[str], str]:
    """Split ``md:dark:text-justify`` into variants and the base utility.

    A colon inside an arbitrary value (``text-[color:red]``) is not a variant
    separator, hence the lookahead.
    """
    parts = re.split(r":(?![^\[]*\])", token)
    return parts[:-1], parts[-1].lstrip("!")


def _utilities(elem: Element) -> list[tuple[int, str]]:
    """Every class of ``elem`` that applies at some breakpoint, with its index.

    A state variant (``hover:``, ``focus:``, ``group-hover:``) is dropped: the
    reading rules judge the text at rest, which is how it is read.
    """
    out: list[tuple[int, str]] = []
    for token in elem.attrs.get("class", "").split():
        variants, base = _split_variants(token)
        bp = 0
        keep = True
        for variant in variants:
            if variant in _BP_INDEX:
                bp = max(bp, _BP_INDEX[variant])
            elif variant not in _NEUTRAL_VARIANTS:
                keep = False
        if keep:
            out.append((bp, base))
    return out


def _length_px(value: str, font_px: float) -> float | None:
    """A CSS length in px, or ``None`` when it is relative to something unseen."""
    match = _LENGTH_RE.match(value.strip())
    if match is None:
        return None
    number, unit = float(match.group(1)), (match.group(2) or "")
    if unit == "px":
        return number
    if unit == "rem":
        return number * 16.0
    if unit == "em":
        return number * font_px
    if unit == "ch":
        # One ``ch`` is read as one character of text: the unit's purpose,
        # and how every "65ch" measure is meant.
        return number * AVG_CHAR_EM * font_px
    return None


def _is_ascii_int(key: str) -> bool:
    """True when ``key`` is ASCII digits only, the only digits Tailwind reads.

    ``str.isdigit`` alone is true for ``"²"``, which ``int`` then refuses.

    >>> _is_ascii_int("4"), _is_ascii_int("²"), _is_ascii_int("٣")
    (True, False, False)
    """
    return key.isascii() and key.isdigit()


def _tw_value(base: str) -> tuple[str, Value] | None:
    """The reading-relevant property a Tailwind utility sets, or ``None``."""
    align = {
        "text-left": "left", "text-start": "left", "text-right": "right",
        "text-end": "right", "text-center": "center", "text-justify": "justify",
    }
    if base in align:
        return "text-align", align[base]
    if base == "italic":
        return "font-style", "italic"
    if base == "not-italic":
        return "font-style", "normal"
    if base == "uppercase":
        return "text-transform", "uppercase"
    if base in ("lowercase", "capitalize", "normal-case"):
        return "text-transform", "none"
    if base == "underline":
        return "text-decoration", "underline"
    if base in ("no-underline", "line-through", "overline"):
        return "text-decoration", "none"
    if base.startswith("leading-"):
        key = base[len("leading-"):]
        if key in _LEADING_RATIOS:
            return "line-height", ("ratio", _LEADING_RATIOS[key])
        if _is_ascii_int(key):
            return "line-height", ("px", int(key) * 4.0)
        if key.startswith("[") and key.endswith("]"):
            parsed = _css_decls(f"line-height:{key[1:-1]}").get("line-height")
            return ("line-height", parsed) if parsed is not None else None
    return None


def _tw_font(base: str) -> tuple[float, Value | None] | None:
    """Font size in px set by a ``text-*`` utility, and the line height it brings.

    ``text-sm/6`` (size and line height in one utility) is read too.
    """
    match = re.fullmatch(r"text-([a-z0-9]+|\[[^\]]+\])(?:/([0-9]+|\[[^\]]+\]))?", base)
    if match is None:
        return None
    size_key, lead_key = match.group(1), match.group(2)
    if size_key in _FONT_SIZES:
        size, default_lead = _FONT_SIZES[size_key]
        lead: Value | None = ("px", default_lead) if default_lead is not None else ("ratio", 1.0)
    elif size_key.startswith("["):
        px = _length_px(size_key[1:-1], 16.0)
        if px is None:
            return None  # text-[color] and friends
        size, lead = px, None
    else:
        return None
    if lead_key:
        if _is_ascii_int(lead_key):
            lead = ("px", int(lead_key) * 4.0)
        else:
            lead = _css_decls(f"line-height:{lead_key[1:-1]}").get("line-height", lead)
    return size, lead


def _css_decls(text: str) -> dict[str, Value]:
    """Parse ``prop: value; …`` into the typed values the reading rules read."""
    out: dict[str, Value] = {}
    for decl in text.split(";"):
        if ":" not in decl:
            continue
        prop, _, raw = decl.partition(":")
        prop = prop.strip().lower()
        value = raw.replace("!important", "").strip().lower()
        if prop == "text-align":
            out[prop] = {"start": "left", "end": "right"}.get(value, value)
        elif prop == "font-style":
            out[prop] = "italic" if value in ("italic", "oblique") or value.startswith("oblique") else "normal"
        elif prop == "text-transform":
            out[prop] = "uppercase" if value == "uppercase" else "none"
        elif prop in ("text-decoration", "text-decoration-line"):
            out["text-decoration"] = "underline" if "underline" in value.split() else "none"
        elif prop == "line-height":
            if value == "normal":
                out[prop] = ("ratio", 1.2)  # what browsers resolve "normal" to, roughly
            else:
                try:
                    out[prop] = ("ratio", float(value))
                except ValueError:
                    if value.endswith("%"):
                        try:
                            out[prop] = ("ratio", float(value[:-1]) / 100.0)
                        except ValueError:
                            pass
                    elif value.endswith("em") and not value.endswith("rem"):
                        try:
                            out[prop] = ("ratio", float(value[:-2]))
                        except ValueError:
                            pass
                    elif _length_px(value, 16.0) is not None:
                        out[prop] = ("px", _length_px(value, 16.0))
        elif prop == "font-size":
            px = _length_px(value, 16.0)
            if px is not None:
                out[prop] = px
        elif prop in ("max-width", "width"):
            out[prop] = value
    return out


_COMPOUND_RE: re.Pattern[str] = re.compile(r"^([a-z][a-z0-9-]*|\*)?((?:[.#][\w-]+)*)$")


def _parse_selector(selector: str) -> list[tuple[str, str, frozenset[str], str]] | None:
    """A selector as compounds, or ``None`` when it is beyond this reader.

    Pseudo-classes, attribute selectors and sibling combinators make a rule
    conditional on something a static read cannot settle (a hover, a toggle
    such as the reading preset's own ``[data-text-spacing]``), so such a rule
    is left out rather than guessed at.
    """
    if any(ch in selector for ch in ":[+~"):
        return None
    tokens = selector.replace(">", " > ").split()
    compounds: list[tuple[str, str, frozenset[str], str]] = []
    combinator = " "
    for token in tokens:
        if token == ">":
            combinator = ">"
            continue
        match = _COMPOUND_RE.match(token.lower())
        if match is None:
            return None
        tag = match.group(1) or "*"
        rest = match.group(2) or ""
        classes = frozenset(re.findall(r"\.([\w-]+)", rest))
        ids = re.findall(r"#([\w-]+)", rest)
        compounds.append((combinator, tag, classes, ids[0] if ids else ""))
        combinator = " "
    return compounds or None


def _compound_matches(elem: Element, compound: tuple[str, str, frozenset[str], str]) -> bool:
    """Whether one compound selector matches ``elem`` on its own."""
    _, tag, classes, ident = compound
    if tag != "*" and elem.tag != tag:
        return False
    if classes and not classes <= set(elem.attrs.get("class", "").split()):
        return False
    return not ident or elem.attrs.get("id", "") == ident


def _selector_matches(elem: Element, compounds: list[tuple[str, str, frozenset[str], str]]) -> bool:
    """Right-to-left match of a descendant / child selector chain."""
    if not _compound_matches(elem, compounds[-1]):
        return False
    current: Element | None = elem
    for index in range(len(compounds) - 2, -1, -1):
        combinator = compounds[index + 1][0]
        assert current is not None
        current = current.parent
        if combinator == ">":
            if current is None or not _compound_matches(current, compounds[index]):
                return False
            continue
        while current is not None and not _compound_matches(current, compounds[index]):
            current = current.parent
        if current is None:
            return False
    return True


def _style_rules(root: Element) -> tuple[list[_CssRule], bool]:
    """Every rule of the page's ``<style>`` blocks, and whether all were read.

    The second value is ``False`` when a rule that sets a width could not be
    parsed, or when a stylesheet is linked: then the page's widths are not
    all visible, and "no width limit" cannot be proven.
    """
    rules: list[_CssRule] = []
    complete = True
    order = 0
    for elem in walk(root):
        if elem.tag == "link" and "stylesheet" in elem.attrs.get("rel", "").lower().split():
            complete = False
        if elem.tag != "style":
            continue
        css = re.sub(r"/\*.*?\*/", "", elem.text, flags=re.S)
        if "@import" in css:
            complete = False
        # Drop print-only and keyframe blocks; unwrap every other at-rule, so
        # a rule inside @media (min-width: …) counts as applying somewhere.
        css = re.sub(r"@(?:media\s+print|keyframes|-webkit-keyframes|font-face)[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css)
        css = re.sub(r"@[^{;]*\{", "", css)
        for selector_text, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            decls = _css_decls(body)
            if not decls:
                continue
            for selector in selector_text.split(","):
                compounds = _parse_selector(selector.strip())
                if compounds is None:
                    if "max-width" in decls or "width" in decls:
                        complete = False
                    continue
                spec = (
                    sum(1 for c in compounds if c[3]),
                    sum(len(c[2]) for c in compounds),
                    sum(1 for c in compounds if c[1] != "*"),
                )
                rules.append(_CssRule(compounds, spec, order, decls))
                order += 1
    return rules, complete


class _Cascade:
    """The values a browser would compute for one page, as far as source shows.

    Built once per page and memoised per (element, property, breakpoint): the
    rules ask the same ancestors the same questions many times over.
    """

    def __init__(self, root: Element) -> None:
        """Read the page's ``<style>`` rules and remember the root."""
        self.root = root
        self.rules, self.widths_visible = _style_rules(root)
        self._own: dict[tuple[int, str, int], Value | None] = {}
        # Memo of the inherited values too, not only the own ones. Without it
        # every question walked to the root, and the rules ask it of every
        # element at every breakpoint: a page nested 2,000 deep took 28 s.
        self._computed: dict[tuple[int, str, int], Value | None] = {}

    def own(self, elem: Element, prop: str, bp: int) -> Value | None:
        """The value ``elem`` sets itself for ``prop`` at breakpoint ``bp``."""
        key = (id(elem), prop, bp)
        if key not in self._own:
            self._own[key] = self._compute_own(elem, prop, bp)
        return self._own[key]

    def _compute_own(self, elem: Element, prop: str, bp: int) -> Value | None:
        # 1. Inline style wins over everything this reader can see.
        inline = _css_decls(elem.attrs.get("style", ""))
        if prop in inline:
            return inline[prop]
        # 2. Tailwind utilities: the widest breakpoint at or below ``bp`` wins.
        best: tuple[int, Value] | None = None
        for at, base in _utilities(elem):
            if at > bp:
                continue
            value: Value | None = None
            if prop in ("font-size", "line-height"):
                font = _tw_font(base)
                if font is not None:
                    if prop == "font-size":
                        value = font[0]
                    elif font[1] is not None:
                        value = font[1]
            if value is None:
                hit = _tw_value(base)
                if hit is not None and hit[0] == prop:
                    value = hit[1]
            # A ``leading-*`` beats the line height a ``text-*`` brings, at any
            # breakpoint at or below: Tailwind emits the leading utilities later.
            if value is not None and (best is None or at >= best[0]):
                if prop == "line-height" and best is not None and at == best[0] and base.startswith("text-"):
                    continue
                best = (at, value)
        tw_value = best[1] if best else None
        # 3. The page's own <style> rules, by specificity then order. A rule
        #    with more than a class's specificity beats a utility.
        css_best: _CssRule | None = None
        for rule in self.rules:
            if prop in rule.decls and _selector_matches(elem, rule.selector):
                if css_best is None or (rule.specificity, rule.order) >= (css_best.specificity, css_best.order):
                    css_best = rule
        if css_best is not None and (tw_value is None or css_best.specificity > (0, 1, 0)):
            return css_best.decls[prop]
        if tw_value is not None:
            return tw_value
        # 4. Legacy attributes and the browser's own defaults.
        if prop == "text-align":
            align = elem.attrs.get("align", "").lower()
            if align in ("justify", "center", "left", "right"):
                return align
            if elem.tag == "center":
                return "center"
        if prop == "font-style" and elem.tag in _ITALIC_TAGS:
            return "italic"
        if prop == "text-decoration" and elem.tag in _UNDERLINE_TAGS:
            return "underline"
        return None

    def computed(self, elem: Element, prop: str, bp: int) -> Value | None:
        """The inherited value: the nearest element, self first, that sets it."""
        # Climb until a value is found or an ancestor's answer is memoised,
        # then write that answer back onto every element climbed through.
        climbed: list[Element] = []
        current: Element | None = elem
        value: Value | None = None
        while current is not None and current.tag != "root":
            key = (id(current), prop, bp)
            if key in self._computed:
                value = self._computed[key]
                break
            climbed.append(current)
            value = self.own(current, prop, bp)
            if value is not None:
                break
            current = current.parent
        for node in climbed:
            self._computed[(id(node), prop, bp)] = value
        return value

    def font_px(self, elem: Element, bp: int) -> float:
        """The font size in px, 16 when nothing sets it."""
        value = self.computed(elem, "font-size", bp)
        return float(value) if isinstance(value, (int, float)) else 16.0

    def line_height_ratio(self, elem: Element, bp: int) -> tuple[float, Element | None] | None:
        """Line height over font size, and the element that set it.

        Line height inherits as declared for a ratio but as computed for a
        length, so a ``leading-6`` on a wrapper is 24px for every child; the
        ratio is that length over the child's own font size.
        """
        current: Element | None = elem
        while current is not None and current.tag != "root":
            value = self.own(current, "line-height", bp)
            if value is not None:
                kind, number = value
                if kind == "ratio":
                    return float(number), current
                return float(number) / self.font_px(elem, bp), current
            current = current.parent
        return None


def _visible(elem: Element) -> bool:
    """Whether ``elem``'s text is painted for a sighted reader."""
    if elem.tag in _NON_PROSE_TAGS or "hidden" in elem.attrs:
        return False
    return "sr-only" not in elem.attrs.get("class", "").split()


def _shown(elem: Element) -> bool:
    """Whether ``elem`` and every ancestor are painted."""
    # Memoised on the element: asked of every element by several rules, the
    # walk to the root made a deeply nested page quadratic.
    if elem.shown is not None:
        return elem.shown
    climbed: list[Element] = []
    current: Element | None = elem
    verdict = True
    while current is not None and current.tag != "root":
        if current.shown is not None:
            verdict = current.shown
            break
        climbed.append(current)
        if not _visible(current):
            verdict = False
            break
        current = current.parent
    # Every element climbed through lies at or below the one that decided,
    # so the verdict holds for all of them.
    for node in climbed:
        node.shown = verdict
    return verdict


def _words(elem: Element, stop: Callable[[Element], bool]) -> list[str]:
    """Visible words of ``elem``'s subtree, not descending into ``stop`` subtrees."""
    if not _visible(elem):
        return []
    # Iterative for the same reason as :func:`walk`: depth is the author's to
    # choose, the interpreter's recursion limit is not.
    words: list[str] = []
    stack: list[str | Element] = [elem]
    while stack:
        node = stack.pop()
        if isinstance(node, str):
            words.extend(node.split())
            continue
        # ``parts`` keeps the text around each child where it was; an element
        # built by hand (tests) may carry only ``text`` and ``children``.
        parts = node.parts or [node.text, *node.children]
        stack.extend(
            part for part in reversed(parts)
            if isinstance(part, str) or (not stop(part) and _visible(part))
        )
    return words


def _unit_words(elem: Element) -> list[str]:
    """The words of one running-text unit, without the blocks nested inside it."""
    return _words(elem, lambda child: child.tag in _BLOCK_TAGS)


def _running_units(root: Element, cascade: _Cascade, min_words: int) -> Iterator[tuple[Element, list[str]]]:
    """Running-text elements of at least ``min_words`` words, display type excluded.

    A unit is one of :data:`BODY_TEXT_TAGS`. Display type (30px and up, the
    same line the tracking rule draws) is a figure in a tile, not a passage.
    """
    for elem in walk(root):
        if elem.tag not in BODY_TEXT_TAGS or not _shown(elem):
            continue
        words = _unit_words(elem)
        if len(words) < min_words:
            continue
        if cascade.font_px(elem, len(_BREAKPOINTS) - 1) >= 30.0:
            continue
        yield elem, words


def _first_bp(predicate: Callable[[int], bool]) -> int | None:
    """The narrowest breakpoint at which ``predicate`` holds, or ``None``."""
    for bp in range(len(_BREAKPOINTS)):
        if predicate(bp):
            return bp
    return None


def _at(bp: int) -> str:
    """How a finding names the screen width it is about."""
    return "" if bp == 0 else f" on screens {_BP_MIN_PX[bp]:.0f}px wide and up"


def _excerpt(words: list[str], n: int = 8) -> str:
    """The first few words, so a finding says which passage it means."""
    text = " ".join(words[:n]).strip("“”«»\"' \u00a0")
    return f"“{text}{'…' if len(words) > n else ''}”"


def check_reading_alignment(root: Element) -> list[Finding]:
    """Rules ``body-text-justified`` and ``body-text-centered-long``.

    Justified text stretches the spaces between words to square both edges,
    and on a screen, with no hyphenation to absorb the slack, those gaps line
    up into "rivers" running down the paragraph. WCAG 1.4.8 (AAA) asks that a
    block of text not be justified, and failure technique F88 names exactly
    this. The BDA style guide asks for "left-justified with ragged right edge".

    Centred text has the opposite fault: a ragged *left* edge, so each new
    line begins at a different place and the eye has to search for it. The
    BDA guide's left alignment covers it too; it is reported from
    :data:`CENTERED_LONG_WORDS`, because a one or two line centred lead under a
    hero heading is a settled convention and costs one search, not ten.

    **Known limit**: alignment set in a linked stylesheet is not seen; a page
    whose ``<style>`` uses a selector this reader skips (pseudo-classes,
    attributes) is not seen through it either.
    """
    cascade = _cascade_for(root)
    findings: list[Finding] = []
    for elem, words in _running_units(root, cascade, LONG_PASSAGE_WORDS):
        justified = _first_bp(lambda bp: cascade.computed(elem, "text-align", bp) == "justify")
        if justified is not None:
            findings.append(Finding(
                rule="body-text-justified",
                line=elem.line,
                message=(
                    f"<{elem.tag}> {_excerpt(words)} is justified{_at(justified)}: the stretched "
                    "word spaces form rivers that dyslexic readers lose their line in. "
                    "Align it left (WCAG 1.4.8, BDA style guide)."
                ),
            ))
            continue
        if len(words) < CENTERED_LONG_WORDS:
            continue
        centred = _first_bp(lambda bp: cascade.computed(elem, "text-align", bp) == "center")
        if centred is not None:
            findings.append(Finding(
                rule="body-text-centered-long",
                line=elem.line,
                message=(
                    f"<{elem.tag}> {_excerpt(words)} is centred over {len(words)} words{_at(centred)}: "
                    "every line starts somewhere else. Align running text left (BDA style guide)."
                ),
            ))
    return findings


def _starts_here(cascade: _Cascade, elem: Element, prop: str, value: str, bp: int) -> bool:
    """``elem`` turns ``prop`` to ``value`` at ``bp`` while its parent does not."""
    if cascade.computed(elem, prop, bp) != value:
        return False
    parent = elem.parent
    return parent is None or parent.tag == "root" or cascade.computed(parent, prop, bp) != value


def _styled_runs(root: Element, prop: str, value: str) -> Iterator[tuple[Element, int, list[str]]]:
    """Each outermost element where ``prop`` becomes ``value``, with its words.

    The words counted are the ones the style actually reaches: a descendant
    that turns it off again (``not-italic``, ``normal-case``) is not counted.
    """
    cascade = _cascade_for(root)
    for elem in walk(root):
        if not _shown(elem):
            continue
        for bp in range(len(_BREAKPOINTS)):
            if not _starts_here(cascade, elem, prop, value, bp):
                continue
            at = bp

            def turned_off(child: Element) -> bool:
                """A descendant that sets the property back to something else."""
                return cascade.own(child, prop, at) not in (None, value)

            yield elem, bp, _words(elem, turned_off)
            break


def check_reading_italic(root: Element) -> list[Finding]:
    """Rule ``body-text-italic-long``: no long passage set in italic.

    Italic slants and narrows the letterforms, and the BDA style guide says it
    makes "the text appear to run together"; Rello & Baeza-Yates (2013)
    measured slower reading in italic for readers with dyslexia. Emphasis of a
    word or a title is fine — the rule counts the words the italic reaches and
    reports a passage from :data:`LONG_PASSAGE_WORDS`. Use bold, or a box, for
    a passage that must stand out.
    """
    findings: list[Finding] = []
    for elem, bp, words in _styled_runs(root, "font-style", "italic"):
        if len(words) >= LONG_PASSAGE_WORDS:
            findings.append(Finding(
                rule="body-text-italic-long",
                line=elem.line,
                message=(
                    f"<{elem.tag}> sets {len(words)} words in italic{_at(bp)}, {_excerpt(words)}: "
                    "slanted type runs together for dyslexic readers. Keep italic to a few "
                    "words; use bold for emphasis (BDA style guide)."
                ),
            ))
    return findings


def _mostly_capitals(words: list[str]) -> bool:
    """Whether the text itself is typed in capitals, not just transformed."""
    lettered = [w for w in words if sum(ch.isalpha() for ch in w) >= 2]
    capitals = [w for w in lettered if w.isupper()]
    return len(capitals) >= LONG_PASSAGE_WORDS and len(capitals) >= 0.8 * len(lettered)


def check_reading_capitals(root: Element) -> list[Finding]:
    """Rule ``body-text-all-caps-long``: no long passage in capitals.

    Text in capitals loses the ascenders and descenders that give each word
    its outline, and every word becomes a rectangle of the same height. The
    BDA style guide: "avoid text in block capitals: this is much harder to
    read". Two shapes are caught: a Tailwind ``uppercase`` (or
    ``text-transform: uppercase``) reaching :data:`LONG_PASSAGE_WORDS` words,
    and running text typed in capitals in the source. A short eyebrow label
    in capitals is not reported.
    """
    findings: list[Finding] = []
    reported: set[int] = set()
    for elem, bp, words in _styled_runs(root, "text-transform", "uppercase"):
        if len(words) >= LONG_PASSAGE_WORDS:
            reported.add(id(elem))
            findings.append(Finding(
                rule="body-text-all-caps-long",
                line=elem.line,
                message=(
                    f"<{elem.tag}> sets {len(words)} words in capitals{_at(bp)}, {_excerpt(words)}: "
                    "capitals take away the word shapes dyslexic readers lean on (BDA style guide)."
                ),
            ))
    cascade = _cascade_for(root)
    for elem, words in _running_units(root, cascade, LONG_PASSAGE_WORDS):
        if id(elem) in reported or not _mostly_capitals(words):
            continue
        if any(id(a) in reported for a in _ancestors(elem)):
            continue
        findings.append(Finding(
            rule="body-text-all-caps-long",
            line=elem.line,
            message=(
                f"<{elem.tag}> {_excerpt(words)} is typed in capitals: they take away the "
                "word shapes dyslexic readers lean on. Write it in sentence case (BDA style guide)."
            ),
        ))
    return findings


def _ancestors(elem: Element) -> Iterator[Element]:
    """Every ancestor of ``elem``, nearest first, the synthetic root excluded."""
    current = elem.parent
    while current is not None and current.tag != "root":
        yield current
        current = current.parent


def check_reading_leading(root: Element) -> list[Finding]:
    """Rule ``body-text-leading-tight``: line height under 1.5 on running text.

    WCAG 1.4.8 (AAA) asks for line spacing of at least space-and-a-half within
    paragraphs, and the BDA style guide for 1.5: lines set closer crowd one
    another, and a reader who struggles to hold their place jumps lines.

    Read from ``leading-*`` utilities (on the element or inherited), ``style``
    and ``<style>`` line heights, and the line height a Tailwind ``text-*``
    size brings with it — ``text-sm`` is 14px on a 20px line, which is 1.43,
    and ``text-xs`` and ``text-xl`` are under 1.5 too. That last case is a
    property of Tailwind's default theme: a project that redefines its font
    sizes in ``tailwind.config.js`` is judged on the defaults, because the
    config is not read. Display type is exempt, as for the tracking rule.
    """
    cascade = _cascade_for(root)
    findings: list[Finding] = []
    for elem, words in _running_units(root, cascade, LONG_PASSAGE_WORDS):
        for bp in range(len(_BREAKPOINTS)):
            resolved = cascade.line_height_ratio(elem, bp)
            if resolved is None:
                continue  # nothing set: the browser default for body text applies
            ratio, setter = resolved
            if ratio < MIN_LINE_HEIGHT - 1e-6:
                where = "" if setter is elem or setter is None else f" (set on <{setter.tag}> line {setter.line})"
                findings.append(Finding(
                    rule="body-text-leading-tight",
                    line=elem.line,
                    message=(
                        f"<{elem.tag}> {_excerpt(words)} has a line height of {ratio:.2f}{where}"
                        f"{_at(bp)}: under 1.5, lines crowd each other and a reader jumps lines "
                        "(WCAG 1.4.8, BDA style guide). Add leading-normal or leading-relaxed; "
                        "note that Tailwind's text-xs, text-sm and text-xl bring a line height "
                        "under 1.5 with them."
                    ),
                ))
                break
    return findings


def _own_width_px(cascade: _Cascade, elem: Element, bp: int) -> tuple[str, float] | None:
    """A width limit ``elem`` sets itself: ("max", px), ("fraction", f), or ("none", 0).

    ``("none", 0)`` is an explicit "no limit" (``max-w-none``, ``max-w-full``
    with nothing narrower), returned so the caller keeps climbing.
    """
    font = cascade.font_px(elem, bp)
    for source in ("inline", "tailwind", "css"):
        best: tuple[int, tuple[str, float]] | None = None
        if source == "inline":
            decls = _css_decls(elem.attrs.get("style", ""))
            for prop in ("max-width", "width"):
                if prop in decls:
                    px = _length_px(str(decls[prop]), font)
                    if px is not None:
                        return "max", px
                    if str(decls[prop]).endswith("%"):
                        try:
                            return "fraction", float(str(decls[prop])[:-1]) / 100.0
                        except ValueError:
                            pass
            continue
        if source == "tailwind":
            for at, base in _utilities(elem):
                if at > bp:
                    continue
                hit = _tw_width(base, font, bp)
                if hit is not None and (best is None or at >= best[0]):
                    best = (at, hit)
            if best is not None:
                return best[1]
            continue
        for rule in cascade.rules:
            for prop in ("max-width", "width"):
                if prop in rule.decls and _selector_matches(elem, rule.selector):
                    px = _length_px(str(rule.decls[prop]), font)
                    if px is not None:
                        return "max", px
    return None


def _tw_width(base: str, font: float, bp: int) -> tuple[str, float] | None:
    """The width limit one Tailwind utility sets, in the shape of :func:`_own_width_px`."""
    if base == "container":
        return ("max", _BP_MIN_PX[bp]) if bp > 0 else ("none", 0.0)
    if base.startswith("max-w-"):
        key = base[len("max-w-"):]
        if key in _MAX_W_REM:
            return "max", _MAX_W_REM[key] * 16.0
        if key == "prose":
            return "max", 65 * AVG_CHAR_EM * font
        if key.startswith("screen-") and key[len("screen-"):] in _SCREEN_PX:
            return "max", _SCREEN_PX[key[len("screen-"):]]
        if key in ("none", "full", "screen"):
            return "none", 0.0
        if key.startswith("[") and key.endswith("]"):
            px = _length_px(key[1:-1], font)
            return ("max", px) if px is not None else None
        return None
    match = _FRACTION_RE.match(base)
    if match is not None and int(match.group(2)):
        return "fraction", int(match.group(1)) / int(match.group(2))
    if base.startswith("w-"):
        key = base[2:]
        if _is_ascii_int(key):
            return "max", int(key) * 4.0
        if key.startswith("[") and key.endswith("]"):
            px = _length_px(key[1:-1], font)
            return ("max", px) if px is not None else None
    return None


def _padding_px(elem: Element, bp: int) -> float:
    """Horizontal padding a Tailwind ``p-*`` / ``px-*`` takes out of the width."""
    total = 0.0
    best_at = -1
    for at, base in _utilities(elem):
        match = re.fullmatch(r"p[xlr]?-(\d+(?:\.\d+)?)", base)
        if match is None or at > bp or at < best_at:
            continue
        side = 1 if base[1] in "lr" else 2
        best_at = at
        total = float(match.group(1)) * 4.0 * side
    return total


def _grid_columns(elem: Element, bp: int) -> int | None:
    """Columns of a ``grid-cols-N`` / ``columns-N`` at ``bp``; 1 when it is one column."""
    best: tuple[int, int] | None = None
    for at, base in _utilities(elem):
        match = re.fullmatch(r"(?:grid-cols|columns)-(\d+)", base)
        if match is None or at > bp:
            continue
        if best is None or at >= best[0]:
            best = (at, int(match.group(1)))
    return best[1] if best else None


def _span(elem: Element, columns: int, bp: int) -> int:
    """How many grid columns ``elem`` spans at ``bp``."""
    best: tuple[int, int] | None = None
    for at, base in _utilities(elem):
        if at > bp:
            continue
        if base == "col-span-full":
            value = columns
        else:
            match = re.fullmatch(r"col-span-(\d+)", base)
            if match is None:
                continue
            value = int(match.group(1))
        if best is None or at >= best[0]:
            best = (at, value)
    return min(best[1], columns) if best else 1


def _flex_row(elem: Element, bp: int) -> bool:
    """Whether ``elem`` lays several children side by side in a flex row at ``bp``."""
    display: tuple[int, str] | None = None
    direction: tuple[int, str] | None = None
    for at, base in _utilities(elem):
        if at > bp:
            continue
        if base in ("flex", "inline-flex", "block", "grid", "hidden", "inline-block"):
            if display is None or at >= display[0]:
                display = (at, base)
        if base in ("flex-row", "flex-col", "flex-row-reverse", "flex-col-reverse"):
            if direction is None or at >= direction[0]:
                direction = (at, base)
    if display is None or display[1] not in ("flex", "inline-flex"):
        return False
    if direction is not None and direction[1].startswith("flex-col"):
        return False
    return sum(1 for c in elem.children if c.tag not in _NON_PROSE_TAGS) >= 2


def _line_chars(cascade: _Cascade, elem: Element, bp: int) -> float | None:
    """The longest line ``elem`` can set at ``bp``, in characters.

    ``None`` when the width cannot be decided from source (a flex row shares
    it out by content). ``inf`` when nothing on the page bounds it at 2xl and
    the page's widths are all visible.
    """
    font = cascade.font_px(elem, bp)
    factor = 1.0
    padding = 0.0
    child: Element | None = None
    current: Element | None = elem
    viewport = _BP_VIEWPORT_MAX_PX[bp]
    while current is not None and current.tag != "root":
        if child is not None:
            columns = _grid_columns(current, bp)
            if columns and columns > 1:
                factor *= _span(child, columns, bp) / columns
            elif _flex_row(current, bp):
                return None
        padding += _padding_px(current, bp)
        width = _own_width_px(cascade, current, bp)
        if width is not None:
            kind, value = width
            if kind == "fraction":
                factor *= value
            elif kind == "max":
                limit = value if viewport is None else min(value, viewport)
                px = max(limit - padding, 0.0) * factor
                return px / (AVG_CHAR_EM * font)
        child = current
        current = current.parent
    if not cascade.widths_visible:
        return None  # a linked stylesheet may bound it; not provable from here
    if viewport is None:
        return float("inf")
    return max(viewport - padding, 0.0) * factor / (AVG_CHAR_EM * font)


def check_reading_line_length(root: Element) -> list[Finding]:
    """Rule ``body-text-line-too-long``: lines over 80 characters.

    WCAG 1.4.8 (AAA): "width is no more than 80 characters or glyphs". The BDA
    style guide asks for 60 to 70. A long line makes the return sweep to the
    start of the next one long too, and that sweep is where a reader who
    struggles to track lines loses their place.

    The width is worked out from source at each Tailwind breakpoint: the
    nearest ``max-w-*`` / ``w-*`` / ``container`` (or ``max-width`` in a
    ``style``), the screen width the breakpoint allows, padding taken off,
    divided by the ``grid-cols-N`` / ``columns-N`` crossed on the way, then
    turned into characters at :data:`AVG_CHAR_EM` per character of the
    element's font size. A ``max-w-prose`` (65ch) passes; ``max-w-3xl`` of
    16px text (96 characters) does not.

    **Known limits**: a flex row shares its width by content, so text inside
    one is not judged; a page that links a stylesheet may bound its text
    there, so "no limit at all" is only reported on a page whose styles are
    all in its own markup; gaps between grid columns are not subtracted, and
    an average character width is an estimate, chosen at the wide end so the
    rule errs quiet.
    """
    cascade = _cascade_for(root)
    findings: list[Finding] = []
    for elem, words in _running_units(root, cascade, 1):
        if len(" ".join(words)) <= MAX_LINE_CHARS:
            continue  # a passage shorter than a line cannot set a long one
        widths = [_line_chars(cascade, elem, bp) for bp in range(len(_BREAKPOINTS))]
        over = [bp for bp, chars in enumerate(widths) if chars is not None and chars > MAX_LINE_CHARS + 0.5]
        if not over:
            continue
        worst = max(widths[bp] or 0.0 for bp in over)
        measure = (
            "no width limit" if worst == float("inf")
            else f"lines of up to about {worst:.0f} characters"
        )
        findings.append(Finding(
            rule="body-text-line-too-long",
            line=elem.line,
            message=(
                f"<{elem.tag}> {_excerpt(words)} has {measure}{_at(over[0])}: past 80 the eye "
                "loses the next line on the way back (WCAG 1.4.8; the BDA asks 60 to 70). "
                "Bound the text with max-w-prose or max-w-[70ch]."
            ),
        ))
    return findings


def _is_link_like(elem: Element) -> bool:
    """A link, or a control a reader expects to look clickable."""
    return (
        elem.tag in ("a", "button", "summary")
        or elem.attrs.get("role", "") in ("link", "button", "tab", "menuitem")
        or "onclick" in elem.attrs
    )


def check_reading_underline(root: Element) -> list[Finding]:
    """Rule ``text-underline-not-link``: underlined text that is not a link.

    On the web an underline promises a link, so underlined plain text is a
    false promise to every reader. For a dyslexic reader it also costs
    reading: the BDA style guide asks to "avoid underlining and italics: these
    tend to make the text appear to run together", since the rule cuts through
    the descenders. Reported for a Tailwind ``underline`` at rest (not
    ``hover:underline``), a ``text-decoration: underline`` and a ``<u>``, when
    neither the element nor an ancestor is a link or a control and it holds
    no link. ``<abbr>`` keeps its dotted underline: that one is the browser's,
    and it means "there is an expansion here".
    """
    cascade = _cascade_for(root)
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag == "abbr" or _is_link_like(elem) or not _shown(elem):
            continue
        if not any(
            cascade.own(elem, "text-decoration", bp) == "underline"
            for bp in range(len(_BREAKPOINTS))
        ):
            continue
        if any(_is_link_like(a) for a in _ancestors(elem)):
            continue
        if any(_is_link_like(d) for d in walk(elem)):
            continue
        words = _words(elem, lambda child: False)
        if not words:
            continue
        findings.append(Finding(
            rule="text-underline-not-link",
            line=elem.line,
            message=(
                f"<{elem.tag}> {_excerpt(words)} is underlined but is not a link: readers "
                "will try to click it, and the line runs through the letters. Use bold "
                "for emphasis (BDA style guide)."
            ),
        ))
    return findings


#: One cascade per parsed page, shared by the seven reading rules. Keyed by
#: the root's identity and holding the root itself, so an id is never reused
#: for another page while its entry is alive.
_CASCADES: dict[int, tuple[Element, _Cascade]] = {}


def _cascade_for(root: Element) -> _Cascade:
    """The cascade of this page, built on first use."""
    entry = _CASCADES.get(id(root))
    if entry is None or entry[0] is not root:
        if len(_CASCADES) > 8:
            _CASCADES.clear()
        entry = (root, _Cascade(root))
        _CASCADES[id(root)] = entry
    return entry[1]


# Registered rules — declaring them in a list makes ``--ignore`` cheap.

def check_media_alternatives(root: Element) -> list[Finding]:
    """
    Rules ``video-missing-captions``, ``audio-missing-transcript``,
    ``track-missing-srclang`` and ``media-missing-controls``.

    WCAG 1.2 (Time-based Media) is the one success-criterion family no other
    rule here touches, and it is the family that locks a Deaf or
    hard-of-hearing visitor out of a page entirely rather than merely making it
    awkward. A ``<video>`` with no caption track is not a degraded experience;
    it is no experience.

    What this can and cannot see: a static linter can tell that a caption track
    is *declared*, never that its text is correct or synchronised. It reports
    the absence, which is the failure it can prove.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag not in ("video", "audio"):
            continue

        # A media element handed to a script (no controls, no autoplay) is
        # usually decorative background; requiring captions on a silent
        # looping hero video would be noise. Sound is what triggers WCAG 1.2.
        decorative = (
            elem.tag == "video"
            and "muted" in elem.attrs
            and "controls" not in elem.attrs
        )

        tracks = [d for d in walk(elem) if d.tag == "track"]
        kinds = {t.attrs.get("kind", "subtitles").strip().lower() for t in tracks}

        if elem.tag == "video" and not decorative and not (kinds & {"captions", "subtitles"}):
            findings.append(Finding(
                rule="video-missing-captions",
                line=elem.line,
                message=(
                    '<video> has no <track kind="captions">. WCAG 1.2.2 (level A): '
                    "prerecorded video with audio needs captions."
                ),
            ))

        if elem.tag == "audio" and not accessible_name(elem) and not tracks:
            findings.append(Finding(
                rule="audio-missing-transcript",
                line=elem.line,
                message=(
                    "<audio> has no caption track and no accessible name pointing at a "
                    "transcript. WCAG 1.2.1 (level A): prerecorded audio needs a text alternative."
                ),
            ))

        # ``controls`` is not itself a WCAG criterion, but a media element with
        # neither controls nor a scripted alternative cannot be operated from
        # the keyboard at all, which is 2.1.1.
        if "controls" not in elem.attrs and not decorative:
            findings.append(Finding(
                rule="media-missing-controls",
                line=elem.line,
                message=(
                    f"<{elem.tag}> has no controls attribute: nothing to operate from the "
                    "keyboard. WCAG 2.1.1 (level A)."
                ),
            ))

        for track in tracks:
            if not track.attrs.get("srclang", "").strip():
                findings.append(Finding(
                    rule="track-missing-srclang",
                    line=track.line,
                    message=(
                        "<track> missing srclang: assistive technology cannot tell which "
                        "language the captions are in."
                    ),
                ))
    return findings


def check_media_autoplay(root: Element) -> list[Finding]:
    """
    Rule ``media-autoplay-sound``.

    Audio that starts by itself and runs past three seconds masks a screen
    reader's own speech — the user cannot hear the tool they navigate with,
    and on many pages cannot find the control to stop it either. WCAG 1.4.2
    (level A) requires a pause or stop mechanism; ``muted`` satisfies it
    outright, so only unmuted autoplay is reported.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag not in ("video", "audio"):
            continue
        if "autoplay" in elem.attrs and "muted" not in elem.attrs:
            findings.append(Finding(
                rule="media-autoplay-sound",
                line=elem.line,
                message=(
                    f"<{elem.tag} autoplay> without muted: sound starts on its own and "
                    "masks a screen reader. WCAG 1.4.2 (level A) — add muted, or a stop control."
                ),
            ))
    return findings


# ── Vercel Web Interface Guidelines ──────────────────────────────────────
#
# The rules below come from the Vercel Web Interface Guidelines
# (https://github.com/vercel-labs/web-interface-guidelines, snapshot pinned
# by SHA-256 d246b026…). Only the guidelines a static read of the source can
# decide are here; each one stays silent where the source leaves a doubt:
# a rule that fires on correct markup gets switched off and protects nobody.
# ``references/lint-rules.md`` lists the guidelines left to a browser or a
# person.

#: Native controls: a keyboard reaches them and activates them unaided.
_NATIVE_CONTROLS: frozenset[str] = frozenset({
    "a", "button", "input", "select", "textarea", "summary", "label",
    "option", "details", "area", "audio", "video",
})


def _document_style_text(root: Element) -> list[tuple[int, str]]:
    """Every ``<style>`` block of the page, as (line of the tag, CSS text).

    Comments become as many newlines as they held, so an offset in the text
    still counts the source lines below the tag.
    """
    blocks: list[tuple[int, str]] = []
    for elem in walk(root):
        if elem.tag == "style":
            css = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group().count("\n"), elem.text, flags=re.S)
            blocks.append((elem.line, css))
    return blocks


def _links_a_stylesheet(root: Element) -> bool:
    """Whether the page loads CSS this linter cannot read."""
    return any(
        elem.tag == "link" and "stylesheet" in elem.attrs.get("rel", "").lower().split()
        for elem in walk(root)
    )


def _all_css(root: Element) -> str:
    """The page's CSS visible to a static read: ``<style>`` blocks and ``style`` attributes."""
    parts = [css for _, css in _document_style_text(root)]
    parts.extend(elem.attrs.get("style", "") for elem in walk(root))
    return "\n".join(parts)


def _class_tokens(root: Element) -> Iterator[tuple[Element, list[str], str]]:
    """Every class token of the page, as (element, variants, base utility)."""
    for elem in walk(root):
        for token in elem.attrs.get("class", "").split():
            *variants, base = token.split(":")
            yield elem, variants, base


def _first_element(root: Element, tags: tuple[str, ...]) -> Element | None:
    """The first element of the page whose tag is one of ``tags``."""
    return next((elem for elem in walk(root) if elem.tag in tags), None)


def _is_full_document(root: Element) -> bool:
    """A whole page, not a fragment: page-level rules ask nothing of a fragment."""
    return any(elem.tag in ("html", "body") for elem in walk(root))


def check_viewport_zoom(root: Element) -> list[Finding]:
    """Rule ``viewport-zoom-disabled``: the viewport must let a visitor zoom.

    Source: Vercel Web Interface Guidelines, anti-pattern "``user-scalable=no``
    or ``maximum-scale=1`` disabling zoom"; WCAG 2.2 SC 1.4.4 Resize Text (AA).
    A ``maximum-scale`` of 2 or more is left alone: it still allows the 200 %
    that 1.4.4 asks for, which is the threshold axe-core uses too.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag != "meta" or elem.attrs.get("name", "").strip().lower() != "viewport":
            continue
        settings: dict[str, str] = {}
        for part in re.split(r"[,;]", elem.attrs.get("content", "")):
            key, _, value = part.partition("=")
            settings[key.strip().lower()] = value.strip().lower()
        blocked = settings.get("user-scalable") in {"no", "0"}
        try:
            capped = "maximum-scale" in settings and float(settings["maximum-scale"]) < 2.0
        except ValueError:
            capped = False
        if blocked or capped:
            findings.append(Finding(
                rule="viewport-zoom-disabled",
                line=elem.line,
                message=(
                    '<meta name="viewport"> stops the visitor from zooming. Remove '
                    "user-scalable=no and any maximum-scale under 2. WCAG 1.4.4 (level AA)."
                ),
            ))
    return findings


#: A Tailwind utility that removes the browser's focus outline.
_OUTLINE_REMOVED_BASES: frozenset[str] = frozenset({"outline-none", "outline-0"})
#: Variants under which a utility draws a focus indicator.
_FOCUS_VARIANTS_RE: re.Pattern[str] = re.compile(r"(?:^|-)focus(?:-visible|-within)?$")
#: A CSS declaration that removes the outline.
_CSS_OUTLINE_NONE_RE: re.Pattern[str] = re.compile(r"(?<![-\w])outline\s*:\s*(?:none|0(?:px)?)\s*(?:!important)?\s*(?:;|$)", re.I)
#: A CSS declaration that draws an indicator in place of the outline.
_CSS_FOCUS_DRAW_RE: re.Pattern[str] = re.compile(
    r"(?<![-\w])(?:outline\s*:(?!\s*(?:none|0(?:px)?)\s*(?:[;}!]|$))|outline-(?:style|width|color)\s*:|box-shadow\s*:|border(?:-[a-z]+)?\s*:|background(?:-color)?\s*:|text-decoration\s*:)",
    re.I,
)


def _css_draws_focus(css: str) -> bool:
    """Whether some ``:focus`` or ``:focus-visible`` rule of this CSS draws an indicator."""
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if ":focus" in selector and _CSS_FOCUS_DRAW_RE.search(body):
            return True
    return False


def check_focus_outline_removed(root: Element) -> list[Finding]:
    """Rule ``focus-outline-removed``: no outline removed without a replacement.

    Source: Vercel Web Interface Guidelines, "Never ``outline-none`` /
    ``outline: none`` without focus replacement"; WCAG 2.2 SC 2.4.7 Focus
    Visible (AA). Two forms are read.

    * A Tailwind ``outline-none`` or ``outline-0`` on a control a keyboard
      reaches, with no utility under a ``focus:``, ``focus-visible:`` or
      ``focus-within:`` variant that draws something else (a ring, a border,
      a shadow, a background).
    * A CSS rule that sets ``outline: none`` on a selector a focused control
      matches, when no ``:focus`` rule of the page draws an indicator. The
      ``:focus:not(:focus-visible)`` form is correct and left alone.

    A ``:focus`` rule anywhere in the page's ``<style>`` blocks that draws an
    indicator silences the Tailwind form too: a global replacement is a
    legitimate design.
    """
    findings: list[Finding] = []
    css_text = "\n".join(css for _, css in _document_style_text(root))
    page_draws = _css_draws_focus(css_text)
    if not page_draws:
        for elem in walk(root):
            if not (elem.tag in _FOCUSABLE_TAGS or elem.attrs.get("tabindex", "").strip() not in ("", "-1")):
                continue
            if not _is_focusable(elem) or elem.attrs.get("type", "").lower() == "hidden":
                continue
            tokens = [t.split(":") for t in elem.attrs.get("class", "").split()]
            removes = any(
                t[-1] in _OUTLINE_REMOVED_BASES and all(v in ("focus", "focus-visible") or not _FOCUS_VARIANTS_RE.search(v) for v in t[:-1])
                for t in tokens
            )
            if not removes:
                continue
            replaced = any(
                t[-1] not in _OUTLINE_REMOVED_BASES and any(_FOCUS_VARIANTS_RE.search(v) for v in t[:-1])
                for t in tokens
            )
            if not replaced:
                findings.append(Finding(
                    rule="focus-outline-removed",
                    line=elem.line,
                    message=(
                        f"<{elem.tag}> removes its focus outline and draws nothing in its "
                        "place: a keyboard user cannot see where they are. Add "
                        "focus-visible:ring-2 (or another focus-visible: indicator). "
                        "WCAG 2.4.7 (level AA)."
                    ),
                ))
        for line, css in _document_style_text(root):
            for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
                selector, body = match.group(1).strip(), match.group(2)
                if not _CSS_OUTLINE_NONE_RE.search(body):
                    continue
                if ":not(:focus-visible)" in selector.replace(" ", ""):
                    continue
                if _CSS_FOCUS_DRAW_RE.search(body) and ":focus" in selector:
                    continue
                # Only a selector that matches a focused control: a :focus
                # selector, or a bare element / universal selector for one.
                bare = re.fullmatch(r"(?:\s*(?:\*|a|button|input|select|textarea|summary|\[tabindex[^\]]*\])\s*,?)+", selector)
                if ":focus" not in selector and not bare:
                    continue
                findings.append(Finding(
                    rule="focus-outline-removed",
                    line=line + css[: match.start(2)].count("\n"),
                    message=(
                        f"CSS `{selector[:60]}` sets outline: none and no :focus rule of "
                        "the page draws an indicator. Keep the outline, or add a "
                        ":focus-visible rule with an outline or a box-shadow. "
                        "WCAG 2.4.7 (level AA)."
                    ),
                ))
    return findings


_PASTE_BLOCK_RE: re.Pattern[str] = re.compile(r"preventDefault|return\s+false", re.I)


def check_paste_blocked(root: Element) -> list[Finding]:
    """Rule ``input-paste-blocked``: a field must accept paste.

    Source: Vercel Web Interface Guidelines, "Never block paste (``onPaste`` +
    ``preventDefault``)"; WCAG 2.2 SC 3.3.8 Accessible Authentication
    (Minimum) (AA), whose understanding document names paste-blocking as a
    failure: a password manager and a person who cannot memorise a code both
    rely on it. Only an inline ``onpaste`` handler is read; a listener added
    from a script is out of a static read's reach.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        handler = elem.attrs.get("onpaste", "")
        if handler and _PASTE_BLOCK_RE.search(handler):
            findings.append(Finding(
                rule="input-paste-blocked",
                line=elem.line,
                message=(
                    f"<{elem.tag} onpaste> cancels paste: a password manager and a visitor "
                    "who copies a code are both locked out. Remove the handler. "
                    "WCAG 3.3.8 (level AA)."
                ),
            ))
    return findings


#: A field's ``name`` or ``id`` that asks for a fact about the visitor, mapped
#: to the ``autocomplete`` token that names it (WCAG 1.3.5, HTML spec §4.10.18.7).
_PERSONAL_FIELDS: dict[str, str] = {
    "email": "email", "e-mail": "email", "mail": "email", "courriel": "email",
    "tel": "tel", "phone": "tel", "telephone": "tel", "mobile": "tel",
    "name": "name", "fullname": "name", "full-name": "name", "nom-complet": "name",
    "firstname": "given-name", "first-name": "given-name", "given-name": "given-name",
    "prenom": "given-name", "lastname": "family-name", "last-name": "family-name",
    "family-name": "family-name", "surname": "family-name",
    "username": "username", "login": "username",
    "address": "street-address", "street-address": "street-address", "adresse": "street-address",
    "city": "address-level2", "ville": "address-level2",
    "zip": "postal-code", "zipcode": "postal-code", "postcode": "postal-code",
    "postal-code": "postal-code", "code-postal": "postal-code",
    "country": "country-name", "pays": "country-name",
    "organization": "organization", "company": "organization", "societe": "organization",
}
_PERSONAL_TYPES: dict[str, str] = {
    "email": "email", "tel": "tel", "password": "current-password",
}


def _field_key(elem: Element) -> str:
    """The field's ``name`` (else ``id``), folded to compare with :data:`_PERSONAL_FIELDS`."""
    raw = elem.attrs.get("name", "") or elem.attrs.get("id", "")
    folded = raw.strip().lower().replace("_", "-").replace("é", "e")
    return folded


def check_input_autocomplete(root: Element) -> list[Finding]:
    """Rule ``input-missing-autocomplete``: a field about the visitor names its purpose.

    Source: Vercel Web Interface Guidelines, "Inputs need ``autocomplete`` and
    meaningful ``name``"; WCAG 2.2 SC 1.3.5 Identify Input Purpose (AA). The
    rule fires only where the purpose is certain: an ``email``, ``tel`` or
    ``password`` field, or a ``name`` / ``id`` from a closed list (email,
    phone, given name, postal code…). A search box, a comment field or a
    field with any ``autocomplete`` value, ``off`` included, is left alone.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag != "input" or "autocomplete" in elem.attrs:
            continue
        if "readonly" in elem.attrs or "disabled" in elem.attrs:
            continue
        kind = elem.attrs.get("type", "text").strip().lower() or "text"
        token = _PERSONAL_TYPES.get(kind)
        if token is None and kind == "text":
            token = _PERSONAL_FIELDS.get(_field_key(elem))
        if token is None:
            continue
        findings.append(Finding(
            rule="input-missing-autocomplete",
            line=elem.line,
            message=(
                f'<input type="{kind}"> asks for a fact about the visitor without naming it: '
                f'add autocomplete="{token}" so the browser fills it and assistive '
                "technology knows its purpose. WCAG 1.3.5 (level AA)."
            ),
        ))
    return findings


#: The input type a field's purpose calls for.
_TYPE_FOR_PURPOSE: dict[str, str] = {
    "email": "email", "e-mail": "email", "courriel": "email",
    "tel": "tel", "phone": "tel", "telephone": "tel", "mobile": "tel",
    "tel-national": "tel", "url": "url", "website": "url", "site-web": "url",
}


def check_input_type_generic(root: Element) -> list[Finding]:
    """Rule ``input-type-generic``: an e-mail, phone or URL field uses its own type.

    Source: Vercel Web Interface Guidelines, "Use correct ``type``
    (``email``, ``tel``, ``url``, ``number``) and ``inputmode``". The type
    brings up the matching on-screen keyboard and the browser's own check;
    for a visitor typing with one finger or a switch, the ``@`` key on the
    first screen is the difference. Fires on ``type="text"`` (or no type)
    when the ``autocomplete`` token, the ``name`` or the ``id`` says e-mail,
    telephone or URL with no ``inputmode`` saying the same.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag != "input":
            continue
        kind = elem.attrs.get("type", "text").strip().lower() or "text"
        if kind != "text":
            continue
        tokens = elem.attrs.get("autocomplete", "").strip().lower().split()
        wanted = _TYPE_FOR_PURPOSE.get(tokens[-1]) if tokens else None
        if wanted is None:
            wanted = _TYPE_FOR_PURPOSE.get(_field_key(elem))
        if wanted is None:
            continue
        if elem.attrs.get("inputmode", "").strip().lower() == wanted:
            continue
        article = "an" if wanted == "email" else "a"
        findings.append(Finding(
            rule="input-type-generic",
            line=elem.line,
            message=(
                f'<input type="text"> collects {article} {wanted} value: use type="{wanted}" for '
                "the matching on-screen keyboard and the browser's own check."
            ),
        ))
    return findings


def _svg_is_named(svg: Element) -> bool:
    """An ``<svg>`` that carries its own name."""
    if svg.attrs.get("aria-label", "").strip() or svg.attrs.get("aria-labelledby", "").strip():
        return True
    return any(d.tag == "title" and d.text.strip() for d in walk(svg))


def check_icon_control_unnamed(root: Element) -> list[Finding]:
    """Rule ``icon-control-unnamed``: an icon-only button or link needs a name.

    Source: Vercel Web Interface Guidelines, "Icon-only buttons need
    ``aria-label``"; WCAG 2.2 SC 4.1.2 Name, Role, Value (A) and, for a link,
    2.4.4 Link Purpose (A). ``button-empty`` and ``a-empty`` accept any
    control that holds an ``<svg>`` or an ``<img>``; this rule looks inside.
    It fires when the control has no text, no ``aria-label`` or
    ``aria-labelledby``, no ``title``, every ``<img>`` in it has ``alt=""``
    and no ``<svg>`` in it has a ``<title>`` or a label. An ``<img>`` with no
    ``alt`` at all is left to ``img-missing-alt``.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag not in ("button", "a") or (elem.tag == "a" and "href" not in elem.attrs):
            continue
        if accessible_name(elem):
            continue
        imgs = [d for d in walk(elem) if d.tag == "img"]
        svgs = [d for d in walk(elem) if d.tag == "svg"]
        if not imgs and not svgs:
            continue  # button-empty / a-empty report it
        if any("alt" not in i.attrs or i.attrs["alt"].strip() for i in imgs):
            continue
        if any(_svg_is_named(s) for s in svgs):
            continue
        findings.append(Finding(
            rule="icon-control-unnamed",
            line=elem.line,
            message=(
                f"<{elem.tag}> shows only an icon and has no name: a screen reader says "
                f'"{"button" if elem.tag == "button" else "link"}" and nothing else. '
                'Add aria-label="…" naming the action. WCAG 4.1.2 (level A).'
            ),
        ))
    return findings


_KEY_HANDLERS: tuple[str, ...] = ("onkeydown", "onkeyup", "onkeypress")


def check_onclick_keyboard(root: Element) -> list[Finding]:
    """Rule ``onclick-missing-keyboard``: a click handler needs a keyboard twin.

    Source: Vercel Web Interface Guidelines, "Interactive elements need
    keyboard handlers (``onKeyDown``/``onKeyUp``)"; WCAG 2.2 SC 2.1.1
    Keyboard (A). A native control (``button``, ``a``, ``input``…) turns
    Enter or Space into a click by itself and is exempt. A ``<div>`` or a
    ``<span>`` without ``role`` and ``tabindex`` is ``div-onclick``'s case.
    What is left: a ``role="button"`` element with ``tabindex`` but no key
    handler; any other element (``li``, ``td``, ``img``…) with an inline
    ``onclick``. A container holding a native control is delegating the
    click to it and is left alone, as are ``<html>`` and ``<body>``.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        if "onclick" not in elem.attrs or elem.tag in _NATIVE_CONTROLS or elem.tag in ("html", "body"):
            continue
        if any(handler in elem.attrs for handler in _KEY_HANDLERS):
            continue
        if elem.tag in ("div", "span") and not (
            elem.attrs.get("role", "") == "button" and "tabindex" in elem.attrs
        ):
            continue  # div-onclick
        if any(d.tag in _NATIVE_CONTROLS for d in walk(elem)):
            continue  # event delegation to a real control
        if any(a.tag in ("a", "button") for a in _ancestors(elem)):
            continue
        findings.append(Finding(
            rule="onclick-missing-keyboard",
            line=elem.line,
            message=(
                f"<{elem.tag} onclick> answers the mouse only: Enter and Space do nothing. "
                "Use a <button>, or add tabindex=\"0\", a role and an onkeydown handler. "
                "WCAG 2.1.1 (level A)."
            ),
        ))
    return findings


def check_label_target(root: Element) -> list[Finding]:
    """Rule ``label-for-missing-target``: ``<label for>`` points at a real field.

    Source: Vercel Web Interface Guidelines, "Labels clickable (``htmlFor`` or
    wrapping control)"; WCAG 2.2 SC 1.3.1 Info and Relationships (A). A
    ``for`` naming an id the page does not hold labels nothing: the field
    stays unnamed and a click on the words does nothing. Only a whole page is
    read, since a fragment's fields often live in another file.
    """
    findings: list[Finding] = []
    if not _is_full_document(root):
        return findings
    ids = {elem.attrs["id"].strip() for elem in walk(root) if elem.attrs.get("id", "").strip()}
    for elem in walk(root):
        target = elem.attrs.get("for", "").strip() if elem.tag == "label" else ""
        if target and target not in ids:
            findings.append(Finding(
                rule="label-for-missing-target",
                line=elem.line,
                message=(
                    f'<label for="{target}"> names no element of the page: it labels nothing. '
                    "Give the field that id, or wrap the field in the label. WCAG 1.3.1 (level A)."
                ),
            ))
    return findings


_NAVIGATES_RE: re.Pattern[str] = re.compile(
    r"\blocation(?:\.href)?\s*=(?!=)|\blocation\.(?:assign|replace)\s*\(|\bwindow\.open\s*\("
)


def check_button_navigates(root: Element) -> list[Finding]:
    """Rule ``button-navigates``: a control that changes page is a link.

    Source: Vercel Web Interface Guidelines, anti-pattern "Inline ``onClick``
    navigation without ``<a>``" and "Links use ``<a>``/``<Link>`` (Cmd/Ctrl+click,
    middle-click support)". A ``<button onclick="location.href=…">`` is
    announced as a button, opens in no new tab and shows no address. Only an
    inline handler that assigns ``location`` or calls ``window.open`` is read.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag == "a":
            continue
        if _NAVIGATES_RE.search(elem.attrs.get("onclick", "")):
            findings.append(Finding(
                rule="button-navigates",
                line=elem.line,
                message=(
                    f"<{elem.tag} onclick> changes page: use <a href> instead, so that "
                    "Ctrl/Cmd-click, middle-click and the address preview work and a "
                    'screen reader announces "link".'
                ),
            ))
    return findings


#: Languages written right to left (primary subtag).
_RTL_LANGS: frozenset[str] = frozenset({
    "ar", "arc", "ckb", "dv", "fa", "he", "iw", "ks", "ku", "ps", "sd", "syr", "ug", "ur", "yi",
})


def check_rtl_dir(root: Element) -> list[Finding]:
    """Rule ``lang-rtl-missing-dir``: right-to-left text declares its direction.

    Source: Vercel Web Interface Guidelines, "Locale & i18n"; WCAG 2.2 SC
    1.3.2 Meaningful Sequence (A) and W3C technique H56 (``dir`` for inline
    text direction). ``lang="ar"`` changes the voice of a screen reader, not
    the direction of the line: without ``dir="rtl"`` on the element or an
    ancestor, punctuation and numbers land on the wrong side.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        primary = elem.attrs.get("lang", "").strip().lower().split("-")[0]
        if primary not in _RTL_LANGS:
            continue
        if "dir" in elem.attrs or any("dir" in a.attrs for a in _ancestors(elem)) or elem.tag == "bdi":
            continue
        findings.append(Finding(
            rule="lang-rtl-missing-dir",
            line=elem.line,
            message=(
                f'<{elem.tag} lang="{elem.attrs["lang"].strip()}"> is a right-to-left '
                'language with no dir: add dir="rtl" (or dir="auto"). WCAG 1.3.2 (level A).'
            ),
        ))
    return findings


def check_bypass(root: Element) -> list[Finding]:
    """Rule ``page-missing-bypass``: a page with navigation offers a way past it.

    Source: Vercel Web Interface Guidelines, "include skip link for main
    content"; WCAG 2.2 SC 2.4.1 Bypass Blocks (A). WCAG accepts a ``<main>``
    landmark as the bypass (technique ARIA11), so the rule fires only when the
    page has a ``<nav>`` or ``<header>``, no ``<main>`` or ``role="main"``,
    and no in-page link before its first ``<nav>``.
    """
    if not _is_full_document(root):
        return []
    elems = list(walk(root))
    if any(e.tag == "main" or e.attrs.get("role", "") == "main" for e in elems):
        return []
    first_nav = next((i for i, e in enumerate(elems) if e.tag in ("nav", "header")), None)
    if first_nav is None:
        return []
    if any(
        e.tag == "a" and e.attrs.get("href", "").startswith("#") and len(e.attrs["href"]) > 1
        for e in elems[:first_nav + 1] + [d for d in walk(elems[first_nav])]
    ):
        return []
    return [Finding(
        rule="page-missing-bypass",
        line=elems[first_nav].line,
        message=(
            "The page has navigation but no <main> landmark and no skip link: a keyboard "
            "user tabs through every link on every page. Wrap the content in <main>, "
            'or add <a href="#main">Skip to content</a> first. WCAG 2.4.1 (level A).'
        ),
    )]


_PAUSE_WORDS_RE: re.Pattern[str] = re.compile(r"pause|stop|arr[eê]t|play|lecture|lire", re.I)


def check_video_loop_pause(root: Element) -> list[Finding]:
    """Rule ``video-autoplay-loop-no-pause``: endless motion needs a pause.

    Source: Vercel Web Interface Guidelines, "Autoplay motion >5 seconds
    alongside other content needs pause, stop, or hide controls"; WCAG 2.2
    SC 2.2.2 Pause, Stop, Hide (A). A ``<video autoplay loop>`` without
    ``controls`` moves for ever. The rule stays silent when the page holds a
    control whose name says pause, stop or play, or one whose
    ``aria-controls`` names the video: a scripted pause button is a valid
    answer that the source shows.
    """
    findings: list[Finding] = []
    elems = list(walk(root))
    for elem in elems:
        if elem.tag != "video" or "controls" in elem.attrs:
            continue
        if "autoplay" not in elem.attrs or "loop" not in elem.attrs:
            continue
        vid = elem.attrs.get("id", "").strip()
        has_pause = any(
            (c.tag == "button" or c.attrs.get("role", "") == "button"
             or (c.tag == "input" and c.attrs.get("type", "") in ("button", "checkbox")))
            and (
                _PAUSE_WORDS_RE.search(accessible_name(c) + " " + c.attrs.get("value", ""))
                or (vid and vid in c.attrs.get("aria-controls", "").split())
            )
            for c in elems
        )
        if has_pause:
            continue
        findings.append(Finding(
            rule="video-autoplay-loop-no-pause",
            line=elem.line,
            message=(
                "<video autoplay loop> has no controls and the page shows no pause button: "
                "the motion never stops for a reader it distracts. Add controls, or a "
                "button with aria-controls naming the video. WCAG 2.2.2 (level A)."
            ),
        ))
    return findings


_CSS_ANIMATION_RE: re.Pattern[str] = re.compile(
    r"(?<![-\w])animation(?:-name)?\s*:\s*(?!\s*(?:none|initial|unset|inherit)\s*(?:[;}!]|$))[^;}]+", re.I
)


def check_css_motion_guard(root: Element) -> list[Finding]:
    """Rule ``css-motion-no-reduce-guard``: a CSS animation honours reduced motion.

    Source: Vercel Web Interface Guidelines, "Honor ``prefers-reduced-motion``
    (provide reduced variant or disable)"; WCAG 2.2 SC 2.3.3 Animation from
    Interactions (AAA). ``motion-no-reduce-guard`` reads Tailwind classes
    only; this rule reads the ``animation`` declarations of the page's
    ``<style>`` blocks and ``style`` attributes. It fires once per page,
    only when the words ``prefers-reduced-motion`` appear nowhere in it
    (CSS, a ``media`` attribute or a script) and no linked stylesheet hides
    the guard.
    """
    if _links_a_stylesheet(root):
        return []
    for elem in walk(root):
        if "prefers-reduced-motion" in elem.text or "prefers-reduced-motion" in elem.attrs.get("media", ""):
            return []
    for line, css in _document_style_text(root):
        match = _CSS_ANIMATION_RE.search(css)
        if match:
            return [Finding(
                rule="css-motion-no-reduce-guard",
                line=line + css[: match.start()].count("\n"),
                message=(
                    "A CSS animation runs and nothing in the page reads prefers-reduced-motion. "
                    "Add @media (prefers-reduced-motion: reduce) { … animation: none; }. "
                    "WCAG 2.3.3 (level AAA)."
                ),
            )]
    for elem in walk(root):
        if _CSS_ANIMATION_RE.search(elem.attrs.get("style", "")):
            return [Finding(
                rule="css-motion-no-reduce-guard",
                line=elem.line,
                message=(
                    f"<{elem.tag} style> animates and nothing in the page reads "
                    "prefers-reduced-motion. Add @media (prefers-reduced-motion: reduce) "
                    "{ … animation: none; }. WCAG 2.3.3 (level AAA)."
                ),
            )]
    return []


_COLOR_SCHEME_DECL_RE: re.Pattern[str] = re.compile(r"(?<![-\w])color-scheme\s*:", re.I)
_DARK_QUERY_RE: re.Pattern[str] = re.compile(r"prefers-color-scheme\s*:\s*dark", re.I)


def check_color_scheme(root: Element) -> list[Finding]:
    """Rule ``dark-mode-missing-color-scheme``: a dark theme tells the browser.

    Source: Vercel Web Interface Guidelines, "``color-scheme: dark`` on
    ``<html>`` for dark themes (fixes scrollbar, inputs)". Without it, the
    browser keeps light scrollbars, form fields and date pickers on a dark
    page: a white field with light text, a contrast failure (WCAG 1.4.3) the
    page itself never wrote. The page counts as themed when its CSS holds a
    ``prefers-color-scheme: dark`` query or its classes a ``dark:`` variant.
    The rule is silent when a ``<meta name="color-scheme">``, a
    ``color-scheme`` declaration or a script that sets ``colorScheme`` is
    present, or when a linked stylesheet hides what the page declares.
    """
    if not _is_full_document(root) or _links_a_stylesheet(root):
        return []
    css = _all_css(root)
    themed = bool(_DARK_QUERY_RE.search(css)) or any("dark" in v for _, v, _ in _class_tokens(root))
    if not themed:
        return []
    if _COLOR_SCHEME_DECL_RE.search(css):
        return []
    for elem in walk(root):
        if elem.tag == "meta" and elem.attrs.get("name", "").strip().lower() == "color-scheme":
            return []
        if elem.tag == "script" and ("colorScheme" in elem.text or "color-scheme" in elem.text):
            return []
    anchor = _first_element(root, ("html", "head", "body"))
    return [Finding(
        rule="dark-mode-missing-color-scheme",
        line=anchor.line if anchor else 1,
        message=(
            "The page has a dark theme but never declares color-scheme: scrollbars and "
            'form fields stay light. Add <meta name="color-scheme" content="light dark">.'
        ),
    )]


def _is_stuck_bar(elem: Element) -> bool:
    """A header or navigation bar pinned to the top with Tailwind utilities."""
    if elem.tag not in ("header", "nav") and elem.attrs.get("role", "") not in ("banner", "navigation"):
        return False
    bases = {t.split(":")[-1] for t in elem.attrs.get("class", "").split()}
    return bool(bases & {"sticky", "fixed"}) and "top-0" in bases


def check_sticky_scroll_padding(root: Element) -> list[Finding]:
    """Rule ``sticky-header-no-scroll-padding``: a pinned header leaves room.

    Source: Vercel Web Interface Guidelines, "Sticky headers/footers/overlays
    must not cover the focused element" and "``scroll-margin-top`` on heading
    anchors"; WCAG 2.2 SC 2.4.11 Focus Not Obscured (Minimum) (AA). A
    ``<header class="sticky top-0">`` hides whatever the browser scrolls to
    under it, a focused link as much as an anchored heading. The rule fires
    when no ``scroll-pt-*`` / ``scroll-mt-*`` utility and no
    ``scroll-padding`` / ``scroll-margin`` declaration is in the page with
    no linked stylesheet to hide one.
    """
    if _links_a_stylesheet(root):
        return []
    bar = next((e for e in walk(root) if _is_stuck_bar(e)), None)
    if bar is None:
        return []
    if re.search(r"(?<![-\w])scroll-(?:padding|margin)", _all_css(root), re.I):
        return []
    if any(re.match(r"-?scroll-[mp][tbyxlr]?-", base) for _, _, base in _class_tokens(root)):
        return []
    return [Finding(
        rule="sticky-header-no-scroll-padding",
        line=bar.line,
        message=(
            f"<{bar.tag}> is pinned to the top and the page sets no scroll padding: an "
            "anchored heading or a focused link lands under it. Add scroll-pt-20 (or "
            "the header's height) on <html>. WCAG 2.4.11 (level AA)."
        ),
    )]


_CODE_TAGS: tuple[str, ...] = ("code", "kbd", "samp", "pre")


def _keeps_its_words(elem: Element) -> bool:
    """Whether ``elem`` or an ancestor opts out of machine translation."""
    for node in (elem, *_ancestors(elem)):
        if node.attrs.get("translate", "").strip().lower() == "no":
            return True
        if "notranslate" in node.attrs.get("class", "").split():
            return True
    return False


def check_code_translate(root: Element) -> list[Finding]:
    """Rule ``code-missing-translate-no``: code keeps its spelling under translation.

    Source: Vercel Web Interface Guidelines, "Brand names, code tokens,
    identifiers: wrap with ``translate="no"`` to prevent garbled
    auto-translation". A visitor who reads the page through the browser's
    translation gets ``pip installer`` for ``pip install``: a command that
    no longer runs. Reported on the outermost ``code``, ``kbd``,
    ``samp`` or ``pre``, once per element, unless it or an ancestor has
    ``translate="no"`` or the ``notranslate`` class.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag not in _CODE_TAGS or not accessible_name(elem):
            continue
        if any(a.tag in _CODE_TAGS for a in _ancestors(elem)):
            continue
        if _keeps_its_words(elem):
            continue
        findings.append(Finding(
            rule="code-missing-translate-no",
            line=elem.line,
            message=(
                f'<{elem.tag}> holds code that browser translation would rewrite: add '
                'translate="no".'
            ),
        ))
    return findings


_SIZE_CLASS_RE: re.Pattern[str] = re.compile(r"-?(?:aspect|size)-")


def check_img_dimensions(root: Element) -> list[Finding]:
    """Rule ``img-missing-dimensions``: an image reserves its box before it loads.

    Source: Vercel Web Interface Guidelines, "``<img>`` needs explicit
    ``width`` and ``height`` (prevents CLS)". An image that arrives without
    reserved space pushes the text down while the visitor reads it; a reader
    magnifying the page, or a dyslexic reader holding the line with a finger
    or a pointer, loses the place. Silent when the ``<img>`` has both
    attributes, an ``aspect-*`` or ``size-*`` utility, both an ``h-*`` and a
    ``w-*`` utility, or an ``aspect-ratio`` (or both ``width`` and
    ``height``) in its ``style``. An ``<img>`` with no ``src`` is left alone
    too: a script fills it with an image of a size the source does not know.
    """
    findings: list[Finding] = []
    for elem in walk(root):
        if elem.tag != "img" or "hidden" in elem.attrs:
            continue
        if not (elem.attrs.get("src", "").strip() or elem.attrs.get("srcset", "").strip()):
            continue  # a script fills it (a lightbox): its size is not known here
        if "width" in elem.attrs and "height" in elem.attrs:
            continue
        bases = [t.split(":")[-1] for t in elem.attrs.get("class", "").split()]
        if any(_SIZE_CLASS_RE.match(b) for b in bases):
            continue
        if any(b.startswith("h-") for b in bases) and any(b.startswith("w-") for b in bases):
            continue
        style = elem.attrs.get("style", "").lower()
        if "aspect-ratio" in style or (
            re.search(r"(?<![-\w])width\s*:", style) and re.search(r"(?<![-\w])height\s*:", style)
        ):
            continue
        findings.append(Finding(
            rule="img-missing-dimensions",
            line=elem.line,
            message=(
                "<img> has no width and height: the text jumps when it loads. Add the "
                "image's intrinsic width and height attributes (CSS height: auto keeps "
                "it responsive)."
            ),
        ))
    return findings


ALL_RULES: dict[str, Callable[..., Any]] = {
    "html-missing-lang": check_html_lang,
    "img-missing-alt": check_img,
    "img-redundant-aria": check_img,
    "a-missing-href": check_links,
    "a-empty": check_links,
    "button-empty": check_buttons,
    "div-onclick": check_divspan_onclick,
    "input-missing-label": check_input_label,
    "dialog-missing-close": check_dialog_close,
    "tabindex-positive": check_tabindex_positive,
    "aria-hidden-interactive": check_aria_hidden_interactive,
    "heading-skip": check_heading_order,
    "color-only-state": check_color_only_state,
    "motion-no-reduce-guard": check_motion_reduce,
    "body-text-tracking-tight": check_body_text_tracking,
    # WCAG 1.2 — time-based media. Captions and transcripts are the one
    # family whose absence locks a visitor out rather than slowing them down.
    "video-missing-captions": check_media_alternatives,
    "audio-missing-transcript": check_media_alternatives,
    "track-missing-srclang": check_media_alternatives,
    "media-missing-controls": check_media_alternatives,
    "media-autoplay-sound": check_media_autoplay,
    # Reading comfort for dyslexic readers and other reading difficulties:
    # WCAG 1.4.8 (AAA) and the British Dyslexia Association style guide.
    "body-text-justified": check_reading_alignment,
    "body-text-centered-long": check_reading_alignment,
    "body-text-italic-long": check_reading_italic,
    "body-text-all-caps-long": check_reading_capitals,
    "body-text-leading-tight": check_reading_leading,
    "body-text-line-too-long": check_reading_line_length,
    "text-underline-not-link": check_reading_underline,
    # Vercel Web Interface Guidelines: the guidelines a static read decides.
    "viewport-zoom-disabled": check_viewport_zoom,
    "focus-outline-removed": check_focus_outline_removed,
    "input-paste-blocked": check_paste_blocked,
    "input-missing-autocomplete": check_input_autocomplete,
    "input-type-generic": check_input_type_generic,
    "icon-control-unnamed": check_icon_control_unnamed,
    "onclick-missing-keyboard": check_onclick_keyboard,
    "label-for-missing-target": check_label_target,
    "button-navigates": check_button_navigates,
    "lang-rtl-missing-dir": check_rtl_dir,
    "page-missing-bypass": check_bypass,
    "video-autoplay-loop-no-pause": check_video_loop_pause,
    "css-motion-no-reduce-guard": check_css_motion_guard,
    "dark-mode-missing-color-scheme": check_color_scheme,
    "sticky-header-no-scroll-padding": check_sticky_scroll_padding,
    "code-missing-translate-no": check_code_translate,
    "img-missing-dimensions": check_img_dimensions,
}

#: Severity per rule, for the rules that are warnings; every other rule is an
#: error. Errors lock a visitor out; warnings make the page harder to use. It
#: lived in the HTTP surface alone until 1.6.1, so ``--format json`` on the
#: command line could not say which findings a build should fail on.
WARNING_RULES: frozenset[str] = frozenset({
    "img-redundant-aria",
    "color-only-state",
    "motion-no-reduce-guard",
    "body-text-tracking-tight",
    "track-missing-srclang",
    # Reading comfort (WCAG 1.4.8 is level AAA, the BDA guide is advice):
    # reported, never treated as a blocking defect.
    "body-text-justified",
    "body-text-centered-long",
    "body-text-italic-long",
    "body-text-all-caps-long",
    "body-text-leading-tight",
    "body-text-line-too-long",
    "text-underline-not-link",
    # Vercel Web Interface Guidelines: heuristics, layout comfort and
    # translation, never a lock-out.
    "input-missing-autocomplete",
    "input-type-generic",
    "button-navigates",
    "lang-rtl-missing-dir",
    "page-missing-bypass",
    "css-motion-no-reduce-guard",
    "dark-mode-missing-color-scheme",
    "sticky-header-no-scroll-padding",
    "code-missing-translate-no",
    "img-missing-dimensions",
})


def severity(rule: str) -> str:
    """``"warning"`` for the rules in :data:`WARNING_RULES`, else ``"error"``."""
    return "warning" if rule in WARNING_RULES else "error"


def unknown_rules(names: set[str]) -> list[str]:
    """The names in ``names`` that are not rule ids, sorted.

    An ignore list is a dial that must turn something: a misspelt id used to be
    accepted and suppressed nothing, which looks like a rule that cannot be
    silenced rather than a typo.
    """
    return sorted(name for name in names if name not in ALL_RULES)


# ── Auto-fix machinery ────────────────────────────────────────────────────

#: One opening tag, up to its ``>`` or the end of the line. Quoted attribute
#: values are matched whole, so a ``>`` inside one does not end the tag.
_TAG_RE: re.Pattern[str] = re.compile(r"""<[a-zA-Z][\w:-]*(?:[^<>"']|"[^"]*"|'[^']*')*>?""")

#: The ``class`` attribute inside one tag, and not ``data-class``.
_CLASS_ATTR_RE: re.Pattern[str] = re.compile(r"""(?<![-\w])class=(["'])((?:(?!\1).)*)\1""")


#: The two attributes ``--fix`` removes, with or without quotes: minified HTML
#: writes ``aria-hidden=true``, which the rules read like the quoted form.
_ROLE_PRESENTATION_RE: re.Pattern[str] = re.compile(
    r"""\s+role\s*=\s*(["']?)presentation\1(?=[\s/>]|$)""", re.IGNORECASE
)
_ARIA_HIDDEN_RE: re.Pattern[str] = re.compile(
    r"""\s+aria-hidden\s*=\s*(["']?)true\1(?=[\s/>]|$)""", re.IGNORECASE
)
#: The ``tabindex`` of one tag with its value, and not ``data-tabindex``.
_TABINDEX_RE: re.Pattern[str] = re.compile(
    r"""(?<![-\w:])(tabindex\s*=\s*(["']?)\s*)\d+""", re.IGNORECASE
)


#: Byte-order marks, longest first: the UTF-32 LE mark begins with the UTF-16
#: LE one. Each maps to the codec that decodes the rest *and keeps the mark as
#: U+FEFF*, so the text written back carries the same bytes it came with.
_BOMS: tuple[tuple[bytes, str], ...] = (
    (b"\xff\xfe\x00\x00", "utf-32-le"),
    (b"\x00\x00\xfe\xff", "utf-32-be"),
    (b"\xef\xbb\xbf", "utf-8"),
    (b"\xff\xfe", "utf-16-le"),
    (b"\xfe\xff", "utf-16-be"),
)


def source_encoding(head: bytes) -> str:
    """The codec a page's first bytes announce: its byte-order mark, else UTF-8.

    A page saved as UTF-16 (Windows editors still offer it, and the HTML
    standard reads the mark before anything else) used to be decoded as UTF-8
    with errors ignored, which left a NUL between every letter: no tag
    parsed, and the lint reported ``0 findings`` on a page it had not read.
    """
    for mark, codec in _BOMS:
        if head.startswith(mark):
            return codec
    return "utf-8"


#: How much of a file is searched for a NUL: git's own test for a binary file.
_BINARY_HEAD: int = 8000


def _text_encoding(path: Path, head: bytes) -> str:
    """:func:`source_encoding` of ``head``, or ``ValueError`` when it is not text.

    A picture, or a UTF-16 page saved without its mark, decodes to characters
    no tag is made of: the lint answered ``0 findings`` and exit 0 for a page
    it had not read. Every such file holds a NUL near its start.
    """
    encoding = source_encoding(head)
    if encoding == "utf-8" and b"\0" in head[:_BINARY_HEAD]:
        raise ValueError(
            f"{path} is not a text page: it holds NUL bytes, as a binary file "
            "does, or a UTF-16 page saved without its byte-order mark"
        )
    return encoding


def _file_encoding(path: Path) -> str:
    """:func:`_text_encoding` of the file at ``path``."""
    with path.open("rb") as handle:
        return _text_encoding(path, handle.read(_BINARY_HEAD))


def read_source(path: Path) -> str:
    """Read an HTML file so that :func:`write_source` gives its bytes back.

    ``newline=""`` keeps the line endings, and ``surrogateescape`` carries a
    byte that is not UTF-8 through as a placeholder. The fixers used to read
    with ``errors="ignore"`` and write back what was left: on a Latin-1 page
    every accented letter vanished, even when no fix applied, and a CRLF file
    came out LF. A read for the lint alone can drop such a byte; a read that
    will be written back cannot. The codec follows the byte-order mark, which
    stays in the text as U+FEFF.
    """
    encoding = _file_encoding(path)
    with path.open(encoding=encoding, errors="surrogateescape", newline="") as handle:
        return handle.read()


def write_source(path: Path, text: str) -> None:
    """Write text obtained from :func:`read_source`, byte for byte.

    The codec is read again off the file being replaced, so a UTF-16 page
    stays UTF-16 rather than coming back as UTF-8 behind a stale mark.
    """
    encoding = _file_encoding(path) if path.exists() else "utf-8"
    with path.open("w", encoding=encoding, errors="surrogateescape", newline="") as handle:
        handle.write(text)


def tags_on_line(line: str, offending: Callable[[Element], bool]) -> list[re.Match[str]]:
    """The opening tags on ``line`` that ``offending`` accepts, left to right.

    A finding carries a line and no column, and on a minified page one line
    holds many elements. The fixers used to edit the first attribute of the
    right name on the line, whichever element it belonged to, so a repair
    could strip the ``aria-hidden`` of the decorative icon beside the control
    it was meant for. Each tag is parsed by the parser the rules read, and
    ``offending`` is the rule's own test, so the two cannot disagree.
    """
    found: list[re.Match[str]] = []
    for match in _TAG_RE.finditer(line):
        source = match.group(0)
        builder = TreeBuilder()
        builder.feed(source if source.endswith(">") else f"{source}>")
        builder.close()
        if builder.root.children and offending(builder.root.children[0]):
            found.append(match)
    return found


def _edit_offending_tag(
    lines: list[str],
    finding: Finding,
    offending: Callable[[Element], bool],
    edit: Callable[[str], str],
) -> bool:
    """Apply ``edit`` to the first tag on the finding's line that offends."""
    idx: int = finding.line - 1
    if not (0 <= idx < len(lines)):
        return False
    tags = tags_on_line(lines[idx], offending)
    if not tags:
        return False
    match = tags[0]
    new_tag: str = edit(match.group(0))
    if new_tag == match.group(0):
        return False
    lines[idx] = lines[idx][: match.start()] + new_tag + lines[idx][match.end() :]
    return True


def _detect_html_lang(lines: list[str]) -> str | None:
    """Detect the document language from the HTML's own visible body text.

    Uses the shared :func:`_lang.extract_body_text` (HTML → visible text) and
    :func:`_lang.detect_text_language`. Returns a two-letter code, or ``None``
    when the language cannot be determined — ``langdetect`` absent, or too
    little text. **There is no default language**: the caller then leaves the
    finding unfixed rather than guessing.

    Parameters
    ----------
    lines : list of str
        The full HTML source, split into lines.

    Returns
    -------
    str or None
        Lower-case two-letter language code, or ``None`` if undetectable.
    """
    text: str = extract_body_text("\n".join(lines), "html")
    if len("".join(text.split())) < 20:
        return None
    # Empty fallback → ``detect_text_language`` returns "" when it cannot
    # detect (langdetect missing / low signal); map that to None (no default).
    code: str = detect_text_language(text, fallback="")
    return code or None


def _fix_html_missing_lang(lines: list[str], finding: Finding) -> bool:
    """Insert ``lang="<detected>"`` into the ``<html …>`` opening tag.

    The language is **detected from the document's own visible body text** —
    there is no default language. When it cannot be detected (``langdetect``
    absent, or too little text), the finding is left unfixed for a human
    rather than guessing.
    """
    idx: int = finding.line - 1
    if not (0 <= idx < len(lines)):
        return False
    line: str = lines[idx]
    # Only patch when the tag has no lang attr at all — re-running against a
    # fixed file is a no-op.
    if re.search(r"<html\b[^>]*\blang=", line, re.IGNORECASE):
        return False
    lang: str | None = _detect_html_lang(lines)
    if not lang:
        return False  # cannot detect the language → do not inject a default
    new_line: str = re.sub(
        r"<html\b", f'<html lang="{lang}"', line, count=1, flags=re.IGNORECASE,
    )
    if new_line == line:
        return False
    lines[idx] = new_line
    return True


def _fix_img_redundant_aria(lines: list[str], finding: Finding) -> bool:
    """Strip redundant ``role="presentation"`` / ``aria-hidden="true"`` from <img alt="">."""

    def edit(tag: str) -> str:
        return _ARIA_HIDDEN_RE.sub("", _ROLE_PRESENTATION_RE.sub("", tag, count=1), count=1)

    return _edit_offending_tag(lines, finding, _has_redundant_aria, edit)


def _fix_tabindex_positive(lines: list[str], finding: Finding) -> bool:
    """Demote ``tabindex="N>0"`` to ``tabindex="0"`` (preserves focusability).

    On the offending tag alone. It used to edit the first ``tabindex="N"`` of
    the line, so a ``data-tabindex`` or a code sample that quotes the attribute
    was rewritten, and the page's own words changed.
    """

    def edit(tag: str) -> str:
        return _TABINDEX_RE.sub(r"\g<1>0", tag, count=1)

    return _edit_offending_tag(lines, finding, _has_positive_tabindex, edit)


def _fix_aria_hidden_interactive(lines: list[str], finding: Finding) -> bool:
    """Strip ``aria-hidden="true"`` from an interactive element."""

    def edit(tag: str) -> str:
        return _ARIA_HIDDEN_RE.sub("", tag, count=1)

    return _edit_offending_tag(lines, finding, _hides_a_focusable_control, edit)


def _fix_motion_reduce_guard(lines: list[str], finding: Finding) -> bool:
    """Append a ``motion-reduce:`` guard to the offending element's class list."""

    def edit(tag: str) -> str:
        m = _CLASS_ATTR_RE.search(tag)
        if m is None:
            return tag
        new_classes: str = " ".join([*m.group(2).split(), *_missing_motion_guards(m.group(2))])
        return tag[: m.start(2)] + new_classes + tag[m.end(2) :]

    return _edit_offending_tag(lines, finding, _animates_unguarded, edit)


def _fix_body_text_tracking_tight(lines: list[str], finding: Finding) -> bool:
    """Strip ``tracking-tight``/``tracking-tighter`` from the offending element's class list."""

    def edit(tag: str) -> str:
        m = _CLASS_ATTR_RE.search(tag)
        if m is None:
            return tag
        remaining: list[str] = [
            c for c in m.group(2).split() if not _TIGHT_TRACKING_PAT.fullmatch(c)
        ]
        return tag[: m.start(2)] + " ".join(remaining) + tag[m.end(2) :]

    return _edit_offending_tag(lines, finding, _is_tight_body_text, edit)


#: Mapping of rule id → fixer. Only rules whose violations have a
#: single safe mechanical repair appear here. Empty links / empty
#: buttons / missing labels / missing headings / color-only state
#: are deliberately absent — those need a content decision the
#: linter cannot make for the user.
RULE_FIXERS: dict[str, Callable[..., Any]] = {
    "html-missing-lang": _fix_html_missing_lang,
    "img-redundant-aria": _fix_img_redundant_aria,
    "tabindex-positive": _fix_tabindex_positive,
    "aria-hidden-interactive": _fix_aria_hidden_interactive,
    "motion-no-reduce-guard": _fix_motion_reduce_guard,
    "body-text-tracking-tight": _fix_body_text_tracking_tight,
}


#: Maximum fix→lint→fix passes per file. None of the current fixers
#: introduces new findings (unlike Jakob in audit_laws_of_ux); a
#: single pass is enough. The cap is here for symmetry and safety.
MAX_FIX_ITERATIONS: int = 3


def fix_html(
    html: str, ignored: set[str] | None = None, *, dry_run: bool = False
) -> tuple[str, int, int, list[Finding]]:
    """
    Apply the mechanical accessibility fixes to a string of HTML.

    The engine behind :func:`fix_file`, split out in 1.6.1 so the HTTP and MCP
    surfaces can repair markup that never touches disk, as they already lint
    it. Idempotent: a second pass over its output applies zero edits. Iterates
    the lint→fix loop up to :data:`MAX_FIX_ITERATIONS` times.

    Parameters
    ----------
    html : str
        HTML source.
    ignored : set of str, optional
        Rule ids to suppress (passed through to :func:`lint_html`).
    dry_run : bool, default False
        If ``True``, return ``html`` unchanged with the would-be counts.

    Returns
    -------
    (str, int, int, list of Finding)
        ``(fixed, applied, skipped, remaining)``: the repaired text, number
        of edits that landed, count of findings with no fixer, and the
        findings left in the repaired text (the findings of ``html`` itself
        on a dry run).
    """
    # ``split``, not ``splitlines``: the latter also breaks on a form feed or a
    # U+2028, which the parser's line numbers do not count, and the join below
    # would turn them into newlines.
    bare_lines: list[str] = html.split("\n")
    applied: int = 0
    skipped: int = 0

    if dry_run:
        findings: list[Finding] = lint_html(html, ignored)
        for f in findings:
            fixer = RULE_FIXERS.get(f.rule)
            if fixer is None:
                skipped += 1
                continue
            shadow: list[str] = bare_lines[:]
            if fixer(shadow, f):
                applied += 1
        return html, applied, skipped, findings

    skipped_seen: bool = False
    for _ in range(MAX_FIX_ITERATIONS):
        findings = lint_html("\n".join(bare_lines), ignored)
        round_applied: int = 0
        round_skipped: int = 0
        for f in findings:
            fixer = RULE_FIXERS.get(f.rule)
            if fixer is None:
                round_skipped += 1
                continue
            if fixer(bare_lines, f):
                round_applied += 1
        applied += round_applied
        if not skipped_seen:
            skipped = round_skipped
            skipped_seen = True
        if round_applied == 0:
            break
    fixed: str = "\n".join(bare_lines)
    return fixed, applied, skipped, lint_html(fixed, ignored)


def fix_file(
    path: Path, ignored: set[str] | None = None, *, dry_run: bool = False
) -> tuple[int, int, list[Finding]]:
    """
    Apply mechanical accessibility fixes to one HTML file in place.

    Reads with :func:`read_source`, repairs with :func:`fix_html`, and writes
    back with :func:`write_source` only when something changed, so an
    untouched file keeps its bytes and its modification time.

    Parameters
    ----------
    path : Path
        File to repair.
    ignored : set of str, optional
        Rule ids to suppress. Default: suppress nothing.
    dry_run : bool, default False
        If ``True``, never write to disk — just compute and return
        the would-be counts.

    Returns
    -------
    (int, int, list of Finding)
        ``(applied, skipped, remaining)`` — number of edits that
        landed, count of findings with no fixer, and the residual
        findings after the final write.
    """
    raw: str = read_source(path)
    fixed, applied, skipped, remaining = fix_html(raw, ignored, dry_run=dry_run)
    if not dry_run and fixed != raw:
        write_source(path, fixed)
    return applied, skipped, remaining


# ── Orchestration ────────────────────────────────────────────────────────

def lint_html(html: str, ignored: set[str] | None = None) -> list[Finding]:
    """
    Run every enabled rule against a string of HTML.

    The real implementation; :func:`lint_file` reads a file and calls this.
    Split out because the HTTP and MCP surfaces lint markup that never
    touches disk — a caller posting a template fragment should not have to
    invent a temporary file, and a second copy of the rule loop would be
    free to drift from this one.

    Parameters
    ----------
    html : str
        HTML source. A fragment is fine; the parser does not require a
        complete document.
    ignored : set of str, optional
        Rule identifiers to suppress. ``None`` means suppress nothing.

    Returns
    -------
    list of Finding
        All findings from the enabled rules, ordered by line then rule.

    Examples
    --------
    >>> [f.rule for f in lint_html('<img src="a.png" width="8" height="8">')]
    ['img-missing-alt']
    """
    ignored = ignored or set()
    unknown = unknown_rules(ignored)
    if unknown:
        raise ValueError(
            f"unknown rule id(s) to ignore: {', '.join(unknown)}. "
            f"Known ids: {', '.join(sorted(ALL_RULES))}."
        )
    parser = TreeBuilder()
    # A byte-order mark kept by the decoder is not text on the page.
    parser.feed(html.removeprefix("\ufeff"))
    parser.close()

    findings: list[Finding] = []
    # Some rule functions emit two rule ids (e.g. ``check_img`` for missing
    # alt and redundant aria). Run each distinct rule function once and
    # then filter findings by the ignored set.
    seen: set[int] = set()
    for fn in {ALL_RULES[r] for r in ALL_RULES if r not in ignored}:
        if id(fn) in seen:
            continue
        seen.add(id(fn))
        for f in fn(parser.root):
            if f.rule in ignored:
                continue
            findings.append(f)

    # Stable order: by line, then by rule.
    findings.sort(key=lambda x: (x.line, x.rule))
    return findings


def lint_file(path: Path, ignored: set[str] | None = None) -> list[Finding]:
    """
    Run every enabled rule against one HTML file.

    Thin wrapper over :func:`lint_html`: reads the file, lints the text.

    ``ignored`` defaults to suppressing nothing, which is what the command
    line does when ``--ignore`` is absent. It had no default while
    :func:`lint_html`, the function this one wraps, did -- so the file entry
    point, the one a caller reaches for first, was strictly harder to call
    than the string entry point behind it, and demanded an opinion about rule
    suppression from a caller who has none.

    Parameters
    ----------
    path : Path
        HTML file to lint.
    ignored : set of str, optional
        Rule identifiers to suppress. Default: suppress nothing.

    Returns
    -------
    list of Finding
        All findings from the enabled rules, deduplicated by (rule, line).

    Raises
    ------
    ValueError
        When the file is not text (see :func:`_text_encoding`).
    """
    data = path.read_bytes()
    return lint_html(data.decode(_text_encoding(path, data), errors="ignore"), ignored)


#: File name endings read as HTML when a directory is linted, compared
#: without regard to case.
HTML_SUFFIXES: frozenset[str] = frozenset({".html", ".htm", ".xhtml"})


def collect_targets(target: Path) -> list[Path]:
    """
    Resolve ``target`` to a list of ``.html`` files to lint.

    Parameters
    ----------
    target : Path
        File or directory.

    Returns
    -------
    list of Path
        ``target`` itself when it is a file, else every file at or under it
        whose suffix is in :data:`HTML_SUFFIXES`.
    """
    if target.is_file():
        return [target]
    # Every spelling of an HTML file name, not ``*.html`` alone: a directory of
    # ``.htm`` pages, or of ``INDEX.HTML`` from a case-insensitive disk, was
    # reported as holding no HTML at all.
    return sorted(
        path for path in target.rglob("*")
        if path.suffix.lower() in HTML_SUFFIXES and path.is_file()
    )


def _build_cli() -> Any:
    """Build the click command. click is imported here, not at module top.

    ``from lint_a11y import lint_html`` is how the downloadable toolbox kit on
    sprezzature.ai uses this module, with nothing installed: the rules need
    only the standard library, and only the command line needs click.
    """
    import click
    from _click import FormatChoice, sprezzature_command
    from os_helper.envelope import emit, fail

    def _list_rules(ctx: click.Context, _param: click.Parameter, value: bool) -> None:
        """Print every rule id with its severity, then stop (``--list-rules``)."""
        if not value or ctx.resilient_parsing:
            return
        for name in sorted(ALL_RULES):
            click.echo(f"{name}\t{severity(name)}")
        ctx.exit(0)

    @sprezzature_command(
        name="sprezzature-accessibility-lint",
        help="W3C/WAI accessibility linter for HTML emitted by the sprezzature skill. "
        "44 rules, exit 1 on any finding. Pre-commit gate — pair with axe-core "
        "or Pa11y for runtime DOM audits.",
        # ``\b`` keeps the examples one per line: click rewraps an epilog into a
        # single paragraph otherwise.
        epilog="\b\nExamples:\n"
        "  sprezzature-accessibility-lint public/index.html\n"
        "  sprezzature-accessibility-lint --json public/\n"
        "  sprezzature-accessibility-lint --ignore img-missing-alt,a-missing-href dist/\n",
    )
    # ``exists=True``: a path with a typo in it used to print "No HTML files
    # found" and exit 0, so a CI step pointing at the wrong folder stayed green.
    @click.argument("target", type=click.Path(exists=True, path_type=Path))
    @click.option(
        "--list-rules",
        is_flag=True,
        expose_value=False,
        is_eager=True,
        callback=_list_rules,
        help=(
            "Print every rule id and its severity (error or warning), one per "
            "line, and exit. The names --ignore accepts; GET /v1/rules over HTTP."
        ),
    )
    # JSON is --json since lot 7 (2026-12-28); --format stays for the text
    # report and names --json when asked for json.
    @click.option(
        "--format",
        "format_",
        type=FormatChoice(["text"]),
        default="text",
        help="Output format of the report. Default: text. JSON is --json.",
    )
    @click.option(
        "--json",
        "as_json",
        is_flag=True,
        help="Print one JSON envelope {ok, data, error} instead of the text report.",
    )
    @click.option(
        "--ignore",
        default="",
        help="Comma-separated list of rule ids to skip.",
    )
    @click.option(
        "--fix",
        is_flag=True,
        help=(
            "Apply safe mechanical fixes in place: add lang to <html>, "
            "strip redundant role/aria-hidden from decorative <img alt=''>, "
            "demote tabindex>0 to 0, strip aria-hidden from interactive "
            "elements, append motion-reduce:animate-none (or transition-none) "
            "to animated elements, strip tracking-tight/tighter from body text. "
            "Rules without a fixer (empty button, missing "
            "label, heading skip, etc.) are passed through honestly. "
            "Idempotent."
        ),
    )
    @click.option(
        "--fix-alt",
        "fix_alt",
        is_flag=True,
        help=(
            "Draft the missing alt text and write it in, using the image AND "
            "the surrounding text of the very page being fixed. Separate from "
            "--fix on purpose: --fix is mechanical, offline and idempotent, "
            "while this calls a vision model, takes seconds per image, "
            "and writes prose a human should read before committing. Needs "
            "an OpenAI-compatible server holding a vision model; check it "
            "with sprezzature-accessibility-install-alt."
        ),
    )
    @click.option(
        "--check-alt",
        "check_alt",
        is_flag=True,
        help=(
            "Also review the alt text that is present: a file name, a "
            "placeholder, a bare word such as 'image' or 'logo', an opening "
            "'image of', pixel dimensions, or the same alt as the image beside "
            "it. Reported as alt-poor, beside the rules. No fixer rewrites it: "
            "--fix-alt drafts only the alt that is missing."
        ),
    )
    @click.option(
        "--alt-lang",
        "alt_lang",
        default=None,
        metavar="TAG",
        help=(
            "BCP-47 base tag for drafted alt text. When omitted: the page's "
            "<html lang>, then detection on the page text, then the "
            "environment locale. A French page should not get English alt "
            "because the machine's locale is English."
        ),
    )
    @click.option(
        "--dry-run",
        "dry_run",
        is_flag=True,
        help=(
            "With --fix, print what would change without touching the "
            "files. Implies --fix when used alone. Always exits 0."
        ),
    )
    def _cli(
        target: Path,
        format_: str,
        as_json: bool,
        ignore: str,
        fix: bool,
        fix_alt: bool,
        check_alt: bool,
        alt_lang: str | None,
        dry_run: bool,
    ) -> int:
        """Run the lint, the fixers or the drafter over *target*."""
        # One namespace so the body below reads the flags as it did when argparse
        # built them; click hands them over as keyword arguments instead.
        args = SimpleNamespace(
            target=target,
            format="json" if as_json else format_,
            ignore=ignore,
            fix=fix,
            fix_alt=fix_alt,
            check_alt=check_alt,
            alt_lang=alt_lang,
            dry_run=dry_run,
        )

        ignored: set[str] = {r.strip() for r in args.ignore.split(",") if r.strip()}
        unknown = unknown_rules(ignored)
        if unknown:
            raise click.BadParameter(
                f"unknown rule id(s): {', '.join(unknown)}. "
                f"Known ids: {', '.join(sorted(ALL_RULES))}.",
                param_hint="--ignore",
            )
        paths = collect_targets(args.target)
        if not paths:
            # A usage error, not a clean run: a CI job pointed at the wrong
            # directory used to exit 0 and pass while linting nothing.
            raise click.UsageError(
                f"no HTML file (*.html, *.htm, *.xhtml) under {args.target}"
            )

        if args.check_alt:
            from fill_alt import check_alt as check_alt_text

        # ── Drafting pass ─────────────────────────────────────────────────
        # Runs before the mechanical pass so the alt it writes is visible to the
        # lint that follows: an image that now has alt="" would be reported as a
        # decorative one with a redundant role, and --fix should get to clean
        # that up in the same invocation.
        if args.fix_alt:
            from fill_alt import fill_missing_alt

            drafted = 0
            for path in paths:
                try:
                    drafts, unreachable = fill_missing_alt(
                        path, ignored, lang=args.alt_lang, dry_run=args.dry_run
                    )
                except SystemExit:
                    # The drafter has written the reason on stderr and exits
                    # with its own code, 2 or 1. Here 1 means "faults found",
                    # and --json owes its caller an envelope.
                    if as_json:
                        fail(
                            "RuntimeError",
                            f"no alt text drafted for {path}: the vision model "
                            f"could not be asked; stderr says why",
                        )
                    return 2
                drafted += len(drafts)
                for draft in drafts:
                    sys.stderr.write(
                        f"{path}:{draft.line}: drafted from {draft.src} "
                        f"with {draft.context_chars} chars of page context\n"
                    )
                for finding in unreachable:
                    sys.stderr.write(
                        f"{path}:{finding.line}: left alone — the image is remote, "
                        f"missing, or the tag spans lines\n"
                    )
            if drafted:
                outcome = "made, none written" if args.dry_run else "written"
                sys.stderr.write(
                    f"{drafted} draft(s) {outcome}. They are drafts: a model cannot "
                    f"know that the photograph on the About page is the founder. "
                    f"Read them before committing.\n"
                )

        # ── Fix mode ──────────────────────────────────────────────────────
        # ``--dry-run`` alone implies ``--fix`` (preview only). When the
        # user runs ``--fix``, we apply the safe mechanical fixes in place,
        # then emit the residual findings in the requested format so a CI
        # pipeline can still gate on them.
        if args.fix or args.dry_run or args.fix_alt:
            total_applied: int = 0
            total_skipped: int = 0
            total_remaining: list[Finding] = []
            for path in paths:
                applied, skipped, remaining = fix_file(
                    path, ignored, dry_run=args.dry_run
                )
                if args.check_alt:
                    poor = check_alt_text(path)
                    skipped += len(poor)
                    remaining = sorted(remaining + poor, key=lambda f: f.line)
                total_applied += applied
                total_skipped += skipped
                total_remaining.extend(remaining)
                verb: str = "would apply" if args.dry_run else "applied"
                sys.stderr.write(
                    f"{path}: {verb} {applied} fix(es); "
                    f"{skipped} unfixable finding(s); "
                    f"{len(remaining)} remaining.\n"
                )
            if args.format == "json":
                emit(
                    {
                        "applied": total_applied,
                        "skipped": total_skipped,
                        "findings_total": len(total_remaining),
                        "findings": [
                            {"rule": f.rule, "line": f.line,
                             "severity": severity(f.rule), "message": f.message}
                            for f in total_remaining
                        ],
                    }
                )
            else:
                if total_remaining:
                    print(
                        f"{len(total_remaining)} remaining finding(s) after "
                        f"{'preview' if args.dry_run else 'fix'} pass."
                    )
                else:
                    print("0 findings remaining.")
            # Dry-run is a preview, not a verdict — always exit 0.
            if args.dry_run:
                return 0
            return 0 if not total_remaining else 1

        # ── Audit-only mode ───────────────────────────────────────────────
        total: int = 0
        failing_files: int = 0
        report: list[dict] = []
        for path in paths:
            findings = lint_file(path, ignored)
            if args.check_alt:
                findings = sorted(findings + check_alt_text(path), key=lambda f: f.line)
            if not findings:
                continue
            total += len(findings)
            failing_files += 1
            if args.format == "text":
                print(f"{path}:")
                for f in findings:
                    print(f"  L{f.line:>4}  [{f.rule}] {f.message}")
            # ``report`` is populated in both formats so the JSON output has the
            # same coverage as the text output.
            report.append({
                "file": str(path),
                "findings": [
                    {"rule": f.rule, "line": f.line,
                     "severity": severity(f.rule), "message": f.message}
                    for f in findings
                ],
            })

        if args.format == "json":
            emit({"findings_total": total, "files": report})
        else:
            print()
            if total == 0:
                print("0 findings.")
            else:
                print(f"{total} finding(s) across {failing_files} file(s).")

        return 0 if total == 0 else 1

    return _cli


def main(argv: list[str] | None = None) -> int:
    """
    CLI entry point.

    Parameters
    ----------
    argv : list of str or None, optional
        Argument vector excluding ``argv[0]``. ``None`` reads ``sys.argv``.

    Returns
    -------
    int
        ``0`` on no findings, ``1`` on any finding, ``2`` on a usage error
        or a failure (an unreadable file), as grep answers.
    """
    from sprezzature_accessibility._contract import run

    return run(_build_cli(), argv, exit_code_on_failure=2)


if __name__ == "__main__":
    sys.exit(main())
