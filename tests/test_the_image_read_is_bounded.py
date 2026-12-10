"""
The drafter reads at most ``MAX_IMAGE_BYTES`` of an image, from disk or a URL.

``load_image_bytes`` called ``resp.read()`` and ``Path.read_bytes()`` with no
limit. ``POST /v1/alt`` hands it any URL or path a caller names, so a URL that
kept streaming, or ``/dev/zero``, filled memory before the model was ever
asked. Found on 2026-12-10. The bound is an ``OSError`` with ``errno.EFBIG``,
which the command line turns into a usage error and the API into a 413.
"""

from __future__ import annotations

import errno
import io
from pathlib import Path

import alt_from_ollama
import pytest


@pytest.fixture
def small_cap(monkeypatch) -> int:
    monkeypatch.setattr(alt_from_ollama, "MAX_IMAGE_BYTES", 1024)
    return 1024


def test_a_file_over_the_cap_is_refused(tmp_path: Path, small_cap: int) -> None:
    big = tmp_path / "big.png"
    big.write_bytes(b"x" * (small_cap + 1))
    with pytest.raises(OSError) as raised:
        alt_from_ollama.load_image_bytes(str(big))
    assert raised.value.errno == errno.EFBIG


def test_a_file_at_the_cap_is_read(tmp_path: Path, small_cap: int) -> None:
    exact = tmp_path / "exact.png"
    exact.write_bytes(b"x" * small_cap)
    assert len(alt_from_ollama.load_image_bytes(str(exact))) == small_cap


class _Endless(io.RawIOBase):
    """A response body that never ends, and counts what was taken from it."""

    taken = 0

    def readable(self) -> bool:
        return True

    def read(self, size: int = -1) -> bytes:
        assert size >= 0, "an unbounded read of an endless stream"
        _Endless.taken += size
        return b"x" * size

    def __enter__(self) -> _Endless:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def test_an_endless_url_is_cut_at_the_cap(monkeypatch, small_cap: int) -> None:
    monkeypatch.setattr(alt_from_ollama.urllib.request, "urlopen", lambda *a, **k: _Endless())
    with pytest.raises(OSError) as raised:
        alt_from_ollama.load_image_bytes("https://example.org/endless.png")
    assert raised.value.errno == errno.EFBIG
    assert _Endless.taken <= small_cap + 1


def test_the_api_answers_413(monkeypatch) -> None:
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from sprezzature_accessibility import api

    def too_big(*_a: object, **_k: object) -> str:
        raise OSError(errno.EFBIG, "image larger than 64 MB, not read", "x.png")

    monkeypatch.setattr(api, "describe", too_big)
    answer = TestClient(api.app).post("/v1/alt", json={"src": "x.png", "lang": "en"})
    assert answer.status_code == 413, answer.text
