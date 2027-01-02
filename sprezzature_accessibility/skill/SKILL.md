---
name: sprezzature-accessibility
description: >-
  Static HTML accessibility lint **and** the alt text it tells you is
  missing. 44 rules read from source, no browser: missing
  alt, unlabelled inputs, empty buttons, clickable div, dialog close,
  lang, heading order, colour-only state, motion guards, captions,
  focus outline,
  text a dyslexic reader struggles with (justified, italic, capitals,
  tight or overlong lines); JSON / exit codes for CI. `--fix-alt` drafts
  the alt with a local vision model from the image and its page. Use
  it whenever you are holding HTML, above all HTML you just wrote. Trigger
  phrases: "a11y lint", "check this HTML for accessibility", "WCAG
  compliance", "missing alt", "write alt text", "describe this image",
  "unlabelled input", "fix accessibility". Not this one when: the question
  is contrast or colour-blindness (sprezzature-colors), captions for speech
  (sprezzature-audio), or how the interface feels (sprezzature-ux-laws).
  NOT a replacement for axe-core / Pa11y / Lighthouse. The exhaustive
  trigger catalogue is in `references/triggers.md`.
license: BSD-3-Clause
compatibility: >-
  Runtime: Claude.ai, Claude Code, OpenCode. Python 3.10 to 3.13, one
  `pip install sprezzature-accessibility`. The lint imports only the
  standard library: no browser, no network. Drafting alt text also needs
  an OpenAI-compatible server holding a vision model (llama-server, vLLM,
  LM Studio, Ollama); `sprezzature-accessibility-install-alt` checks it.
metadata:
  author: Warith HARCHAOUI
  version: 1.9.1
---

