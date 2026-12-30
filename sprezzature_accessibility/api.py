"""
sprezzature-accessibility: the FastAPI HTTP surface.

Module summary
--------------
Exposes the accessibility linter and the alt-text drafter over HTTP, so a CI
job in any language, a CMS preview, or an editor plugin can use them without
shelling out to Python. ``POST /v1/lint`` calls :func:`lint_a11y.lint_html`,
the function the command line calls, so the HTTP answer and the terminal
answer cannot disagree.

What ships here
---------------
- ``GET  /health``: a liveness probe.
- ``GET  /v1/rules``: every rule this build knows, with its severity.
- ``POST /v1/lint``: lint a string of HTML and return the findings.
- ``POST /v1/fix``: apply the mechanical fixes to a string of HTML.
- ``POST /v1/reading-css``: the comfortable-reading CSS preset.
- ``GET  /v1/kinds``: the six image purposes.
- ``POST /v1/alt``: draft alt text for one image with the local model.

Why lint a string rather than a URL
------------------------------------
Fetching a URL on a caller's behalf turns this service into an open proxy:
anything that can reach the API can then reach whatever the API can reach,
including a cloud metadata endpoint or an internal host. The caller fetches
its own markup and posts it; the linter stays a pure function of its input.

``POST /v1/alt`` is the exception: its ``src`` is a path this server opens or
an ``http(s)`` URL it fetches. A path must resolve under ``SPREZZATURE_ALT_ROOT``
(else the working directory) and a URL on a private, loopback or link-local
host is refused unless ``SPREZZATURE_ALT_ALLOW_PRIVATE_URLS=1``; see
``_alt_source`` for the two gaps left. Keep the port on a trusted network.

FastAPI and uvicorn are base dependencies since 2026-11-01, so there
is no extra to ask for::

    pip install 'sprezzature-accessibility'

Then run the app with any ASGI server::

    uvicorn sprezzature_accessibility.api:app --host 0.0.0.0 --port 8000

Usage example
-------------
>>> # curl -X POST localhost:8000/v1/lint \\
>>> #      -H 'content-type: application/json' \\
>>> #      -d '{"html": "<img src=\\"a.png\\">"}'
>>> # Full OpenAPI docs at http://localhost:8000/docs

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

import errno
import sys
from pathlib import Path
from typing import Literal

try:
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import RedirectResponse
except ImportError as exc:  # pragma: no cover - dependency guard
    raise ImportError(
        "The FastAPI HTTP surface could not import fastapi, which is a base "
        "dependency since 2026-11-01 -- so this is a broken install rather "
        "than a missing extra. Reinstall with: "
        "pip install 'sprezzature-accessibility'"
    ) from exc

from pydantic import BaseModel, Field

# The rules live in the scripts package, which is where the command line
# reaches them too; importing rather than re-implementing is the whole point.
# Two layouts, one import. In this checkout the modules sit in scripts/;
# installed from a wheel they ship as the sprezzature_accessibility_scripts package.
# Either way what goes on the path is the directory holding them, because
# they import each other by bare name — that is the same property that lets
# each one run on its own out of a downloaded zip.
_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if not _SCRIPTS.is_dir():  # pragma: no cover - installed layout
    import sprezzature_accessibility_scripts

    _SCRIPTS = Path(sprezzature_accessibility_scripts.__file__).resolve().parent
sys.path.insert(0, str(_SCRIPTS))
from lint_a11y import ALL_RULES, fix_html, lint_html, severity, unknown_rules  # noqa: E402
from text_spacing_preset import DEFAULT_MEASURE_CH, build_preset  # noqa: E402

from . import __version__ as _VERSION  # noqa: E402
from ._alt_source import SourceRefused, SourceUnreachable, checked_source  # noqa: E402

app = FastAPI(
    title="sprezzature Accessibility API",
    description=(
        "HTTP surface for sprezzature-accessibility: a WCAG-oriented HTML "
        "linter covering images, controls, headings, motion and time-based media."
    ),
    version=_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
)


#: Longest HTML accepted in one request, in characters. A 7 MB page lints in
#: about ten seconds; the cap keeps one request from holding a worker for
#: minutes, and is far above any page a person writes by hand.
MAX_HTML_CHARS: int = 10_000_000


class LintRequest(BaseModel):
    """Body for ``POST /v1/lint``."""

    html: str = Field(
        max_length=MAX_HTML_CHARS,
        description="HTML source. A fragment is fine; no document wrapper required.",
    )
    ignore: list[str] = Field(
        default_factory=list,
        description=(
            "Rule identifiers to suppress, e.g. [\"color-only-state\"]. An id "
            "that is not a rule is refused with a 422, never silently dropped."
        ),
    )


def _checked_ignore(ignore: list[str]) -> set[str]:
    """The ignore list as a set, or a 422 naming the ids that are not rules."""
    ignored = set(ignore)
    unknown = unknown_rules(ignored)
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=(
                f"unknown rule id(s) in ignore: {', '.join(unknown)}. "
                f"GET /v1/rules lists the known ones."
            ),
        )
    return ignored


def _rows(findings: list) -> dict:
    """Findings as JSON rows, with counts by severity."""
    rows = [
        {
            "line": f.line,
            "rule": f.rule,
            "severity": severity(f.rule),
            "message": f.message,
        }
        for f in findings
    ]
    return {
        "findings": rows,
        "errors": sum(1 for r in rows if r["severity"] == "error"),
        "warnings": sum(1 for r in rows if r["severity"] == "warning"),
    }


@app.get(
    "/health",
    tags=["meta"],
    operation_id="health",
    summary="Check that this accessibility server is up",
)
def health() -> dict:
    """
    Liveness probe — no dependency check, just proves the app is up.

    Call this only to diagnose a connection problem.

    Returns
    -------
    dict
        ``{"status": "ok"}``.
    """
    return {"status": "ok"}


@app.get(
    "/v1/rules",
    tags=["meta"],
    operation_id="list_rules",
    summary="List the accessibility rules this linter checks",
)
def rules() -> dict:
    """
    Every rule this build knows, with its severity.

    Call this to answer "what do you actually check", and before using
    `lint_html`'s `ignore` list -- a rule id that does not exist is refused,
    so read the names here rather than guess them.
    It also draws the boundary honestly: what is not in this list is not
    checked, and a clean lint is not a claim of WCAG conformance.

    Returns
    -------
    dict
        ``{"rules": [{"id": ..., "severity": "error" | "warning"}, ...]}``.
    """
    return {
        "rules": [
            {"id": name, "severity": severity(name)}
            for name in sorted(ALL_RULES)
        ]
    }


@app.post(
    "/v1/lint",
    tags=["actions"],
    operation_id="lint_html",
    summary="Find accessibility faults in a page's HTML",
)
def lint(request: LintRequest) -> dict:
    """
    Lint a string of HTML and report every violation found.

    This is the tool for "check this for accessibility", "a11y lint", "is
    this WCAG-friendly", "missing alt", "unlabelled input", "vérifie
    l'accessibilité" -- and the one to run over any markup you just wrote,
    before showing it to anyone.

    It reads the source only: no browser, no runtime DOM, so it is fast and
    deterministic, and it cannot see what JavaScript builds, what focus does,
    or what colour contrast computes to. A clean result means "none of the
    listed rules fired", never "this page is accessible". Say that when you
    report it, and send colour questions to sprezzature-colors.

    Parameters
    ----------
    request : LintRequest
        The markup and any rules to suppress.

    Returns
    -------
    dict
        ``findings`` (line, rule, severity, message), plus counts by
        severity so a caller can fail a build on ``errors`` alone.
    """
    return _rows(lint_html(request.html, _checked_ignore(request.ignore)))


class FixRequest(LintRequest):
    """Body for ``POST /v1/fix``: the markup, rules to leave alone, and a preview switch."""

    dry_run: bool = Field(
        default=False,
        description=(
            "Count the fixes that would apply and return the HTML unchanged, "
            "as `--dry-run` does on the command line."
        ),
    )


@app.post(
    "/v1/fix",
    tags=["actions"],
    operation_id="fix_html",
    summary="Repair the mechanical accessibility faults in a page's HTML",
)
def fix(request: FixRequest) -> dict:
    """
    Apply the six mechanical fixes to a string of HTML and return it.

    The same repair as `sprezzature-accessibility-lint --fix`: add `lang` to
    `<html>` (detected from the page text), drop redundant `role` and
    `aria-hidden` from a decorative image, demote a positive `tabindex` to 0,
    take `aria-hidden` off a control a keyboard reaches, add the
    reduced-motion guard to an animation, and remove tight tracking from body
    text. Idempotent. Every other finding (an empty button, a missing label,
    a skipped heading) needs a human and is returned in `findings`.

    Returns
    -------
    dict
        ``html`` (repaired, or unchanged on a dry run), ``applied``,
        ``skipped`` (findings with no fixer), and the remaining findings with
        counts by severity.
    """
    fixed, applied, skipped, remaining = fix_html(
        request.html, _checked_ignore(request.ignore), dry_run=request.dry_run
    )
    return {"html": fixed, "applied": applied, "skipped": skipped, **_rows(remaining)}


class ReadingRequest(BaseModel):
    """Body for ``POST /v1/reading-css``; every field has the command line's default."""

    attr: str = Field(default="data-text-spacing", description="Toggle attribute name.")
    value: str = Field(default="comfortable", description="Toggle attribute value.")
    line_height: float = Field(default=1.5, ge=0, description="WCAG 1.4.12 minimum: 1.5.")
    letter_spacing: float = Field(default=0.12, ge=0, description="In em. WCAG 1.4.12 minimum: 0.12.")
    word_spacing: float = Field(default=0.16, ge=0, description="In em. WCAG 1.4.12 minimum: 0.16.")
    paragraph_spacing: float = Field(default=2.0, ge=0, description="In em. WCAG 1.4.12 minimum: 2.0.")
    measure: int = Field(
        default=DEFAULT_MEASURE_CH, ge=0,
        description="Longest line, in characters (ch). 0 leaves the width alone.",
    )
    spacing_only: bool = Field(
        default=False, description="Only the WCAG 1.4.12 text-spacing block."
    )


