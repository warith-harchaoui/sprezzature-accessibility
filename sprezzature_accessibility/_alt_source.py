"""
What ``POST /v1/alt`` may read: a path under a root, a URL on a public host.

The drafter opens any path and fetches any ``http(s)`` URL, which is right
for the command line, whose caller already holds the filesystem and the
network. Over HTTP the caller is whoever reaches the port, so the route
checks ``src`` first:

- a local path must resolve, symlinks followed, under the root named by
  ``SPREZZATURE_ALT_ROOT``, else under the working directory (``/work`` in
  the compose stack);
- a URL whose host resolves to a private, loopback, link-local or otherwise
  non-public address is refused, unless ``SPREZZATURE_ALT_ALLOW_PRIVATE_URLS``
  is ``1`` (an image server on the same network, deliberately).

Two gaps remain, both narrower than the open door this closes. The fetch
resolves the host again, so a name that changes address between the check
and the fetch (DNS rebinding) passes. A public URL that redirects to a
private one passes too, since ``urllib`` follows redirects. Keep the port
on a trusted network, as the compose file does.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

import ipaddress
import os
import re
import socket
import urllib.parse
from pathlib import Path

#: Environment variable naming the folder local paths must resolve under.
ROOT_ENV = "SPREZZATURE_ALT_ROOT"
#: Environment variable that, set to ``1``, lets a URL reach a private host.
ALLOW_PRIVATE_ENV = "SPREZZATURE_ALT_ALLOW_PRIVATE_URLS"

_URL_RE = re.compile(r"^https?://", re.I)


class SourceRefused(ValueError):
    """``src`` names something this deployment does not read for a caller."""


class SourceUnreachable(OSError):
    """``src`` is a URL whose host does not resolve."""


def checked_source(src: str) -> str:
    """The ``src`` to hand the drafter, or raise why it may not be read.

    Returns the URL unchanged, or the local path resolved to an absolute
    one, so the file opened is the file checked.

    Raises
    ------
    SourceRefused
        A path outside the root, or a URL on a non-public host.
    SourceUnreachable
        A URL whose host does not resolve.
    """
    if _URL_RE.match(src):
        _check_url(src)
        return src
    return str(_path_under_root(src))


def _root() -> Path:
    return Path(os.environ.get(ROOT_ENV) or Path.cwd()).resolve()


def _path_under_root(src: str) -> Path:
    root = _root()
    path = (root / Path(src).expanduser()).resolve()
    if not path.is_relative_to(root):
        raise SourceRefused(
            f"{src!r} is outside {root}, the folder this server reads images "
            f"from; set {ROOT_ENV} to serve another"
        )
    return path


def _check_url(src: str) -> None:
    if os.environ.get(ALLOW_PRIVATE_ENV) == "1":
        return
    host = urllib.parse.urlsplit(src).hostname
    if not host:
        raise SourceRefused(f"{src!r} names no host")
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise SourceUnreachable(f"{host} does not resolve: {exc}") from exc
    for info in infos:
        address = ipaddress.ip_address(str(info[4][0]).split("%", 1)[0])
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            address = address.ipv4_mapped
        if not address.is_global:
            raise SourceRefused(
                f"{host} resolves to {address}, a non-public address this "
                f"server does not fetch for a caller; set {ALLOW_PRIVATE_ENV}=1 "
                f"to allow it"
            )
