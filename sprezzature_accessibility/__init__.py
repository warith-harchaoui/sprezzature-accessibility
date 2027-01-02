"""
sprezzature-accessibility — static HTML accessibility linter.

Two halves of one job — **audit** what a page gets wrong about
accessibility, and **make** the content it is missing.

The audit half: forty-four rules from WCAG (Web Content Accessibility Guidelines) and
WAI-ARIA (the W3C's accessible-widget attribute vocabulary), each
decidable by reading the HTML source alone, with no browser involved:
missing alt text, unlabelled inputs, empty buttons, onclick divs,
missing dialog close, lang attribute, heading order, color-only state,
motion-reduce guards, five checks on time-based media (captions,
track language, media controls), and eight on how running text reads
for a dyslexic reader (letter-spacing, justification, centring, italic,
capitals, line height, line length, underline), plus the Vercel Web
Interface Guidelines a source read decides (zoom lock, focus outline,
paste, autocomplete, icon names, dark mode, translation, image size).
Six of the forty-four also ship a
mechanical fixer. The lint imports the standard library only (plus
langdetect when it is installed). Pairs with axe-core /
Pa11y, which check the page after a browser has rendered it (the
"runtime DOM"), for the failures that only show up there.

The make half, in the base install since 2026-11-01: draft W3C-conformant alt text
for an image with a local vision model, following the WAI image-purpose
decision tree. It arrived when ``sprezzature-vision`` was folded in here
— auditing a page for missing alt text and writing the alt text are two
halves of one job, and splitting them across two packages meant the
audit could only ever say what was wrong.
"""

__version__ = "1.9.0"
__author__ = "Warith HARCHAOUI"
__email__ = "warithmetics@deraison.ai"
__license__ = "BSD-3-Clause"

from typing import Any  # noqa: E402

from sprezzature_accessibility_scripts.lint_a11y import (  # noqa: E402
    ALL_RULES,
    Finding,
    fix_file,
    fix_html,
    lint_file,
    lint_html,
    severity,
)

#: Image purposes from the W3C alt-text decision tree, in the order the tree
#: asks about them. Exported because every surface needs the same list: the
#: command lines validate against it, the API publishes it as an enum, and the
#: MCP tool schema is derived from the API.
KINDS: tuple[str, ...] = (
    "informative",
    "decorative",
    "functional",
    "text",
    "complex",
    "group",
)

#: Names served lazily from the drafting half. They are in the base install,
#: but importing them eagerly would put the model client on the import path of
#: ``import sprezzature_accessibility``, and the lint's case is that it loads
#: nothing beyond the standard library: milliseconds, no browser, any
#: pre-commit hook, including the ``--no-deps`` install the README documents.
_ALT_EXPORTS = {
    "DEFAULT_BASE", "MAX_CHARS", "describe", "describe_long", "detect_lang",
    "compose_vocabulary_hint", "load_image_bytes", "long_prompt_for",
    "maybe_resize", "pick_default_model", "post_process", "prompt_for",
    "surrounding_text",
}


def __getattr__(name: str) -> Any:
    """Resolve a drafting export on first use, per PEP 562.

    A caller who only lints never triggers this, and so never loads the model
    client. A caller who asks for ``describe`` on a broken install (the
    ``--no-deps`` hook install, say) gets a sentence naming the install command
    rather than a bare ImportError about a module they have never heard of.
    """
    if name == "build_preset":
        # Lazy as well: its module imports click for its command line, and
        # ``import sprezzature_accessibility`` stays standard-library only.
        from sprezzature_accessibility_scripts.text_spacing_preset import build_preset
        return build_preset
    if name not in _ALT_EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    try:
        if name == "surrounding_text":
            from sprezzature_accessibility_scripts._vocab import surrounding_text
            return surrounding_text
        import sprezzature_accessibility_scripts.alt_from_ollama as engine
    except ImportError as exc:
        raise ImportError(
            f"`{name}` belongs to the alt-text drafting half of this package, "
            f"whose dependencies are in the base install but missing here "
            f"(a --no-deps install, or a broken one). Reinstall with: "
            f"pip install sprezzature-accessibility"
        ) from exc
    return getattr(engine, name)


from sprezzature_accessibility._skill import skill_path  # noqa: E402

__all__ = [
    "skill_path",
    # audit
    "ALL_RULES",
    "Finding",
    "fix_file",
    "fix_html",
    "lint_file",
    "lint_html",
    "severity",
    # make
    "build_preset",
    # make
    "KINDS",
    *sorted(_ALT_EXPORTS),
    "__version__",
]
