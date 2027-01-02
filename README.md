# sprezzature-accessibility

[![License](https://img.shields.io/badge/license-BSD--3--Clause-blue.svg)](https://github.com/warith-harchaoui/sprezzature-accessibility/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%20to%203.13-blue.svg)](https://www.python.org/)

[🇫🇷 LISEZMOI.md](https://github.com/warith-harchaoui/sprezzature-accessibility/blob/main/LISEZMOI.md) · 🇬🇧 README.md

[![logo](https://raw.githubusercontent.com/warith-harchaoui/sprezzature-accessibility/main/assets/logo.png)](https://sprezzature.ai/)

A web page is accessible when someone using a screen reader, a keyboard alone (no
mouse), or a browser's reduced-motion setting can still use it. This package checks
HTML source code for the mistakes that most often break that, and drafts the piece
of content those mistakes most often leave out: an `<img>` with no `alt` text is as
invisible to a screen reader as if the image were missing from the page.

Drop a [⭐️](https://github.com/warith-harchaoui/sprezzature-accessibility) on GitHub if my help deserves it.

The audit half is a static linter, reporting as text or JSON
(JavaScript Object Notation, plain text in named fields that a script can read: one entry per finding, with its rule, line and message): forty-four rules from WCAG (Web Content Accessibility
Guidelines, the standard of the W3C (World Wide Web Consortium, the body that writes the web's rules, the HTML language among them) that defines what "accessible" means for the web) and
the Web Accessibility Initiative's Accessible Rich Internet Applications (WAI-ARIA: the
attribute vocabulary, `role`, `aria-label` and the like, that lets custom widgets
describe themselves to assistive software), each one decidable by reading the HTML
text alone. No browser opens, no page renders, no JavaScript runs, so there is no
DOM (Document Object Model, the tree of elements a browser builds while rendering a
page) to inspect. The lint imports only the Python standard library, which is what
makes it fast enough for a pre-commit hook or a CI (continuous integration) step: a
deterministic gate before any change lands in production.

The rules cover missing alt text, unlabelled inputs, empty buttons, clickable
`<div>`s a keyboard cannot reach, dialogs with no keyboard way to close them, a
missing `lang` attribute (which breaks screen-reader pronunciation), heading levels
that jump instead of nesting in order, status shown by colour alone (a red/green
pair a colour-blind reader cannot tell apart), animations with no reduced-motion
guard, five checks on time-based media (captions, transcripts, unmuted autoplay,
keyboard controls and caption-track language), and eight checks on how running
text reads for a dyslexic reader: tight letter-spacing, justified text, long
centred paragraphs, long passages in italic or in capitals, line height under 1.5,
lines over 80 characters, and underlined text that is not a link.

The Vercel Web Interface Guidelines bring the rest, each read from source. They catch zoom
locked by the viewport, a focus outline removed without a replacement, blocked paste, personal
fields without `autocomplete` or with the wrong `type`, icon-only controls with no name. They
also catch click handlers a keyboard cannot fire, labels pointing nowhere, buttons that change
page, right-to-left text with no direction, a page with no way past its navigation. The last
group covers endless video with no pause, CSS animation that ignores reduced motion, a dark
theme that omits `color-scheme`, a pinned header over the focus, code that browser translation
would rewrite, images that make the text jump as they load.

Six of the forty-four rules
also ship a mechanical auto-fix (`--fix`), so the gate can repair what it safely
can instead of only reporting it.

The make half drafts the missing alt text with a vision model on any
OpenAI-compatible server (`mistral-5-nano`, Mistral 5 Nano, unless you name another), following the W3C
image-purpose decision tree. `--fix-alt` does it in place, from the image and the
text around it on the same page. With a server on your own machine, the images stay
on it. Every draft stays a draft: a person reads it before it is committed.

This package only ever reads source code, so it cannot catch what only shows up
once a page renders in a browser: keyboard focus order, screen-reader announcement
timing, colour contrast against a real background. Pair it with axe-core, Pa11y or
Lighthouse, which drive a real browser, for that layer. The two are complementary:
this one is the fast, no-browser first gate; those are the slower, browser-accurate
second pass.

## How it works

![Flow diagram. At the top, the HTML you are holding feeds two lanes. The left lane makes: it reads the page around an image, asks a local vision model, and writes the alt attribute back into the page. The right lane audits: it scans the source text with no browser, decides forty-four rules, and returns findings as text or JSON with exit code 1 on any finding. Both lanes meet in one outcome, a page a screen reader can read and a keyboard can reach.](https://raw.githubusercontent.com/warith-harchaoui/sprezzature-accessibility/main/assets/how-it-works.svg)

## Features

- 44 rules. They cover img, a, button, div/span, input, dialog, html, tabindex,
  aria, heading order, colour-only state, motion-reduce guards, time-based media
  (video captions, audio transcripts, unmuted autoplay, keyboard controls,
  caption-track language), reading for dyslexic readers (section “Reading for
  dyslexic readers”). The Vercel Web Interface Guidelines add the rest: zoom, focus
  outline, paste, autocomplete, icon names, keyboard twins of click handlers, dark
  mode, translation, image size.
- Auto-fix for 6 rules (`--fix`): `lang` detection and insertion, redundant aria
  removal, tabindex demotion, aria-hidden strip, motion-reduce guard append,
  tight-tracking strip. Idempotent: a second run applies nothing.
- Alt-text drafting (`--fix-alt` for a whole page, `sprezzature-accessibility-alt`
  for one image): six image purposes (informative, decorative, functional, text,
  complex, group), the page's own text as context, output capped at 150
  characters, results cached on disk.
- `sprezzature-accessibility-reading` (also installed under its first name,
  `sprezzature-accessibility-text-spacing`): the make-side counterpart to the
  reading rules. It emits an opt-in "comfortable reading" CSS (Cascading Style
  Sheets, the rules that set a page's colours, fonts and spacing) preset: the
  WCAG 1.4.12 Text Spacing minimums (line height 1.5, letter and word spacing,
  paragraph spacing), then lines bounded to 70 characters, text aligned to the
  start edge, upright and in its own case. `--spacing-only` prints the spacing
  block alone, as 1.5 did; `--measure` sets the line length.
- Text and JSON output, composable with jq or any CI parser.
- Exit code 1 on any finding, 0 on a clean run, 2 on a usage error such as a path
  that does not exist, a directory holding no `.html`, `.htm` or `.xhtml` file, or
  an `--ignore` id that is not a rule. A file the lint cannot read also exits 2,
  in one `Error:` line on stderr, as does a file that is not text (a picture).
  Usable as a pre-commit gate.
- `--json` prints one envelope, `{"ok": true, "data": {...}, "error": null}`,
  with the findings in `data`. Since 1.8.0, `--format json` is refused.
- A page saved as UTF-16 or UTF-32 is read by its byte-order mark, and a fix
  writes it back in the same encoding.
- Python 3.10 or later. The lint path imports the standard library only, plus
  `langdetect` when it is installed (the `html-missing-lang` fixer uses it to
  guess the page language).

## Install

One line, and it is everything: the lint, the alt-text drafter, the language
detector, the API (Application Programming Interface, a door for other programs: a
script sends a page and gets the findings back)
over HTTP (HyperText Transfer Protocol, the request-and-reply exchange a browser uses to fetch every page) and the MCP (Model Context Protocol, the protocol through which AI agents call tools in English)
server.

```bash
pip install sprezzature-accessibility
```

`pip install 'sprezzature-accessibility[dev]'` adds the test toolchain (pytest,
ruff) and nothing else.

The drafter also needs a model server, any one that speaks the OpenAI API:
llama.cpp's `llama-server`, vLLM, LM Studio, Ollama or a cloud provider. Point
`BEST_LLM_BASE_URL` at it (`http://localhost:11434` by default). Name the vision
model with `BEST_LLM_VISION` when the server holds several, then check what the
drafter will use.

```bash
export BEST_LLM_BASE_URL=http://localhost:8080
sprezzature-accessibility-install-alt
```

With no server at hand, `sprezzature-accessibility-install-alt --ollama` installs
Ollama (through Homebrew, the official Linux installer or winget on Windows),
starts it, then pulls `mistral-5-nano` (the exact Ollama tag of this model is still to be confirmed).

Images are downscaled before they are sent to the model: `--resize N` caps the
longest edge at N pixels (1024 by default, 0 sends the original bytes).

### For a pre-commit hook: three packages

The lint needs the standard library, click and the envelope module of os-helper.
That is why it fits in a pre-commit hook, where it runs in milliseconds with no
browser and no model behind it. Most of a full install is the HTTP and MCP
surfaces, which a hook has no use for. A hook therefore installs the lint alone:

```bash
pip install --no-deps sprezzature-accessibility os-helper
pip install click
```

That makes three packages on top of a fresh venv: click, this package and
os-helper without its own dependencies, since the lint reads only
`os_helper.envelope`. The count is a delta rather than a total on purpose. What
`venv` seeds belongs to the interpreter and differs by version (3.11 adds
setuptools, 3.13 does not). The delta is what this package can promise. On such
an install `--fix` cannot guess a page language (no `langdetect`), so it leaves
`html-missing-lang` for a person to fix.

This is tested on every push.
`tests/test_the_hook_install_is_the_lint_and_nothing_else.py` builds exactly that
venv, checks by name what landed in it, and runs the shipped
`sprezzature-accessibility-lint` against a page with a known defect. And
`tests/test_the_lint_stays_out_of_the_extra.py` checks that nothing on the lint
path imports the drafting dependencies.

## Quick start

```bash
# Lint a single page
sprezzature-accessibility-lint public/index.html

# Lint a directory recursively, exit 1 on any finding
sprezzature-accessibility-lint public/

# JSON output for CI pipeline consumption: one envelope {ok, data, error}
sprezzature-accessibility-lint --json public/index.html

# Suppress two rules
sprezzature-accessibility-lint --ignore heading-skip,motion-no-reduce-guard public/

# Auto-fix what can be fixed mechanically
sprezzature-accessibility-lint --fix public/

# Preview what --fix would change, without writing (always exits 0)
sprezzature-accessibility-lint --fix --dry-run public/

# Draft the missing alt text in place, then run the mechanical fixes
sprezzature-accessibility-lint --fix-alt public/

# Same, with the alt text written in French
sprezzature-accessibility-lint --fix-alt --alt-lang fr public/

# Also review the alt text that is there: a file name, a placeholder, a bare
# "logo", an opening "image of", the alt of the image beside it (alt-poor)
sprezzature-accessibility-lint --check-alt public/
```

`--fix-alt` drafts every `<img>` that has no `alt`, as an informative image, using
the text around that image in the same document and the proper nouns found in it.
Without `--alt-lang`, the language is the page's `<html lang>`, else the one
detected in the page text, else the environment locale (`ALT_LANG`, then `LC_ALL`,
then `LANG`). Remote images, images missing from disk and tags that span several
lines are left alone and reported. It runs before the mechanical fixes, so one invocation
leaves the page in its final state.

### One image at a time

```bash
sprezzature-accessibility-alt --kind informative photo.jpg
sprezzature-accessibility-alt --kind functional --context "Submit form" icon.png
sprezzature-accessibility-alt --kind complex --longdesc --in docs/chart.md chart.png
```

The alt text goes to stdout. `--kind decorative` prints nothing and calls no model:
a decorative image takes `alt=""`. `--longdesc` also writes a long description to
`<image>.longdesc.md`. `--in DOC`, `--vocab FILE`, `--vocab-from PATH` and
`--auto-project` give the model the spellings of the project's own names; without
`--lang`, the language is detected from that text. `--no-cache` bypasses the cache for one run. `make-alt` is another name for the
same command.

## The five surfaces

The same engine answers on five surfaces.

| Surface | Entry point |
|---|---|
| Library | `import sprezzature_accessibility` |
| Command line | `sprezzature-accessibility` (alias `make-a11y`) and one command per tool |
| HTTP API (FastAPI) | `uvicorn sprezzature_accessibility.api:app`, or `docker compose up` |
| MCP server | `sprezzature-accessibility-mcp` |
| Agent skill | `sprezzature_accessibility/skill/`, shipped inside the package; `sprezzature-accessibility-skill --install` puts it where the agent reads |

### Library

```python
from pathlib import Path

from sprezzature_accessibility import describe, fix_file, fix_html, lint_file, lint_html

for f in lint_file(Path("public/index.html")):
    print(f.line, f.rule, f.message)

applied, skipped, remaining = fix_file(Path("public/index.html"), dry_run=True)

# The same two on a string, as the HTTP API runs them
findings = lint_html('<img src="a.png">')
fixed, applied, skipped, remaining = fix_html('<html><body><p>Bonjour à tous, voici une page écrite en français.</p></body></html>')

alt = describe("hero.jpg", kind="informative", lang="fr", context="Careers page hero")
```

`ALL_RULES` holds the rule ids and `severity(rule)` says whether one is an error or
a warning; `build_preset()` returns the reading CSS. An id in `ignored` that is
not a rule raises `ValueError`.
`KINDS` lists the six image purposes. `describe_long` writes the long description
of a complex image. The drafting names (`describe`, `describe_long`, `detect_lang`,
`surrounding_text` and the rest of `__all__`) are loaded on first use, so
`import sprezzature_accessibility` stays as light as the lint.

### Command line

One front door, built on click, with two spellings and five tools, plus `tools`
and `skill`:

```bash
sprezzature-accessibility --help          # the tools, with what each does
sprezzature-accessibility tools           # which tools can run on this machine
sprezzature-accessibility skill           # is the installed agent skill in step?
sprezzature-accessibility lint public/    # same as sprezzature-accessibility-lint public/
make-a11y lint public/                    # the historical spelling of the same command
```

| What it does | Sub-command | Own command |
|---|---|---|
| Lint HTML; `--fix`, `--fix-alt`, `--check-alt`, `--dry-run`, `--json`, `--ignore`, `--alt-lang`, `--list-rules` | `lint` | `sprezzature-accessibility-lint` |
| Emit the comfortable-reading CSS preset (WCAG 1.4.12 spacing, 1.4.8 measure and alignment) | `reading` (or `text-spacing`) | `sprezzature-accessibility-reading` (or `sprezzature-accessibility-text-spacing`) |
| Draft alt text for one image | `alt` | `sprezzature-accessibility-alt` (alias `make-alt`) |
| Check the model server the drafter will use (`--ollama` installs one) | `install-alt` | `sprezzature-accessibility-install-alt` |
| Report or install the agent skill (see below) | `skill` | `sprezzature-accessibility-skill` |

Both front-door spellings resolve to one callable over one table
(`sprezzature_accessibility/_tools.py`), so a tool cannot be listed in one and
missing from the other. The per-tool commands are what a script or a hook should
call. Shell completion for bash and zsh is printed at the end of
`sprezzature-accessibility --help`. Every command, the per-tool ones and the MCP
server included, is click: one help layout, `-h` and `-V`, and exit code 2 on a
usage error.

### HTTP API

```bash
uvicorn sprezzature_accessibility.api:app --host 127.0.0.1 --port 8000
curl -s -X POST localhost:8000/v1/lint \
  -H 'content-type: application/json' \
  -d '{"html": "<img src=\"a.png\">"}'
```

| Route | operation_id | What it returns |
|---|---|---|
| `GET /health` | `health` | `{"status": "ok"}` |
| `GET /v1/rules` | `list_rules` | Every rule, with its severity |
| `POST /v1/lint` | `lint_html` | Findings for a string of HTML, with error and warning counts |
| `POST /v1/fix` | `fix_html` | The HTML with the six mechanical fixes applied (`dry_run` counts them and changes nothing), and the findings left |
| `POST /v1/reading-css` | `reading_css` | The comfortable-reading CSS preset, with the command line's options and defaults |
| `GET /v1/kinds` | `list_kinds` | The six image purposes, each with what it is for |
| `POST /v1/alt` | `draft_alt_text` | A drafted alt text, and a long description on request |

`POST /v1/lint` takes a string, never a URL: fetching on a caller's behalf would
turn it into an open proxy. `POST /v1/alt` is the exception: its `src` is a path the
server opens or an `http(s)` URL it fetches, so keep that port on a trusted network; `docker-compose.yml` publishes it on `127.0.0.1` only.
It answers 502 when the local model cannot be reached, 503 when the install is
missing the model client, 404 when the image cannot be read, as a file or as a
URL, 413 when it is larger than 64 MB. It answers 403 for a path outside the
folder the server runs in (`SPREZZATURE_ALT_ROOT` names another) or a URL on a
private network (`SPREZZATURE_ALT_ALLOW_PRIVATE_URLS=1` allows it). An `ignore` list naming a rule that
does not exist is refused with a 422, and so is an HTML string over ten million
characters. Interactive documentation is at `/docs`.

With Docker, `docker compose up -d` builds the image and serves the API on port
8000, with `./work` mounted at `/work`. `docker compose --profile alt up -d` also
starts an Ollama container as the drafter's model server. The compose file sets
`BEST_LLM_BASE_URL=http://ollama:11434`. Point it at another OpenAI-compatible
server to use that one instead. The drafter sends every model call to that
address, which is also the one an error names. The container runs
`sprezzature-accessibility-mcp`, so the same port answers both the HTTP routes
and the MCP endpoint at `/mcp`.

### MCP server

MCP (Model Context Protocol) lets an agent host call these routes as tools.

```bash
sprezzature-accessibility-mcp                      # 127.0.0.1:8000
sprezzature-accessibility-mcp --host 0.0.0.0 --port 9000
```

It serves the same FastAPI app with the MCP endpoint mounted at `/mcp`. The
tools are the routes above, named by their `operation_id`: `health`,
`list_rules`, `lint_html`, `fix_html`, `reading_css`, `list_kinds`,
`draft_alt_text`. The defaults come from
`SPREZZATURE_ACCESSIBILITY_HOST` and `SPREZZATURE_ACCESSIBILITY_PORT` when they are
set.

### Agent skill

A skill is the folder an agent reads to know when to reach for a tool and which
command to run: a `SKILL.md` and the references it opens once it has chosen. Claude
Code reads skills from `~/.claude/skills/`, OpenCode from `~/.opencode/skills/`.
This one ships inside the package, at `sprezzature_accessibility/skill/`, so
`pip install` carries all five surfaces.

```bash
sprezzature-accessibility-skill                         # report: is the installed copy in step?
sprezzature-accessibility-skill --install               # copy it into ~/.claude/skills
sprezzature-accessibility-skill --install --agent opencode   # into ~/.opencode/skills
sprezzature-accessibility-skill --path                  # where pip put it
```

`sprezzature-accessibility skill` is the same command under the front door. It
reports by default and writes nothing; `--install` moves any previous copy aside, to a
`skills-superseded/` folder beside the skills directory, before copying, because a folder left inside the
skills directory is itself read as a skill. From Python,
`sprezzature_accessibility.skill_path()` returns the folder.

## Rules

| Rule | Severity | Description |
|---|---|---|
| `img-missing-alt` | error | `<img>` without alt attribute |
| `img-redundant-aria` | warning | `alt=""` with redundant role/aria-hidden |
| `a-missing-href` | error | `<a>` without href (use `<button>`) |
| `a-empty` | error | `<a>` with no accessible name |
| `button-empty` | error | `<button>` with no accessible name |
| `div-onclick` | error | onclick div/span without role+tabindex |
| `input-missing-label` | error | `<input>`, `<select>` or `<textarea>` without associated label |
| `dialog-missing-close` | error | `<dialog>` without close affordance |
| `html-missing-lang` | error | `<html>` without lang attribute |
| `tabindex-positive` | error | tabindex >= 1 breaks DOM order |
| `aria-hidden-interactive` | error | aria-hidden on a still-focusable interactive element |
| `heading-skip` | error | headings skip levels downward |
| `color-only-state` | warning | red/green token with no icon or text |
| `motion-no-reduce-guard` | warning | animation without motion-reduce peer |
| `body-text-tracking-tight` | warning | tight letter-spacing on running text |
| `video-missing-captions` | error | `<video>` with audio and no `<track kind="captions">` (WCAG 1.2.2) |
| `audio-missing-transcript` | error | `<audio>` with no text alternative (WCAG 1.2.1) |
| `track-missing-srclang` | warning | `<track>` without `srclang`: caption language unknown |
| `media-missing-controls` | error | `<video>`/`<audio>` with nothing to operate from the keyboard (WCAG 2.1.1) |
| `media-autoplay-sound` | error | unmuted `autoplay` masks a screen reader (WCAG 1.4.2) |
| `body-text-justified` | warning | justified running text: rivers of space (WCAG 1.4.8, F88; BDA) |
| `body-text-centered-long` | warning | centred paragraph of 30 words or more: a ragged left edge (BDA) |
| `body-text-italic-long` | warning | 15 words or more in italic (BDA; Rello & Baeza-Yates 2013) |
| `body-text-all-caps-long` | warning | 15 words or more in capitals, by transform or typed (BDA) |
| `body-text-leading-tight` | warning | line height under 1.5 on running text (WCAG 1.4.8; BDA) |
| `body-text-line-too-long` | warning | lines over 80 characters (WCAG 1.4.8; BDA asks 60 to 70) |
| `text-underline-not-link` | warning | underlined text that is not a link (BDA) |
| `viewport-zoom-disabled` | error | viewport meta that blocks zoom: `user-scalable=no` or `maximum-scale` under 2 (WCAG 1.4.4) |
| `focus-outline-removed` | error | focus outline removed (`outline-none`, `outline: none`) with no indicator drawn in its place (WCAG 2.4.7) |
| `input-paste-blocked` | error | inline `onpaste` handler that cancels paste (WCAG 3.3.8) |
| `input-missing-autocomplete` | warning | e-mail, phone, password or named personal field without `autocomplete` (WCAG 1.3.5) |
| `input-type-generic` | warning | `type="text"` on a field whose name or `autocomplete` says e-mail, phone or URL |
| `icon-control-unnamed` | error | button or link that shows only an icon and has no name (WCAG 4.1.2) |
| `onclick-missing-keyboard` | error | inline `onclick` on a non-native element with no key handler (WCAG 2.1.1) |
| `label-for-missing-target` | error | `<label for>` naming an id the page does not hold (WCAG 1.3.1) |
| `button-navigates` | warning | inline `onclick` that changes page where an `<a href>` belongs |
| `lang-rtl-missing-dir` | warning | right-to-left `lang` with no `dir` (WCAG 1.3.2) |
| `page-missing-bypass` | warning | navigation with no `<main>` landmark and no skip link (WCAG 2.4.1) |
| `video-autoplay-loop-no-pause` | error | `<video autoplay loop>` with no controls and no pause button (WCAG 2.2.2) |
| `css-motion-no-reduce-guard` | warning | CSS animation in a page that never reads `prefers-reduced-motion` (WCAG 2.3.3) |
| `dark-mode-missing-color-scheme` | warning | dark theme with no `color-scheme` declared: light form fields on a dark page |
| `sticky-header-no-scroll-padding` | warning | header pinned to the top with no scroll padding: the focus lands under it (WCAG 2.4.11) |
| `code-missing-translate-no` | warning | `<code>`, `<kbd>`, `<samp>` or `<pre>` without `translate="no"` |
| `img-missing-dimensions` | warning | `<img>` with no `width` and `height`: the text jumps when it loads |

The severity is the one the HTTP API reports. The command line exits 1 on any
finding, warnings included. Six of these rules also carry a mechanical fixer,
applied by `--fix`.

### Reading for dyslexic readers

Eight of the rules ask one question: is the running text set the way the evidence
says a dyslexic reader reads best? About one reader in ten has dyslexia to some
degree, and the same settings help readers with low vision, with attention
difficulties, or reading in a second language. The sources are WCAG success
criterion 1.4.8 Visual Presentation (level AAA: not justified, at most 80
characters a line, line spacing of at least 1.5), the British Dyslexia
Association's Dyslexia Style Guide (left aligned, no underlining or italics, no
block capitals, line spacing 1.5, lines of 60 to 70 characters), Rello and
Baeza-Yates (2013) on italic type, and Zorzi et al. (2012) on letter-spacing. Each
rule, its threshold and its known limits are in
[`references/lint-rules.md`](https://github.com/warith-harchaoui/sprezzature-accessibility/blob/main/references/lint-rules.md).

The rules read Tailwind classes (with their breakpoint prefixes), `style`
attributes and the page's own `<style>` blocks, through the cascade: a
`text-justify` on a wrapper reaches the paragraph inside it. They do not read a
linked stylesheet. No rule asks for a "dyslexia font": studies of OpenDyslexic
and Dyslexie (Wery and Diliberto 2017, Kuster et al. 2018) found no gain in
reading rate or accuracy, and a linter that required one would enforce a myth.

## License

The three-clause licence of the Berkeley Software Distribution (BSD): the BSD
3-Clause licence. Copyright 2026 Warith HARCHAOUI.
