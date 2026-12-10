"""
``--fix-alt`` reads an ``src`` as a URL path, not as a file name.

Two misreadings of one kind, found on 2026-12-10.

1. ``/assets/logo.png`` names the site's root, which is one of the page's
   ancestors. It was joined as given, so ``Path("/assets/logo.png")`` was
   looked for at the top of the disk: every root-relative image was reported
   as missing.
2. ``my%20photo.png`` is ``my photo.png`` on disk, and was not decoded.

The other side of the class too: a source with a scheme (``blob:``,
``mailto:``, ``data:``, protocol-relative) is never turned into a file.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fill_alt import _resolve


@pytest.fixture
def site(tmp_path: Path) -> Path:
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "logo.png").write_bytes(b"png")
    (tmp_path / "blog" / "2026").mkdir(parents=True)
    (tmp_path / "blog" / "2026" / "my photo.png").write_bytes(b"png")
    page = tmp_path / "blog" / "2026" / "post.html"
    page.write_text("<img>")
    return page


def test_a_root_relative_source_resolves_under_the_site(site: Path) -> None:
    root = site.parent.parent.parent
    assert _resolve(site, "/assets/logo.png") == (root / "assets" / "logo.png").resolve()


def test_a_percent_encoded_source_is_decoded(site: Path) -> None:
    expected = (site.parent / "my photo.png").resolve()
    assert _resolve(site, "my%20photo.png") == expected
    assert _resolve(site, "my%20photo.png?v=2#top") == expected


@pytest.mark.parametrize(
    "src",
    ["https://example.org/a.png", "//cdn.example.org/a.png", "data:image/png;base64,AA",
     "blob:https://example.org/1", "mailto:a@example.org", "", "?v=1"],
)
def test_a_source_with_a_scheme_or_no_path_is_not_a_file(site: Path, src: str) -> None:
    assert _resolve(site, src) is None
