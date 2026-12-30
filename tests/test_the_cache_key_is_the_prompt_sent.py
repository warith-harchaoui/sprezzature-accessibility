"""
test_the_cache_key_is_the_prompt_sent — a new prompt is a new question.

The draft cache was keyed on the prompt's parts (kind, language, context),
not on the text actually sent. Editing a prompt template, or the vocabulary
hint's wording, left every image answered by the old prompt's drafts. The
key now hashes the full prompt, with the image bytes, the language
``post_process`` reads and the model.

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


def test_a_reworded_short_prompt_asks_the_model_again(tiny_png, monkeypatch):
    monkeypatch.setattr(alt, "prompt_for", lambda *_a: "Describe the image.")
    with patch.object(alt, "_llm_chat", return_value="Old wording draft"):
        alt.describe(str(tiny_png), kind="informative", lang="en", model="m")
    monkeypatch.setattr(alt, "prompt_for", lambda *_a: "Describe the image in five words.")
    with patch.object(alt, "_llm_chat", return_value="New wording draft") as chat:
        out = alt.describe(str(tiny_png), kind="informative", lang="en", model="m")
    assert out == "New wording draft"
    assert chat.call_count == 1


def test_a_reworded_long_prompt_asks_the_model_again(tiny_png, monkeypatch):
    monkeypatch.setattr(alt, "long_prompt_for", lambda *_a: "Describe the chart.")
    with patch.object(alt, "_llm_chat", return_value="old long"):
        alt.describe_long(str(tiny_png), kind="complex", lang="en", model="m")
    monkeypatch.setattr(alt, "long_prompt_for", lambda *_a: "Describe the chart, axes first.")
    with patch.object(alt, "_llm_chat", return_value="new long") as chat:
        out = alt.describe_long(str(tiny_png), kind="complex", lang="en", model="m")
    assert out == "new long"
    assert chat.call_count == 1


def test_the_same_prompt_is_still_served_from_the_cache(tiny_png):
    with patch.object(alt, "_llm_chat", return_value="A teacher at a whiteboard"):
        alt.describe(str(tiny_png), kind="informative", lang="en", model="m")
    with patch.object(alt, "_llm_chat", return_value="never asked") as chat:
        out = alt.describe(str(tiny_png), kind="informative", lang="en", model="m")
    assert out == "A teacher at a whiteboard"
    assert chat.call_count == 0
