"""
test_the_alt_route_reads_only_what_it_may — /v1/alt is not a file reader or a proxy.

``POST /v1/alt`` handed its ``src`` straight to the drafter, which opens any
path and fetches any ``http(s)`` URL: ``/etc/passwd`` or a cloud metadata
address were one request away. On the HTTP path only, a local path must now
resolve under a root (``SPREZZATURE_ALT_ROOT``, else the working directory,
``/work`` in the compose stack), and a URL whose host resolves to a private,
loopback or link-local address is refused unless
``SPREZZATURE_ALT_ALLOW_PRIVATE_URLS=1`` says the deployment wants it. The
command line is unchanged: its caller already holds the filesystem.

No network: every host name below is resolved by a monkeypatched resolver.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

import ipaddress
import socket

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from sprezzature_accessibility import _alt_source, api  # noqa: E402

PUBLIC = "93.184.215.14"
ADDRESSES = {
    "images.example.org": PUBLIC,
    "metadata.internal": "169.254.169.254",
    "intranet.example.org": "10.0.0.7",
    "localhost": "127.0.0.1",
}


@pytest.fixture
def drafted(tmp_path, monkeypatch):
    """The route with a fake drafter that records the ``src`` it was given."""
    seen: list[str] = []

    def describe(src, **_kwargs):
        seen.append(src)
        return "A teacher at a whiteboard"

    def resolve(host, *_args, **_kwargs):
        try:
            address = ADDRESSES.get(host) or str(ipaddress.ip_address(host))
        except ValueError:
            raise socket.gaierror(f"unknown host {host}") from None
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 0))]

    monkeypatch.setattr(api, "describe", describe)
    monkeypatch.setattr(_alt_source.socket, "getaddrinfo", resolve)
    monkeypatch.delenv("SPREZZATURE_ALT_ROOT", raising=False)
    monkeypatch.delenv("SPREZZATURE_ALT_ALLOW_PRIVATE_URLS", raising=False)
    monkeypatch.chdir(tmp_path)
    return seen


def _post(src: str):
    return TestClient(api.app).post("/v1/alt", json={"src": src, "lang": "en"})


def test_a_path_under_the_working_directory_is_read(drafted, tmp_path):
    (tmp_path / "img").mkdir()
    assert _post("img/hero.png").status_code == 200
    assert drafted == [str(tmp_path.resolve() / "img" / "hero.png")]


@pytest.mark.parametrize("src", ["/etc/passwd", "../outside.png", "img/../../outside.png"])
def test_a_path_outside_the_root_is_refused(drafted, src):
    response = _post(src)
    assert response.status_code == 403
    assert drafted == []


def test_the_root_can_be_named(drafted, tmp_path, monkeypatch):
    root = tmp_path / "site"
    root.mkdir()
    monkeypatch.setenv("SPREZZATURE_ALT_ROOT", str(root))
    assert _post(str(root / "hero.png")).status_code == 200
    assert _post(str(tmp_path / "hero.png")).status_code == 403


def test_a_symlink_out_of_the_root_is_refused(drafted, tmp_path):
    outside = tmp_path.parent / f"{tmp_path.name}-outside.png"
    outside.write_bytes(b"x")
    (tmp_path / "link.png").symlink_to(outside)
    assert _post("link.png").status_code == 403


def test_a_public_url_is_fetched(drafted):
    assert _post("https://images.example.org/hero.png").status_code == 200
    assert drafted == ["https://images.example.org/hero.png"]


@pytest.mark.parametrize(
    "src",
    [
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.internal/computeMetadata/v1/",
        "http://intranet.example.org/a.png",
        "http://localhost:8080/a.png",
        "http://127.0.0.1:1/a.png",
        "http://[::1]/a.png",
    ],
)
def test_a_private_url_is_refused(drafted, src):
    response = _post(src)
    assert response.status_code == 403
    assert "SPREZZATURE_ALT_ALLOW_PRIVATE_URLS" in response.json()["detail"]
    assert drafted == []


def test_a_private_url_is_fetched_when_the_deployment_opts_in(drafted, monkeypatch):
    monkeypatch.setenv("SPREZZATURE_ALT_ALLOW_PRIVATE_URLS", "1")
    assert _post("http://intranet.example.org/a.png").status_code == 200


def test_a_host_that_does_not_resolve_is_a_404(drafted):
    assert _post("https://nowhere.invalid/a.png").status_code == 404
    assert drafted == []