@app.post(
    "/v1/reading-css",
    tags=["actions"],
    operation_id="reading_css",
    summary="Write the opt-in comfortable-reading CSS for dyslexic readers",
)
def reading_css(request: ReadingRequest) -> dict[str, str]:
    """
    The CSS preset `sprezzature-accessibility-reading` prints, as a string.

    WCAG 1.4.12 text spacing (line height, letter, word and paragraph
    spacing), then lines bounded to `measure` characters, start-aligned,
    upright and in their own case, all switched on by
    `[attr="value"]` on an ancestor. The make-side counterpart of the
    `body-text-*` reading rules.

    Returns
    -------
    dict
        ``{"css": ...}``. A 422 when ``attr`` is not an attribute name.
    """
    try:
        css = build_preset(
            attr=request.attr,
            value=request.value,
            line_height=request.line_height,
            letter_spacing_em=request.letter_spacing,
            word_spacing_em=request.word_spacing,
            paragraph_spacing_em=request.paragraph_spacing,
            measure_ch=request.measure,
            spacing_only=request.spacing_only,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"css": css}


@app.get("/docs-redirect", include_in_schema=False)
def docs_redirect() -> RedirectResponse:
    """Convenience redirect to the interactive API docs."""
    return RedirectResponse(url="/docs")


