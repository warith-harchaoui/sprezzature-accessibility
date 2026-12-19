"""
An OpenAI-compatible server is all the drafter requires.

llama.cpp's ``llama-server``, vLLM, LM Studio, Ollama under ``/v1`` and the
cloud providers all speak ``POST /v1/chat/completions`` and ``GET /v1/models``,
so the drafter, its model choice and the installer's check use those two
routes and nothing else: no ``/api/*`` route, no ``ollama`` command. Installing
Ollama stays available behind ``--ollama``, as one way to get such a server.

Every request is mocked; no server is needed and none is reached.

Author
------
Warith HARCHAOUI <warithmetics@deraison.ai>
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

requests = pytest.importorskip("requests")
pytest.importorskip("best_engine_ai_helper.server")

import install_alt_ai as ia  # noqa: E402

URL = "http://localhost:8080"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "images" / "chart-bar.png"

_VISION_VARS = ("OLLAMA_MODEL", "BEST_LLM_VISION", "SPREZZATURE_LLM_VISION")


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch) -> Any:
    """The drafting module the command line calls, with nothing configured."""
    from sprezzature_accessibility import alt_cli

    module = sys.modules[alt_cli.run.__module__]
    monkeypatch.setattr(module, "SERVER_URL", URL)
    monkeypatch.setattr(module, "NO_CACHE", True)
    monkeypatch.setattr(module, "_SERVED", {})
    for var in _VISION_VARS + ("BEST_LLM_API_KEY", "SPREZZATURE_LLM_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    from best_engine_ai_helper import config

    monkeypatch.setattr(config, "load_config", lambda: {})
    return module


def _listing(*ids: str) -> MagicMock:
    r = MagicMock()
    r.status_code = 200
    r.json.return_value = {"object": "list", "data": [{"id": i} for i in ids]}
    r.raise_for_status.return_value = None
    return r


def _completion(text: str) -> MagicMock:
    r = MagicMock()
    r.status_code = 200
    r.text = ""
    r.json.return_value = {"choices": [{"message": {"content": text}}]}
    r.raise_for_status.return_value = None
    return r


def test_the_draft_uses_the_two_openai_routes_and_no_other(
    engine: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    gets: list[str] = []
    posts: list[dict[str, Any]] = []

    def get(url: str, **_kw: Any) -> MagicMock:
        gets.append(url)
        return _listing("mistral-5-nano")

    def post(url: str, json: Any = None, **_kw: Any) -> MagicMock:
        posts.append({"url": url, "json": json})
        return _completion("Quarterly revenue, rising each quarter")

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setattr(requests, "post", post)

    first = engine.describe(str(FIXTURE), kind="informative", lang="en")
    second = engine.describe(str(FIXTURE), kind="complex", lang="en")
    assert first and second

    # The listing is read once per address, then reused.
    assert gets == [f"{URL}/v1/models"]
    assert [p["url"] for p in posts] == [f"{URL}/v1/chat/completions"] * 2
    body = posts[0]["json"]
    # A server holding one model answers with it, whatever the default tag.
    assert body["model"] == "mistral-5-nano"
    parts = body["messages"][-1]["content"]
    assert any(p.get("type") == "image_url" for p in parts), "the image travels in the call"
    assert not any("/api/" in u for u in gets + [p["url"] for p in posts])


def test_the_model_is_the_one_the_user_named(engine: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    assert engine.pick_default_model() == engine.DEFAULT_BASE

    from best_engine_ai_helper import config

    monkeypatch.setattr(config, "load_config", lambda: {"BEST_LLM_VISION": "saved-vlm"})
    assert engine.pick_default_model() == "saved-vlm"

    monkeypatch.setenv("BEST_LLM_VISION", "env-vlm")
    assert engine.pick_default_model() == "env-vlm"

    monkeypatch.setenv("OLLAMA_MODEL", "test-seam")
    assert engine.pick_default_model() == "test-seam"


def test_a_tag_the_server_lists_is_kept(engine: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(requests, "get", lambda url, **kw: _listing("a", "mistral-5-nano"))
    assert engine.served_model("mistral-5-nano") == "mistral-5-nano"


def test_a_server_not_up_yet_is_asked_again(engine: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """The API often starts before its model server; the first miss is not kept."""
    answers = iter([requests.ConnectionError("not up"), _listing("only-model.gguf")])

    def get(url: str, **kw: Any) -> MagicMock:
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(requests, "get", get)
    assert engine.served_model("mistral-5-nano") == "mistral-5-nano"
    assert engine.served_model("mistral-5-nano") == "only-model.gguf"


# ── the installer ─────────────────────────────────────────────────────────


@pytest.fixture
def installer(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Record every Ollama step instead of running it."""
    for var in _VISION_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(ia, "server_address", lambda: URL)
    steps: list[str] = []
    monkeypatch.setattr(ia, "install_ollama", lambda: steps.append("install"))
    monkeypatch.setattr(ia, "ensure_daemon", lambda: steps.append("daemon"))
    monkeypatch.setattr(ia, "pull_model", lambda tag: steps.append(f"pull {tag}"))
    return steps


def test_a_server_that_lists_a_model_is_enough(
    installer: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen: list[str] = []

    def get(url: str, **_kw: Any) -> MagicMock:
        seen.append(url)
        return _listing("mistral-5-nano")

    monkeypatch.setattr(requests, "get", get)
    assert ia.main([]) == 0
    assert installer == [], "nothing is installed when a server already answers"
    assert seen == [f"{URL}/v1/models"]
    assert "mistral-5-nano" in capsys.readouterr().out


def test_no_server_and_no_flag_installs_nothing(
    installer: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def down(url: str, **_kw: Any) -> MagicMock:
        raise requests.ConnectionError("refused")

    monkeypatch.setattr(requests, "get", down)
    assert ia.main([]) == ia.EXIT_NO_SERVER
    assert installer == []
    err = capsys.readouterr().err
    assert "OpenAI-compatible server" in err and "--ollama" in err


def test_ollama_is_installed_only_on_request(
    installer: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    answers = iter([None, _listing("mistral-5-nano")])

    def get(url: str, **_kw: Any) -> MagicMock:
        answer = next(answers)
        if answer is None:
            raise requests.ConnectionError("refused")
        return answer

    monkeypatch.setattr(requests, "get", get)
    assert ia.main(["--ollama"]) == 0
    assert installer == ["install", "daemon", "pull mistral-5-nano"]


def test_several_models_and_none_named_asks_for_one(
    installer: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(requests, "get", lambda url, **kw: _listing("a", "b"))
    assert ia.main([]) == 1
    assert installer == []
    assert "BEST_LLM_VISION" in capsys.readouterr().out
