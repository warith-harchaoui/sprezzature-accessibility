"""
test_an_empty_draft_is_never_cached — a reply with nothing in it is asked again.

``describe`` stored whatever ``post_process`` left, so a model reply that
cleaned down to nothing (blank, or only the "Image of" preamble) went into
the cache as a finished alt and came back empty on every later run of the
same image. ``work()`` now raises on an empty draft, which stores nothing;
``describe`` still answers ``""`` to its callers, and ``/v1/alt`` turns an
empty alt for a non-decorative image into a 502.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

from unittest.mock import patch

import alt_from_ollama as alt
import pytest

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4"
    "890000000d49444154789c63000100000005000156a1a8000000000049454e44ae426082"
)


@pytest.fixture
def tiny_png(tmp_path, monkeypatch):
    monkeypatch.setattr(alt, "CACHE_DIR", tmp_path / "alt")
    monkeypatch.setattr(alt, "NO_CACHE", False)
    path = tmp_path / "tiny.png"
    path.write_bytes(PNG)
    return path


@pytest.mark.parametrize("empty_reply", ["", "   \n"])
def test_an_empty_reply_is_not_served_back_on_the_next_run(tiny_png, empty_reply):
    with patch.object(alt, "_llm_chat", return_value=empty_reply):
        assert alt.describe(str(tiny_png), kind="informative", lang="en", model="m") == ""
    with patch.object(alt, "_llm_chat", return_value="A teacher at a whiteboard") as chat:
        out = alt.describe(str(tiny_png), kind="informative", lang="en", model="m")
    assert out == "A teacher at a whiteboard"
    assert chat.call_count == 1


def test_an_empty_alt_over_http_is_a_gateway_error(monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from sprezzature_accessibility import api

    monkeypatch.setattr(api, "describe", lambda *_a, **_k: "")
    response = TestClient(api.app).post("/v1/alt", json={"src": "a.png", "lang": "en"})
    assert response.status_code == 502
    assert response.json()["detail"]


def test_a_decorative_image_still_answers_an_empty_alt(monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from sprezzature_accessibility import api

    response = TestClient(api.app).post(
        "/v1/alt", json={"src": "a.png", "lang": "en", "kind": "decorative"}
    )
    assert response.status_code == 200
    assert response.json()["alt"] == ""