#: What each purpose is for, in the words the decision tree uses. Served
#: rather than documented only, because a caller choosing a ``kind`` is
#: making the one judgement the model cannot make for them.
KIND_HELP: dict[str, str] = {
    "informative": "Carries meaning the surrounding text does not. Describe it.",
    "decorative": "Adds nothing a reader would miss. Takes alt=\"\" — no words.",
    "functional": "Is a control or a link. Describe the *action*, not the picture.",
    "text": "Is words as an image. Transcribe them.",
    "complex": "A chart or diagram. Short alt plus a long description nearby.",
    "group": "One of several images that only make sense together.",
}


def _engine_constants() -> tuple[str, int]:
    """``DEFAULT_BASE`` and ``MAX_CHARS`` read from the engine's source.

    Used only when the engine cannot be imported, so the schema still states
    the engine's real limit instead of a copy that drifts: the copy here said
    125 while the engine cut at 150. Read as literals with :mod:`ast`, which
    runs none of the engine's imports.
    """
    import ast

    source = (_SCRIPTS / "alt_from_ollama.py").read_text(encoding="utf-8")
    found: dict[str, object] = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id in {"DEFAULT_BASE", "MAX_CHARS"} and node.value is not None:
                found[node.target.id] = ast.literal_eval(node.value)
    return str(found["DEFAULT_BASE"]), int(found["MAX_CHARS"])  # type: ignore[call-overload]


