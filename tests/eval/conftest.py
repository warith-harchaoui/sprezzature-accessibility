"""
conftest.py — fixtures for the opt-in alt-text evaluation suite.

Every test in :mod:`tests.eval` is marked ``@pytest.mark.eval`` and excluded
from the default ``pytest`` run (see ``pytest.ini``). Run the suite with::

    pytest -m eval

The fixtures here keep the eval tests friendly to contributors who do not
have a daemon or models on their machine:

- :func:`model_server` skips a test (rather than failing) when no
  OpenAI-compatible server lists a model at the drafter's address.
- :func:`require_model` skips when the server will not answer with a
  specific model.
- :func:`fixtures_dir` and :func:`eval_repo_root` resolve fixture paths
  the same way across all four eval modules.

These fixtures intentionally do **not** start a server or pull models —
that is out of scope for a test session.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

# ── Path helpers ────────────────────────────────────────────────────────────

# ``tests/eval/conftest.py`` → repo root is three levels up.
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_FIXTURES = _REPO_ROOT / "tests" / "fixtures"


@pytest.fixture(scope="session")
def eval_repo_root() -> Path:
    """Return the repository root directory."""
    return _REPO_ROOT


@pytest.fixture(scope="session")
def fixtures_dir() -> Path:
    """Return ``tests/fixtures/`` so each eval module resolves paths the same way."""
    return _FIXTURES


@pytest.fixture(scope="session")
def image_fixture(fixtures_dir: Path) -> Callable[[str], Path]:
    """Return a callable mapping a basename ``foo`` to ``fixtures/images/foo.png|jpg``."""
    def _lookup(name: str) -> Path:
        for suffix in (".png", ".jpg", ".jpeg", ".webp"):
            p = fixtures_dir / "images" / f"{name}{suffix}"
            if p.exists():
                return p
        pytest.skip(f"Image fixture missing: tests/fixtures/images/{name}.*")
    return _lookup




# ── Model-server helpers ─────────────────────────────────────────────────────

# Module-level cache so we ask the server at most once per pytest session. The
# value is the list of model ids ``GET /v1/models`` returned, or ``None`` when
# no OpenAI-compatible server answered. ``object()`` signals "not yet queried".
_MODELS_SENTINEL: object = object()
_MODELS_CACHE: object | list[str] | None = _MODELS_SENTINEL


def _server_url() -> str:
    """The address the drafter calls: best-engine-ai-helper's resolution."""
    from best_engine_ai_helper.config import base_url

    return str(base_url())


def _fetch_models() -> list[str] | None:
    """
    List the models of the OpenAI-compatible server the drafter will call.

    Returns the ids on success, or ``None`` when no server answers or the
    model client is not installed. Every failure collapses to ``None``, which
    the fixtures below turn into a skip.
    """
    global _MODELS_CACHE
    if _MODELS_CACHE is not _MODELS_SENTINEL:
        return _MODELS_CACHE  # type: ignore[return-value]
    try:
        from best_engine_ai_helper.server import served_models
    except ImportError:
        _MODELS_CACHE = None
        return None
    served = served_models(_server_url(), timeout=1.5)
    _MODELS_CACHE = served or None
    return _MODELS_CACHE  # type: ignore[return-value]


@pytest.fixture(scope="session")
def model_server() -> list[str]:
    """
    Skip the test cleanly when no OpenAI-compatible server lists a model.

    Returns the model ids so individual tests can check for a specific one.
    """
    served = _fetch_models()
    if served is None:
        pytest.skip(
            "No OpenAI-compatible server lists a model at the address in "
            "BEST_LLM_BASE_URL (http://localhost:11434 by default). Start one "
            "and check it with `sprezzature-accessibility-install-alt`."
        )
    return served


@pytest.fixture(scope="session")
def require_model(model_server: list[str]) -> Callable[[str], None]:
    """
    Return a callable that skips the test when the server will not answer
    with the named model.

    A server holding a single model always qualifies: the drafter uses it
    whatever the tag. Otherwise the check is forgiving: any id whose name
    *starts with* the requested base matches (``mistral-5-nano`` matches
    ``mistral-5-nano:latest``).
    """

    def _check(model_base: str) -> None:
        if len(model_server) == 1:
            return
        prefix = model_base.split(":", 1)[0]
        if not any(name.startswith(prefix) for name in model_server):
            pytest.skip(
                f"The server does not list `{model_base}`. Set BEST_LLM_VISION "
                f"to one of: {', '.join(model_server)}."
            )

    return _check
