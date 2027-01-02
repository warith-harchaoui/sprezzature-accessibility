"""
sprezzature-accessibility — Model Context Protocol (MCP) surface.

Adapter that republishes the FastAPI app in :mod:`sprezzature_accessibility.api`
as MCP tools, so any MCP-aware host — an agent runtime, an IDE integration,
a custom shell — can call ``health`` / ``list_rules`` / ``lint_html`` / ``fix_html`` /
``reading_css`` / ``list_kinds`` / ``draft_alt_text`` as first-class tools instead of guessing
at a shell command. Uses :mod:`fastapi_mcp` (https://github.com/tadata-org/fastapi_mcp):
one wrapper over the whole existing HTTP surface, so the routes serve both
plain HTTP callers and MCP hosts without being written twice.

Why a wrapper rather than a hand-written server
-----------------------------------------------
A hand-written MCP server would be a second description of the same
surface, free to drift from the routes it claims to mirror — a tool whose
argument names quietly disagree with the API is worse than no tool, because
the disagreement only shows up at call time. Deriving the tools from the
FastAPI signatures means the two cannot disagree: the ``operation_id`` on
each route *is* the tool name, and the Pydantic model *is* the schema.

Why these checks are worth giving an agent
------------------------------------------
A lint finding is a fact about the markup, with a rule id and a line number,
rather than an opinion. An assistant asked "is this page accessible?" can
answer with what the rules found instead of an impression it formed, and be
wrong in a way that is checkable.

``fastapi-mcp`` is a base dependency since 2026-11-01, so there is no
extra to ask for::

    pip install 'sprezzature-accessibility'

Then run the MCP server::

    sprezzature-accessibility-mcp          # entry point (see pyproject)
    # or, equivalently:
    python -m sprezzature_accessibility.mcp

Usage Example
-------------
>>> # Register the MCP endpoint in your client. It publishes:
>>> #   health / list_rules / lint_html / fix_html / reading_css /
>>> #   list_kinds / draft_alt_text
>>> # ...with the same argument names as the FastAPI routes.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

import sys

try:
    from fastapi_mcp import FastApiMCP
except ImportError:  # pragma: no cover - dependency guard

    def main(argv: list[str] | None = None) -> int:
        """
        Entry point when ``fastapi-mcp`` failed to import.

        Takes the same ``argv`` as the real entry point and ignores it:
        the two variants are reached through the same console script, so
        a caller that passes arguments must not get a ``TypeError`` from
        the branch that happens to be missing a dependency.

        Says the install is broken and stops. ``fastapi-mcp`` is a base
        dependency, so the fix is a one-line reinstall, not a stack
        trace.
        """
        print(
            "sprezzature-accessibility MCP surface could not import fastapi-mcp, which is a "
            "base dependency since 2026-11-01 -- a broken install rather than "
            "a missing extra. Reinstall with: "
            "pip install 'sprezzature-accessibility'",
            file=sys.stderr,
        )
        sys.exit(1)

else:
    # Reuse the exact same FastAPI app -- MCP is a thin wrapper on top.
    from sprezzature_accessibility import __version__
    from sprezzature_accessibility.api import app

    # FastApiMCP mounts an MCP endpoint on the existing FastAPI app; the wrapped
    # instance is kept at module scope so downstream code (tests, ASGI runners)
    # can reach both the FastAPI app and the MCP handler.
    mcp = FastApiMCP(
        app,
        name="sprezzature-accessibility",
        description=(
            "sprezzature Accessibility MCP tools: lint HTML against a WCAG-oriented "
            "rule set covering images, controls, headings, motion and captions, "
            "and draft the alt text an image is missing with a local vision model."
        ),
        include_tags=["meta", "actions"],
    )
    # fastapi-mcp 0.4 calls `Server(self.name, self.description)`, and the
    # second positional parameter of `Server` is the version: every host was
    # told this server's version is a sentence. Put each value back in its slot.
    mcp.server.version = __version__
    mcp.server.instructions = mcp.description

    # Newer fastapi-mcp releases split mount() into transport-specific
    # mount_http() (recommended) and mount_sse(); fall back to the legacy
    # mount() on older versions so a range of fastapi-mcp versions still work.
    if hasattr(mcp, "mount_http"):
        mcp.mount_http()
    else:  # pragma: no cover - legacy fastapi-mcp
        mcp.mount()

    def main(argv: list[str] | None = None) -> int:
        """
        Entry point for the ``sprezzature-accessibility-mcp`` console script.

        Serves the FastAPI app — which carries both the HTTP routes and the
        MCP endpoint — with ``uvicorn``, in single-worker mode. Meant for
        local or container use; behind a real load balancer, run ``uvicorn``
        or ``gunicorn`` directly.

        Arguments are parsed before anything is bound, so ``--help`` answers
        instead of starting a server and hanging.

        The command is built here rather than at import time so the two
        environment variables are read when the server starts, as they were
        when argparse read them.

        Parameters
        ----------
        argv : list of str or None, optional
            Arguments to parse. ``None`` reads ``sys.argv``.

        Returns
        -------
        int
            ``0`` once the server stops, ``2`` on a usage error.
        """
        import os

        import click
        from sprezzature_accessibility_scripts._click import (
            run_command,
            sprezzature_command,
        )

        host_default = os.environ.get("SPREZZATURE_ACCESSIBILITY_HOST", "127.0.0.1")
        # Kept as text: click converts it with --port's own type, so a value
        # that is no number is a usage error and not a traceback before --help.
        port_default = os.environ.get("SPREZZATURE_ACCESSIBILITY_PORT", "8000")

        @sprezzature_command(
            name="sprezzature-accessibility-mcp",
            help=(
                "Serve the sprezzature-accessibility MCP tools over HTTP. Every tool is a "
                "route on the same FastAPI app, with the MCP endpoint "
                "mounted beside them."
            ),
            epilog=(
                "\b\n"
                "Defaults come from SPREZZATURE_ACCESSIBILITY_HOST and "
                "SPREZZATURE_ACCESSIBILITY_PORT when those are set.\n"
                "The host defaults to 127.0.0.1: pass --host 0.0.0.0 to "
                "accept connections from outside this machine."
            ),
        )
        @click.option(
            "--host",
            default=host_default,
            help=f"Interface to bind (default: {host_default}).",
        )
        @click.option(
            "--port",
            type=int,
            default=port_default,
            help=f"Port to bind (default: {port_default}).",
        )
        def _serve(host: str, port: int) -> int:
            import uvicorn

            uvicorn.run(app, host=host, port=port, workers=1)
            return 0

        return run_command(_serve, argv)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