# ── The drafting half ────────────────────────────────────────────────────
#
# Its dependencies are in the base install since 2026-11-01. If they still fail
# to import (a broken install), the failure is reported per request as a 503
# rather than at import, so `GET /health` and the lint keep answering.
try:
    from sprezzature_accessibility import (
        DEFAULT_BASE,
        KINDS,
        MAX_CHARS,
        describe,
        describe_long,
        detect_lang,
    )
    _ALT_READY = True
except ImportError:  # pragma: no cover - dependency guard
    _ALT_READY = False
    DEFAULT_BASE, MAX_CHARS = _engine_constants()
    from sprezzature_accessibility import KINDS


class AltRequest(BaseModel):
    """One image, and the single judgement the model cannot make for you."""

    src: str = Field(
        description="Path or URL to the image. Ignored when kind is 'decorative'.",
        examples=["hero.jpg"],
    )
    kind: Literal[
        "informative", "decorative", "functional", "text", "complex", "group"
    ] = Field(
        default="informative",
        description="Image purpose, per the W3C alt decision tree.",
    )
    lang: str | None = Field(
        default=None,
        description="BCP-47 base tag. Omit to detect from the environment.",
        examples=["fr"],
    )
    context: str = Field(
        default="",
        description=(
            "Surrounding-text hint. For kind='functional' this is where you "
            "name the action or destination."
        ),
    )
    resize: int = Field(
        default=1024, ge=0,
        description="Longest edge sent to the model, in pixels. 0 disables resizing.",
    )
    model: str | None = Field(
        default=None,
        description=(
            f"Model id on the OpenAI-compatible server. Omit for the configured "
            f"vision model, {DEFAULT_BASE} when none is set."
        ),
    )
    vocabulary: list[str] | None = Field(
        default=None,
        description="Project spellings to bias toward instead of a near-miss.",
    )
    long: bool = Field(
        default=False,
        description=(
            "Return a long description as well — what a 'complex' image needs "
            "beside its short alt."
        ),
    )


class AltResponse(BaseModel):
    """The draft, and enough context to judge it."""

    alt: str = Field(description=f"Alt text, at most {MAX_CHARS} characters.")
    long: str | None = Field(
        default=None, description="Long description, when it was asked for."
    )
    lang: str = Field(description="Language the text was written in.")
    kind: str = Field(description="Purpose the caller declared.")
    draft: bool = Field(
        default=True,
        description=(
            "Always true. A model cannot know what an image is for on your "
            "page; verify before committing."
        ),
    )


