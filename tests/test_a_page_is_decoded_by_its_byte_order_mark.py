"""
A page is read in the encoding its first bytes announce.

Every read assumed UTF-8. A page saved as UTF-16, which Windows editors still
offer and which the HTML standard detects by its byte-order mark before
anything else, was decoded as UTF-8 with errors ignored: a NUL between every
letter, no tag parsed, and ``0 findings`` on a page the lint had not read.
Found on 2026-12-10 with a one-line ``<img>`` saved as UTF-16.

The class is "the decoder decides what the lint sees", so both directions are
here: the lint reads every marked encoding, and a fix writes the page back in
the encoding it came in, mark included.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from lint_a11y import fix_file, lint_file

PAGE = '<html lang="en">\r\n<body><img src="a.png" role="presentation" alt=""><img src="b.png"><p>é</p></body></html>\r\n'

ENCODINGS = {
    "utf-8-bom": (b"\xef\xbb\xbf", "utf-8"),
    "utf-16-le": (b"\xff\xfe", "utf-16-le"),
    "utf-16-be": (b"\xfe\xff", "utf-16-be"),
    "utf-32-le": (b"\xff\xfe\x00\x00", "utf-32-le"),
    "utf-32-be": (b"\x00\x00\xfe\xff", "utf-32-be"),
}


def _write(tmp_path: Path, name: str) -> tuple[Path, bytes, str]:
    mark, codec = ENCODINGS[name]
    path = tmp_path / f"{name}.html"
    path.write_bytes(mark + PAGE.encode(codec))
    return path, mark, codec


@pytest.mark.parametrize("name", sorted(ENCODINGS))
def test_the_lint_reads_a_page_with_a_byte_order_mark(tmp_path: Path, name: str) -> None:
    """The missing alt and the redundant role are both found, on line 2."""
    path, _, _ = _write(tmp_path, name)
    found = {(f.rule, f.line) for f in lint_file(path)}
    assert ("img-missing-alt", 2) in found, found
    assert ("img-redundant-aria", 2) in found, found


@pytest.mark.parametrize("name", sorted(ENCODINGS))
def test_a_fix_writes_the_page_back_in_its_own_encoding(tmp_path: Path, name: str) -> None:
    """The redundant role goes; the mark, the codec, the CRLF and the é stay."""
    path, mark, codec = _write(tmp_path, name)
    applied, _, _ = fix_file(path)
    assert applied == 1
    data = path.read_bytes()
    assert data.startswith(mark)
    text = data[len(mark):].decode(codec)
    assert text == PAGE.replace(' role="presentation"', "")