> The tools below ship as the standalone package
> [`sprezzature-accessibility`](https://github.com/warith-harchaoui/sprezzature-accessibility)
> (`pip install sprezzature-accessibility`, everything in one install),
> invoked as `sprezzature-accessibility <tool>` or `make-a11y <tool>` (one
> click command, two names) over five tools: `lint`, `reading` (alias
> `text-spacing`), `alt`, `install-alt`. Each is also its own command
> (`sprezzature-accessibility-lint` and so on), which is what a script should
> call. This SKILL.md is the agent contract, and it ships inside that package,
> at `sprezzature_accessibility/skill/`:
> `sprezzature-accessibility-skill --install` copies it into
> `~/.claude/skills` (`--agent opencode` for `~/.opencode/skills`).

# sprezzature-accessibility: static HTML a11y lint and alt-text drafting

## Audience and positioning

Solo developers and small teams who:

- Need a **pre-commit gate** that fails fast on accessibility regressions in
  HTML source: no browser, no runtime DOM (Document Object Model, the live tree of elements a browser builds from the page), no waiting
  for a continuous-integration (CI, the automatic checks a server runs on every change pushed to a repository) container to start a headless Chromium.
- Want the gate light: the lint imports only the Python standard library, and
  a hook can install it as three packages
  (`pip install --no-deps sprezzature-accessibility os-helper`, then `pip install click`).
- Have no designer or quality-assurance (QA, the people who test a product before it ships) team, and want the static-decidable rules covered
  automatically before the diff lands, and the missing alt text drafted.

This skill is **not** a substitute for runtime DOM testing. Pair it with
**axe-core** / **Pa11y** / **Lighthouse** for runtime checks (dynamic ARIA (Accessible Rich Internet Applications, HTML attributes that
tell a screen reader what an element is, such as role="dialog") states, focus traps after `dialog.showModal()`, colour contrast after a
runtime theme switch, name/role/value after portal mounts), and with manual
screen-reader passes for what only a person can verify (logical reading
order, announcement of live regions).

## Two modes: make and audit

| Mode | Tool | Purpose |
|---|---|---|
| **Make**: repair the mechanically fixable rules | `sprezzature-accessibility-lint --fix` | Six fixers: adds `lang` to `<html>` (the language is detected from the page text; left unfixed when it cannot be), strips redundant `role="presentation"` / `aria-hidden="true"` from decorative `<img alt="">`, demotes `tabindex="N>0"` to `tabindex="0"`, strips `aria-hidden` from focusable interactive elements, appends `motion-reduce:animate-none` to animated elements, strips `tracking-tight`/`tracking-tighter` from body text. Idempotent. `--dry-run` previews and always exits 0. |
| **Make**: draft the alt the audit says is missing | `sprezzature-accessibility-lint --fix-alt` | For every `<img>` with no `alt`, drafts one with the local vision model, from the image **and the text around it in that same page**, plus the proper nouns the page uses. Language: `--alt-lang`, else the page's `<html lang>`, else detection on the page text, else the environment locale. Remote or missing images are left alone and reported. Separate from `--fix` on purpose: that one is mechanical, offline and idempotent; this calls a model and writes prose a person should read. |
| **Make**: draft alt for one image | `sprezzature-accessibility-alt` (alias `make-alt`) | Same engine, one image at a time, with `--kind` (the six purposes of an image defined by the W3C (World Wide Web Consortium, the body that writes the web's standards)), `--context`, `--lang`, `--longdesc`, `--in DOC`, `--vocab`, `--vocab-from`, `--auto-project`, `--resize`, `--no-cache`. Alt text on stdout, capped at 150 characters. |
| **Make**: opt-in comfortable-reading CSS (Cascading Style Sheets, the language that sets a web page's colours, fonts and layout) for dyslexic readers and everyone else | `sprezzature-accessibility-reading` (first name, still installed: `sprezzature-accessibility-text-spacing`) | Emits the reading preset: the WCAG (Web Content Accessibility Guidelines, the international rules a web page must follow to be usable by people with disabilities) 1.4.12 Text Spacing minimums (line height 1.5, letter spacing 0.12em, word spacing 0.16em, paragraph spacing 2em) for the body-text tags the linter checks, then lines bounded to 70 characters, start-aligned, upright and in their own case (WCAG 1.4.8, British Dyslexia Association style guide). `--measure` sets the line length (0 leaves it), `--spacing-only` prints the 1.4.12 block alone; `--attr`, `--value`, `--out` and one flag per value. No font is set: "dyslexia fonts" have no reading benefit in the studies. |
| **Audit**: gate before ship | `sprezzature-accessibility-lint` | Forty-four static rules over HTML, listed below. Exit 1 on any finding, 0 on a clean run, 2 on a usage error such as a path that does not exist or a file it cannot read; `--json` for CI, one envelope `{ok, data, error}` with each finding and its severity in `data`; `--ignore` takes rule ids and refuses one that is not a rule; `--list-rules` prints them. |

The thirty-eight rules without a fixer are *passed through* by `--fix`: they need
a content decision nothing here can make for the user. `img-missing-alt` is
the one of them that `--fix-alt` repairs, because the drafting half can look
at the image and at the page around it. `sprezzature-ui` covers semantic HTML
generation.

A green static lint is not WCAG compliance; it catches the
static-decidable rules before the diff lands.

## What the lint catches

Forty-four rules decidable from the HTML source, no JavaScript execution
required (the ids used by `--ignore` and the JSON (JavaScript Object Notation, a text format in which programs store data as named fields, such as {"name": "Paris"}) output in parentheses):

1. `<img>` without `alt` attribute (`img-missing-alt`).
2. `alt=""` paired with `role="presentation"` or `aria-hidden="true"`,
   redundant (`img-redundant-aria`, warning).
3. `<a>` without `href` (`a-missing-href`).
4. `<a>` with no accessible name (`a-empty`).
5. `<button>` with no accessible name and no `<svg>` / `<img>` child
   (`button-empty`).
6. `<div onclick>` / `<span onclick>` without `role="button"` and
   `tabindex` (`div-onclick`).
7. `<input>` without a `<label>` (wrapping or `for=`) and without
   `aria-label` or `aria-labelledby`; hidden, submit, button, reset and image inputs are exempt
   (`input-missing-label`).
8. `<dialog>` without a close mechanism (`dialog-missing-close`).
9. `<html>` missing the `lang` attribute (`html-missing-lang`).
10. `tabindex` ≥ 1 anywhere (`tabindex-positive`).
11. `aria-hidden="true"` on an interactive element a keyboard can still
    reach (`aria-hidden-interactive`).
12. Heading levels that skip downward, e.g. `<h2>` → `<h4>`
    (`heading-skip`).
13. A Tailwind red / green token with no icon or text carrying the same
    information (`color-only-state`, warning).
14. `animate-spin` / `-ping` / `-pulse` / `-bounce`,
    `transition-transform` or `transition-all` without a
    `motion-reduce:` peer (`motion-no-reduce-guard`, warning).
15. Negative letter-spacing (`tracking-tight` / `tracking-tighter`) on
    running body text (`body-text-tracking-tight`, warning, WCAG 1.4.12).
16. `<video>` with sound and no captions or subtitles track
    (`video-missing-captions`, WCAG 1.2.2).
17. `<audio>` with no track and no accessible name pointing at a
    transcript (`audio-missing-transcript`, WCAG 1.2.1).
18. `<track>` without `srclang` (`track-missing-srclang`, warning).
19. `<video>` / `<audio>` without `controls` (`media-missing-controls`,
    WCAG 2.1.1).
20. `autoplay` without `muted` (`media-autoplay-sound`, WCAG 1.4.2).

Seven more on reading, for dyslexic readers and other reading difficulties
(WCAG 1.4.8 Visual Presentation, level AAA, and the British Dyslexia
Association style guide; all warnings). They follow the cascade: Tailwind
classes on the element or an ancestor, with breakpoint prefixes, `style`
attributes and the page's own `<style>` blocks, never a linked stylesheet.
Running text is a `p`, `li`, `dd`, `blockquote`, `td` or `figcaption` of 15
words or more, display type (30px and up) exempt.

21. Justified running text (`body-text-justified`; WCAG failure F88).
22. A centred paragraph of 30 words or more (`body-text-centered-long`).
23. 15 words or more in italic (`body-text-italic-long`); emphasis of a few
    words passes.
24. 15 words or more in capitals, by `uppercase` or typed so
    (`body-text-all-caps-long`); an eyebrow label passes.
25. Line height under 1.5 on running text (`body-text-leading-tight`),
    including the line height Tailwind's `text-xs` / `text-sm` / `text-xl`
    bring with them.
26. Lines over 80 characters (`body-text-line-too-long`), worked out from
    `max-w-*`, padding and grid columns; `max-w-prose` passes.
27. Underlined text that is not a link (`text-underline-not-link`).

From the Vercel Web Interface Guidelines, quiet wherever the source leaves a doubt:

28. Zoom blocked by the viewport (`viewport-zoom-disabled`).
29. Focus outline removed with nothing drawn in its place (`focus-outline-removed`).
30. Paste cancelled by an inline `onpaste` (`input-paste-blocked`).
31. Personal field with no `autocomplete` (`input-missing-autocomplete`, warning).
32. E-mail, phone or URL field left at `type="text"` (`input-type-generic`, warning).
33. Icon-only button or link with no name (`icon-control-unnamed`).
34. Click handler with no keyboard twin (`onclick-missing-keyboard`).
35. `<label for>` pointing at no element (`label-for-missing-target`).
36. Button whose click changes page (`button-navigates`, warning).
37. Right-to-left `lang` with no `dir` (`lang-rtl-missing-dir`, warning).
38. Navigation with no `<main>` and no skip link (`page-missing-bypass`, warning).
39. Looping autoplay video with no pause (`video-autoplay-loop-no-pause`).
40. CSS animation in a page that never reads reduced motion (`css-motion-no-reduce-guard`, warning).
41. Dark theme with no `color-scheme` (`dark-mode-missing-color-scheme`, warning).
42. Pinned header with no scroll padding (`sticky-header-no-scroll-padding`, warning).
43. Code without `translate="no"` (`code-missing-translate-no`, warning).
44. Image with no `width` and `height` (`img-missing-dimensions`, warning).

No rule asks for a "dyslexia font": OpenDyslexic and Dyslexie showed no
reading gain in controlled studies.

A video that is `muted` and has no `controls` counts as decorative and is
exempt from 16 and 19. The severities are the ones the HTTP (HyperText Transfer Protocol, the language a browser and a server speak each time a page loads) API (application programming interface, the requests one program can send another, such as render this chart) reports; the
command line exits 1 on any finding, warnings included.

> "Passed the static gate" ≠ "WCAG-compliant". State this when reporting
> results; everything dependent on the runtime DOM still needs a
> browser-based audit.

## Decision tree

| Trigger | Run |
|---|---|
| "a11y lint" / "check this HTML for accessibility" / "static a11y check" | `sprezzature-accessibility-lint <file-or-dir>` (forty-four rules, exit 1 on any finding). |
| "fix accessibility" | `sprezzature-accessibility-lint --fix <file-or-dir>`, then lint again; report what remains. |
| "missing alt" on a page / "img has no alt" | `sprezzature-accessibility-lint --fix-alt <file-or-dir>`; tell the user the alt texts are drafts to review. |
| "alt text" / "describe this image" for one image | `sprezzature-accessibility-alt [--kind informative\|decorative\|functional\|text\|complex\|group] [--lang fr] [--in DOC] [--vocab-from DIR] <src>`. |
| "text spacing" / "letter-spacing" / "comfortable reading CSS" | `sprezzature-accessibility-reading [--out reading.css]` (or its first name, `sprezzature-accessibility-text-spacing`). |
| "dyslexia" / "dyslexie" / "readability for dyslexic readers" / "is this readable" / "justified text" / "line length" / "line height" | `sprezzature-accessibility-lint <file-or-dir>` for the seven reading rules (plus `body-text-tracking-tight`), then `sprezzature-accessibility-reading` for the opt-in preset. Report that WCAG 1.4.8 is level AAA, and that the rules see Tailwind and inline CSS, not linked stylesheets. |
| The drafter cannot reach a model | `sprezzature-accessibility-install-alt` checks the server at `BEST_LLM_BASE_URL`; `--ollama` installs Ollama when no server answers. |
| "contrast audit" / "WCAG ratio" / "colorblind preview" | Not this skill: `sprezzature-colors` (`sprezzature-colors-contrast`, `sprezzature-colors-cvd`). |
| "captions" / "transcribe video" / "subtitle file" | Not this skill: `sprezzature-audio` (`sprezzature-audio-install`, then `sprezzature-audio-captions`). |

## The five surfaces

| Surface | Entry point |
|---|---|
| Library | `from sprezzature_accessibility import lint_file, lint_html, fix_file, fix_html, severity, ALL_RULES, build_preset, describe, describe_long, KINDS` |
| Command line | `sprezzature-accessibility` / `make-a11y` and the per-tool commands above; `sprezzature-accessibility tools` says which tools can run here |
| HTTP API (FastAPI) | `uvicorn sprezzature_accessibility.api:app`, or `docker compose up -d` (`--profile alt` adds an Ollama container as the model server) |
| MCP (Model Context Protocol, the protocol through which AI agents call tools in English) server | `sprezzature-accessibility-mcp [--host H] [--port P]`, endpoint at `/mcp` |
| Skill | this file, shipped in the package at `sprezzature_accessibility/skill/` (`sprezzature_accessibility.skill_path()`); `sprezzature-accessibility-skill` reports whether the installed copy is in step, `--install` refreshes it |

The MCP tools are the HTTP routes, named by their `operation_id`:

| MCP tool | Route | Use |
|---|---|---|
| `lint_html` | `POST /v1/lint` | Lint a string of HTML; findings with line, rule, severity, plus error and warning counts. |
| `fix_html` | `POST /v1/fix` | The six mechanical fixes applied to a string of HTML, returned with the findings left; `dry_run: true` counts them and changes nothing. |
| `reading_css` | `POST /v1/reading-css` | The comfortable-reading CSS preset, with the command line's options and defaults. |
| `list_rules` | `GET /v1/rules` | Every rule id and its severity. Read ids here before passing `ignore`: an unknown id is refused with a 422. |
| `list_kinds` | `GET /v1/kinds` | The six image purposes, each with what it is for. |
| `draft_alt_text` | `POST /v1/alt` | Draft alt text (and a long description with `long: true`) for one image; `src` is a path the server opens or a URL it fetches. 502 when the model is unreachable, 503 when the model client is missing from the install, 404 when the image cannot be read, 413 over 64 MB, 403 for a path outside the server's folder or a URL on a private network. |
| `health` | `GET /health` | Liveness; use only to diagnose a connection. |

`--fix-alt` and the model install are command-line only: they write to a
project or a machine. The mechanical repair and the reading CSS answer on
every surface, as `fix_html` and `reading_css` over HTTP and MCP.

## W3C image-purpose mapping

| Purpose | What it is | What this skill emits |
|---|---|---|
| **informative** | Conveys content (photos, illustrations carrying meaning) | Short description biased by the surrounding text. |
| **decorative** | Pure ornament, no information value | `alt=""`: no model call, nothing printed. |
| **functional** | Image acts as a control or link | Describes the *action or destination*, not the picture. |
| **text** | Image of text | Verbatim transcription of the text only. |
| **complex** | Charts, diagrams, infographics | Short alt, plus a long Markdown description with `--longdesc` (written to `<image>.longdesc.md`) for a `<figcaption>` or `aria-describedby` target. |
| **group** | Multiple images conveying one idea | One unified description across the set. |

When the caller does not pass `--kind`, the command uses `informative`.
`--fix-alt` drafts every image as `informative`; a person decides which
ones are really decorative.

## Model

The drafter needs the OpenAI API from a server, nothing else:
`POST /v1/chat/completions` with images, plus `GET /v1/models`. llama.cpp's
`llama-server`, vLLM, LM Studio, Ollama and the cloud providers all qualify.
The call goes through `best-engine-ai-helper`, to the address in
`BEST_LLM_BASE_URL` (`http://localhost:11434` by default; `OLLAMA_URL` still
works as an older name). For a server that asks for a key, set
`BEST_LLM_API_KEY`.

The model is `BEST_LLM_VISION` when set, else **`mistral-5-nano`** (Mistral 5 Nano),
the suite's one local model. When the server holds one model only, that model
answers, whatever the tag. The command line takes no model option (there is
**no `--model` flag**). `OLLAMA_MODEL` is honoured only as a test seam.

## Caching

Drafts are cached in a `wallet-helper` ledger under
`~/.cache/sprezzature-skill/alt/` by default. The key covers the image bytes
sent, the purpose, the output language, the context and the model tag, so
changing any of those produces a fresh draft. Two processes drafting the same
image share one model call. Override the cache root with
`SPREZZATURE_CACHE_DIR`; bypass it for one call with `--no-cache` or
everywhere with `SPREZZATURE_NO_CACHE=1`.

## When NOT to use this skill

- You need **runtime DOM-aware testing** (React-mounted components, dynamic
  ARIA states, focus management after async state change): use **axe-core**
  with Playwright.
- You need **a contrast audit or a colour-vision simulation**: use the
  companion `sprezzature-colors` skill.
- You need **captions or transcripts** from audio or video: use the companion
  `sprezzature-audio` skill. This skill only checks that a caption track is
  declared.
- You need to judge **how an interface feels**: `sprezzature-ux-laws`.

## References

- `references/lint-a11y.md`: the static linter's rule catalogue and CI
  integration.
- `references/triggers.md`: the exhaustive trigger catalogue.

## Commands

Shipped by the standalone
[`sprezzature-accessibility`](https://github.com/warith-harchaoui/sprezzature-accessibility)
package, the same one that ships this skill:

| Console entry point | Purpose |
|---|---|
| `sprezzature-accessibility` / `make-a11y` | Front door over the five tools, plus `tools` and `skill`. |
| `sprezzature-accessibility-lint` | Forty-four-rule static lint, `--fix`, `--fix-alt`. Exit 1 on any finding. **Not** a substitute for a runtime audit. |
| `sprezzature-accessibility-reading` / `sprezzature-accessibility-text-spacing` | The opt-in reading CSS preset (WCAG 1.4.12 spacing, then measure, alignment, upright type and own case), the make-side counterpart to the reading rules. |
| `sprezzature-accessibility-alt` / `make-alt` | Alt text for one image. |
| `sprezzature-accessibility-install-alt` | Checks that the configured server lists a vision model; `--ollama` installs Ollama, starts it, pulls the model. |
| `sprezzature-accessibility-mcp` | The MCP server over the HTTP API. |
| `sprezzature-accessibility-skill` | Says whether the installed copy of this skill is in step; `--install` copies it into `~/.claude/skills` (`--agent opencode`: `~/.opencode/skills`), `--path` prints where pip put it. |

## Companion skills

| You also need… | Install |
|---|---|
| WCAG contrast audit, CVD (colour-vision deficiency, the medical name for colour blindness: red and green that look alike, for instance) simulation, curated palette, perceptual lighten / darken | `sprezzature-colors` |
| Local WebVTT / SRT (SubRip, the most common subtitle file: numbered captions, each with a start and end time) captions via whisper.cpp | `sprezzature-audio` |
| Vanilla-JS + Tailwind UI (user interface, the screens, buttons and forms a person uses) generation | `sprezzature-ui` |
| Wrap a CLI (command-line interface, a program you run by typing a command in a terminal) in a GUI (graphical user interface, windows, buttons and forms you click instead of typing commands) | `sprezzature-cli-gui` |
| Markdown → website + meta + favicons + indexes | `sprezzature-publish` |
| Laws of UX (user experience, how using a product feels: quick and clear, or slow and confusing) audit | `sprezzature-ux-laws` |