@app.get(
    "/v1/kinds",
    tags=["meta"],
    operation_id="list_kinds",
    summary="List the six image purposes alt text is written against",
)
def list_kinds() -> dict[str, str]:
    """The six image purposes, each with what it is for.

    Published because choosing between them is the caller's decision and the
    whole quality of the result rests on it.
    """
    return {kind: KIND_HELP[kind] for kind in KINDS}


@app.post(
    "/v1/alt",
    tags=["actions"],
    operation_id="draft_alt_text",
    summary="Draft alt text for one image with a local vision model",
)
def draft_alt_text(request: AltRequest) -> AltResponse:
    """Draft alt text for one image.

    Raises
    ------
    HTTPException
        ``502`` when the local model cannot be reached or refuses the
        request. Reported as a gateway error rather than a server error
        because the failure is upstream of this process, and the fix is to
        start the model server rather than to retry here. ``404`` when the image
        cannot be read, as a file or as a URL; ``413`` when it is larger
        than the drafter reads (64 MB). ``403`` when ``src`` is a path
        outside the root or a URL on a non-public host (see ``_alt_source``).
    """
    if not _ALT_READY:
        raise HTTPException(
            status_code=503,
            detail=(
                "the drafting half did not import. Its dependencies "
                "(best-engine-ai-helper, wallet-helper) are in the base "
                "install since 2026-11-01, so this is an incomplete install "
                "rather than a missing extra: pip install "
                "sprezzature-accessibility. The audit routes above keep "
                "working either way, which is why this is a 503 and not a "
                "crash at import."
            ),
        )
    # The drafter opens any path and fetches any URL, which the command line
    # wants. Over HTTP the caller is whoever reaches the port, so the source
    # is checked first: a path under the root, a URL on a public host.
    src = request.src
    if request.kind != "decorative":
        try:
            src = checked_source(request.src)
        except SourceRefused as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except SourceUnreachable as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    language = request.lang or detect_lang()
    try:
        alt = describe(
            src,
            kind=request.kind,
            lang=language,
            context=request.context,
            resize=request.resize,
            model=request.model,
            vocabulary=request.vocabulary,
        )
        # No `vocabulary` here: `describe_long` does not take one. The long
        # description is prose a reader will read in full, where a near-miss
        # spelling is visible and correctable; the short alt is a single
        # attribute nobody re-reads, which is where the bias earns its place.
        long_text = (
            describe_long(
                src,
                kind=request.kind,
                lang=language,
                context=request.context,
                resize=request.resize,
                model=request.model,
            )
            if request.long
            else None
        )
    except SystemExit as exc:
        # The script layer exits on an unreachable model; over HTTP that has
        # to become a status code, not a dead worker. Exit 1 is the other
        # failure it reports: the model client is missing from the install,
        # which no amount of starting a server repairs, so it is a 503 like the
        # import guard above rather than a 502 that points at the server.
        if exc.code == 1:
            raise HTTPException(
                status_code=503,
                detail=(
                    "the model client (best-engine-ai-helper) is missing from "
                    "this install. It is a base dependency: pip install "
                    "sprezzature-accessibility."
                ),
            ) from exc
        raise HTTPException(
            status_code=502,
            detail=(
                f"the vision model could not be reached (exit {exc.code}). "
                f"Is an OpenAI-compatible server running at the address in "
                f"BEST_LLM_BASE_URL, and does it hold a vision model?"
            ),
        ) from exc
    except OSError as exc:
        # Wider than FileNotFoundError: a URL that does not answer is a
        # URLError, and a directory is an IsADirectoryError. Both are OSError
        # and both were a bare 500. The model's own failures do not arrive
        # here: the engine turns them into the SystemExit above.
        if exc.errno == errno.EFBIG:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if not alt and request.kind != "decorative":
        # Only a decorative image has an empty alt by design. For any other
        # kind the model answered with nothing usable, upstream of here.
        raise HTTPException(
            status_code=502,
            detail="the vision model replied with no usable alt text; retry, "
            "or send a context hint naming what the image shows",
        )
    return AltResponse(alt=alt, long=long_text, lang=language, kind=request.kind)
