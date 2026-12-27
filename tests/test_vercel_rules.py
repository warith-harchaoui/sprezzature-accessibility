"""
The rules taken from the Vercel Web Interface Guidelines.

Each rule gets the pair this suite insists on: the markup it exists to catch,
and the nearest markup it must leave alone. The second half matters more
here than anywhere else in the linter, because these guidelines were written
as advice for a reviewer, not as checks: a rule that turns advice into a
build failure on correct markup is switched off within a week.

Source: Vercel Web Interface Guidelines, snapshot pinned by SHA-256
d246b026f4f29b5823a9cc857f9edf3d2507002e055e32040cadeaf3b38e0234. The WCAG
criterion behind each rule is in its docstring in ``scripts/lint_a11y.py``.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

import pytest
from sprezzature_accessibility_scripts.lint_a11y import ALL_RULES, lint_html, severity


def _page(body: str, head: str = "") -> str:
    """A whole page with a ``<main>`` landmark around ``body``."""
    return f'<html lang="en"><head>{head}</head><body><main id="main">{body}</main></body></html>'


def _rules(html: str) -> list[str]:
    """Rule ids found in ``html``."""
    return [f.rule for f in lint_html(html)]


#: rule id -> (markup it catches, nearest markup it leaves alone)
PAIRS: dict[str, tuple[list[str], list[str]]] = {
    "viewport-zoom-disabled": (
        [
            _page("", '<meta name="viewport" content="width=device-width, user-scalable=no">'),
            _page("", '<meta name="viewport" content="width=device-width, maximum-scale=1">'),
        ],
        [
            _page("", '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'),
            _page("", '<meta name="viewport" content="width=device-width, maximum-scale=5">'),
        ],
    ),
    "focus-outline-removed": (
        [
            _page('<button class="focus:outline-none">Save</button>'),
            _page('<a href="/" class="outline-none">Home</a>'),
            _page("", "<style>\nbutton:focus { outline: none }\n</style>"),
            _page("", "<style>*{outline:0}</style>"),
        ],
        [
            _page('<button class="focus:outline-none focus-visible:ring-2">Save</button>'),
            _page('<div class="outline-none">not focusable</div>'),
            _page("", "<style>a:focus:not(:focus-visible){outline:none}</style>"),
            _page("", "<style>*:focus{outline:none}\n:focus-visible{outline:2px solid #06c}</style>"),
            _page("", "<style>a:hover{outline:none}</style>"),
        ],
    ),
    "input-paste-blocked": (
        [_page('<input aria-label="Code" onpaste="event.preventDefault()">'),
         _page('<input aria-label="Code" onpaste="return false">')],
        [_page('<input aria-label="Code" onpaste="track(event)">')],
    ),
    "input-missing-autocomplete": (
        [
            _page('<input type="email" aria-label="E-mail">'),
            _page('<input type="text" name="postal_code" aria-label="Postal code">'),
            _page('<input type="password" aria-label="Password">'),
        ],
        [
            _page('<input type="email" aria-label="E-mail" autocomplete="email">'),
            _page('<input type="search" name="q" aria-label="Search">'),
            _page('<input type="text" name="comment" aria-label="Comment">'),
            _page('<input type="email" aria-label="Invite" autocomplete="off">'),
        ],
    ),
    "input-type-generic": (
        [
            _page('<input name="email" aria-label="E-mail" autocomplete="email">'),
            _page('<input type="text" autocomplete="shipping tel" aria-label="Phone">'),
        ],
        [
            _page('<input type="email" name="email" aria-label="E-mail" autocomplete="email">'),
            _page('<input type="text" name="email" inputmode="email" aria-label="E-mail" autocomplete="email">'),
            _page('<input type="text" name="city" aria-label="City" autocomplete="address-level2">'),
        ],
    ),
    "icon-control-unnamed": (
        [
            _page('<button><svg viewBox="0 0 24 24"><path d="M0 0h24"/></svg></button>'),
            _page('<a href="/settings"><img src="cog.svg" alt=""></a>'),
        ],
        [
            _page('<button aria-label="Close"><svg viewBox="0 0 24 24"><path d="M0"/></svg></button>'),
            _page('<button><svg aria-hidden="true"><path d="M0"/></svg> Close</button>'),
            _page('<button><svg><title>Close</title><path d="M0"/></svg></button>'),
            _page('<a href="/"><img src="logo.svg" alt="Home"></a>'),
            _page('<button><svg/><span class="sr-only">Menu</span></button>'),
        ],
    ),
    "onclick-missing-keyboard": (
        [
            _page('<li onclick="open(1)">First</li>'),
            _page('<div role="button" tabindex="0" onclick="go()">Go</div>'),
        ],
        [
            _page('<div role="button" tabindex="0" onclick="go()" onkeydown="key(event)">Go</div>'),
            _page('<ul onclick="pick(event)"><li><button>One</button></li></ul>'),
            _page('<button onclick="go()">Go</button>'),
        ],
    ),
    "label-for-missing-target": (
        [_page('<label for="mail">E-mail</label><input id="email" aria-label="E-mail" type="search">')],
        [_page('<label for="q">Search</label><input id="q" type="search">'),
         '<label for="q">Search</label>'],
    ),
    "button-navigates": (
        [_page("<button onclick=\"location.href='/pricing'\">Pricing</button>"),
         _page("<button onclick=\"window.open('/docs')\">Docs</button>")],
        [_page('<a href="/pricing">Pricing</a>'),
         _page("<button onclick=\"if (location.hash == '#x') go()\">Go</button>")],
    ),
    "lang-rtl-missing-dir": (
        [_page('<p lang="ar">مرحبا بكم</p>')],
        [_page('<p lang="ar" dir="rtl">مرحبا بكم</p>'),
         _page('<div dir="rtl"><p lang="he">שלום</p></div>'),
         _page('<p lang="fr">Bonjour</p>')],
    ),
    "page-missing-bypass": (
        ['<html lang="en"><body><nav><a href="/">Home</a></nav><div>Text</div></body></html>'],
        [
            '<html lang="en"><body><nav><a href="/">Home</a></nav><main>Text</main></body></html>',
            '<html lang="en"><body><a href="#content">Skip</a><nav><a href="/">Home</a></nav>'
            '<div id="content">Text</div></body></html>',
            '<nav><a href="/">Home</a></nav>',
        ],
    ),
    "video-autoplay-loop-no-pause": (
        [_page('<video autoplay loop muted src="hero.mp4"></video>')],
        [
            _page('<video autoplay loop muted controls src="hero.mp4"></video>'),
            _page('<video id="hero" autoplay loop muted src="hero.mp4"></video>'
                  '<button aria-controls="hero">Hide animation</button>'),
            _page('<video autoplay loop muted src="hero.mp4"></video><button>Pause</button>'),
            _page('<video autoplay muted src="intro.mp4"></video>'),
        ],
    ),
    "css-motion-no-reduce-guard": (
        [_page("", "<style>\n.spin { animation: spin 1s linear infinite }\n</style>"),
         _page('<span style="animation: pulse 2s infinite">•</span>')],
        [
            _page("", "<style>.spin{animation:spin 1s infinite}"
                      "@media (prefers-reduced-motion: reduce){.spin{animation:none}}</style>"),
            _page("", '<link rel="stylesheet" href="site.css">'
                      "<style>.spin{animation:spin 1s infinite}</style>"),
            _page("", "<style>.still{animation: none}</style>"),
        ],
    ),
    "dark-mode-missing-color-scheme": (
        [_page('<p class="text-black dark:text-white">Hi</p>'),
         _page("", "<style>@media (prefers-color-scheme: dark){body{background:#000}}</style>")],
        [
            _page('<p class="text-black dark:text-white">Hi</p>',
                  '<meta name="color-scheme" content="light dark">'),
            _page("", "<style>:root{color-scheme:light dark}"
                      "@media (prefers-color-scheme: dark){body{background:#000}}</style>"),
            _page('<p class="text-black">Hi</p>'),
        ],
    ),
    "sticky-header-no-scroll-padding": (
        [_page('<header class="sticky top-0 z-40">Brand</header><h2 id="a">A</h2>')],
        [
            '<html lang="en" class="scroll-pt-20"><body><header class="sticky top-0">Brand</header>'
            "<main>x</main></body></html>",
            _page('<header class="sticky top-0">Brand</header>', "<style>html{scroll-padding-top:5rem}</style>"),
            _page('<header class="border-b">Brand</header>'),
            _page('<header class="sticky top-0">Brand</header>', '<link rel="stylesheet" href="site.css">'),
        ],
    ),
    "code-missing-translate-no": (
        [_page("<p>Run <code>pip install sprezzature</code>.</p>"),
         _page("<pre><code>make audit</code></pre>")],
        [_page('<p>Run <code translate="no">pip install sprezzature</code>.</p>'),
         _page('<pre translate="no"><code>make audit</code></pre>'),
         _page('<pre class="notranslate">make audit</pre>')],
    ),
    "img-missing-dimensions": (
        [_page('<img src="chart.png" alt="Sales by month">'),
         _page('<img src="a.png" alt="A" width="400">')],
        [
            _page('<img src="chart.png" alt="Sales by month" width="800" height="450">'),
            _page('<img src="chart.png" alt="Sales" class="aspect-video w-full">'),
            _page('<img src="logo.png" alt="Logo" class="h-8 w-8">'),
            _page('<img src="a.png" alt="A" style="aspect-ratio: 16 / 9">'),
            _page('<img data-lightbox alt="">'),
        ],
    ),
}


def test_every_vercel_rule_has_its_pair() -> None:
    """The table above covers each registered rule it names, and nothing else."""
    assert set(PAIRS) <= set(ALL_RULES)
    for rule, (caught, spared) in PAIRS.items():
        assert caught and spared, rule


@pytest.mark.parametrize(
    ("rule", "html"),
    [(rule, html) for rule, (caught, _) in PAIRS.items() for html in caught],
)
def test_the_rule_catches_its_markup(rule: str, html: str) -> None:
    """The markup the rule exists for is reported, under that rule."""
    assert rule in _rules(html), html


@pytest.mark.parametrize(
    ("rule", "html"),
    [(rule, html) for rule, (_, spared) in PAIRS.items() for html in spared],
)
def test_the_rule_leaves_the_nearest_correct_markup_alone(rule: str, html: str) -> None:
    """The nearest correct markup is not reported under that rule."""
    assert rule not in _rules(html), html


@pytest.mark.parametrize("rule", sorted(PAIRS))
def test_every_message_says_what_to_do(rule: str) -> None:
    """A finding names the repair, not only the defect."""
    html = PAIRS[rule][0][0]
    messages = [f.message for f in lint_html(html) if f.rule == rule]
    assert messages
    verbs = ("add", "use", "remove", "keep", "give", "wrap")
    assert any(v in m.lower() for m in messages for v in verbs), messages


def test_select_and_textarea_need_a_label_too() -> None:
    """``input-missing-label`` reads every form control, not ``<input>`` alone."""
    assert "input-missing-label" in _rules(_page("<select><option>A</option></select>"))
    assert "input-missing-label" in _rules(_page("<textarea></textarea>"))
    assert "input-missing-label" not in _rules(
        _page('<label for="s">Size</label><select id="s"><option>A</option></select>')
    )
    assert "input-missing-label" not in _rules(_page('<textarea aria-label="Message"></textarea>'))


def test_a_lock_out_is_an_error_and_a_comfort_is_a_warning() -> None:
    """Severity follows the harm: a control nobody can reach fails the build."""
    for rule in ("viewport-zoom-disabled", "focus-outline-removed", "input-paste-blocked",
                 "icon-control-unnamed", "onclick-missing-keyboard", "label-for-missing-target",
                 "video-autoplay-loop-no-pause"):
        assert severity(rule) == "error", rule
    for rule in ("input-missing-autocomplete", "code-missing-translate-no", "img-missing-dimensions",
                 "dark-mode-missing-color-scheme", "sticky-header-no-scroll-padding"):
        assert severity(rule) == "warning", rule
