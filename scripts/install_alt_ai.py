#!/usr/bin/env python3
"""
install_alt_ai
==============

Check that the alt-text drafter has a model to talk to, and optionally
install Ollama to provide one.

The drafter needs one thing: an OpenAI-compatible server holding a vision
model (llama.cpp's ``llama-server``, vLLM, LM Studio, SGLang, Ollama under
``/v1``, a cloud provider). The script:

1. Asks the server at the configured address (best-engine-ai-helper's
   ``BEST_LLM_BASE_URL``, ``http://localhost:11434`` by default) for its
   models on ``GET /v1/models``. When it lists one the drafter can use, the
   script says which and stops there: nothing is installed.

With ``--ollama``, and only then, it goes on to provide such a server by
installing Ollama, one convenient choice among several:

1. Installs Ollama if it is missing, using the most appropriate package
   manager available on the host:

   * **Homebrew** (``brew install ollama``) — preferred on Darwin and on
     Linux when present.
   * **Official installer** (``curl -fsSL https://ollama.com/install.sh | sh``)
     on Linux when Homebrew is absent.
   * **winget** (``winget install Ollama.Ollama``) on Windows.

2. Starts the Ollama daemon (``ollama serve``) in the background if it is
   not already running.

3. Pulls the vision model used by :mod:`alt_from_ollama`, then checks the
   server again on ``/v1/models``:

   * Tag: ``BEST_LLM_VISION`` when set, else ``mistral-5-nano``, the model the
     prompts were tuned on, in the public Ollama registry.
   * ``OLLAMA_MODEL`` remains a bare escape hatch for tests.

Usage
-----
::

    # Check the configured server; installs nothing
    python install_alt_ai.py

    # Same check, then install Ollama and pull the model if no server answers
    python install_alt_ai.py --ollama


After this finishes:

::

    sprezzature-accessibility-alt path/to/image.jpg

Notes
-----
* Python 3.10+. The server check goes through best-engine-ai-helper, a base
  dependency of the package; ``click`` backs the flags; the optional Ollama
  install / daemon / pull logic goes through os-helper for the lookups,
  the probes and the installer download, and through ``subprocess`` where
  an installer's progress has to reach the terminal.
* On Linux the official installer is downloaded and piped to ``sh`` via
  an intermediate string, which avoids the standard ``curl | sh`` security
  caveat while still being one command.

Author
------
`Warith HARCHAOUI, Ph.D. <https://www.linkedin.com/in/warith-harchaoui/>`_
"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
import time
from pathlib import Path as _PathHelper
from typing import Any

import os_helper as osh

sys.path.insert(0, str(_PathHelper(__file__).resolve().parent))

# `_click` raises a clear ImportError when Click is absent — which is right
# for a module, and wrong for a console script: a command somebody's own
# `pip install` just created should not answer a stack trace. Caught here and
# turned into the one line the message already carries.
try:
    from _click import sprezzature_command  # noqa: E402
except ImportError as exc:  # pragma: no cover - exercised by a bare install
    # Bound to a second name on purpose: Python deletes the `as` name when
    # the except block ends, so a closure over `exc` would raise
    # NameError at call time — the one place this message has to work.
    _why = str(exc)

    def main(argv: list[str] | None = None) -> int:  # type: ignore[misc]
        """Say that click is missing from a broken install, and exit non-zero."""
        print(_why, file=sys.stderr)
        return 1

else:
    # ── Module-level configuration ────────────────────────────────────────────────

    import click

    #: The suite's one local model: ``mistral-5-nano``,
    #: multimodal, in the public Ollama registry so ``ollama pull`` works on any
    #: box. Asked for when nothing names another (``BEST_LLM_VISION``).
    #: (``OLLAMA_MODEL`` remains a bare escape hatch for tests.)
    BASE: str = "mistral-5-nano"

    #: Exit code when no OpenAI-compatible server answers at the address.
    EXIT_NO_SERVER: int = 2


    # ── Hardware / model picking ────────────────────────────────────────────────

    def pick_model() -> str:
        """
        Return the model tag the drafter will ask for.

        The same order as the drafter's own ``pick_default_model``: the bare
        ``OLLAMA_MODEL`` test hook, then ``BEST_LLM_VISION`` (or the legacy
        ``SPREZZATURE_LLM_VISION``), then ``BASE`` (``mistral-5-nano``).

        Returns
        -------
        str
            Model tag to look for on the server, or to pull with Ollama.
        """
        for var in ("OLLAMA_MODEL", "BEST_LLM_VISION", "SPREZZATURE_LLM_VISION"):
            if model := os.environ.get(var):
                return model
        return BASE


    def server_address() -> str:
        """The address the drafter calls: best-engine-ai-helper's resolution."""
        from best_engine_ai_helper.config import base_url

        return str(base_url())


    def check_server(url: str, model: str) -> int | None:
        """
        Report what the server at ``url`` offers the drafter.

        Parameters
        ----------
        url : str
            Server address.
        model : str
            Tag the drafter will ask for.

        Returns
        -------
        int or None
            ``0`` when the server lists a model the drafter will use, ``1``
            when it lists several and none is ``model`` (the user has to name
            one), ``None`` when no OpenAI-compatible server answers or it lists
            no model at all.
        """
        from best_engine_ai_helper import server

        served = server.served_models(url)
        if not served:
            return None
        chosen = server.pick_model(model, served)
        print(f"→ OpenAI-compatible server at {url} lists: {', '.join(served)}", file=sys.stderr)
        if chosen not in served:
            print(
                f"→ None of them is {model}. Name the vision model to use:\n"
                f"    export BEST_LLM_VISION=<one of the ids above>",
                file=sys.stderr,
            )
            return 1
        print(f"→ The drafter will use: {chosen}")
        return 0


    # ── Tiny subprocess helpers ────────────────────────────────────────────────

    def run(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess:
        """
        Echo a command and run it via :func:`subprocess.run`.

        Parameters
        ----------
        cmd : list of str
            Argument vector for the child process.
        **kw
            Forwarded to :func:`subprocess.run`.

        Returns
        -------
        subprocess.CompletedProcess
            The completed process. The caller is responsible for checking
            ``returncode`` unless ``check=True`` was passed.
        """
        print(f"  $ {' '.join(cmd)}", file=sys.stderr)
        # What an installer prints is progress, so it goes where ours goes:
        # stdout carries the result alone (lot 7). File descriptor 2, not
        # sys.stderr, which has no descriptor under a test's capture.
        if "capture_output" not in kw:
            kw.setdefault("stdout", 2)
        return subprocess.run(cmd, **kw)


    def has(cmd: str) -> bool:
        """
        Return ``True`` when ``cmd`` resolves on ``PATH``.

        Parameters
        ----------
        cmd : str
            Executable name (no path components).

        Returns
        -------
        bool
            ``True`` if ``osh.which(cmd)`` finds the binary.
        """
        return osh.which(cmd) is not None


    # ── Installation steps ─────────────────────────────────────────────────────

    def install_ollama() -> None:
        """
        Install Ollama if it is missing, picking the right package manager.

        Strategy by platform:

        * **Darwin**: Homebrew if present, otherwise instruct the user.
        * **Linux**: official installer script (``ollama.com/install.sh``).
        * **Windows**: winget if available, otherwise instruct the user.

        Raises
        ------
        SystemExit
            When no installer is available on the host.
        """
        if has("ollama"):
            print("→ Ollama already installed.", file=sys.stderr)
            return

        system: str = platform.system()
        print(f"→ Installing Ollama on {system}…", file=sys.stderr)

        if osh.macos():
            if has("brew"):
                run(["brew", "install", "ollama"], check=True)
            else:
                # No silent download attempts — direct the user to install
                # Homebrew or grab the official ``.dmg``.
                sys.exit(
                    "Homebrew not found. Install Homebrew (https://brew.sh) then re-run,\n"
                    "or download Ollama directly from https://ollama.com/download."
                )
        elif osh.linux():
            if not has("curl"):
                sys.exit("curl not found. Install curl, then re-run.")
            # Two-step variant of ``curl … | sh``: download the script first into
            # an in-memory string, then feed it to ``sh`` on stdin. That avoids
            # the ``curl | sh`` race window where the bytes piped to ``sh`` are
            # never visible to the user.
            installer: str = (
                osh.http_request("https://ollama.com/install.sh", timeout=30)
                .raise_for_status()
                .text
            )
            proc = subprocess.run(["sh"], input=installer, text=True, stdout=2)
            if proc.returncode != 0:
                sys.exit(f"Linux installer failed with exit code {proc.returncode}.")
        elif osh.windows():
            if has("winget"):
                run(
                    ["winget", "install", "--id", "Ollama.Ollama", "-e",
                     "--accept-source-agreements", "--accept-package-agreements"],
                    check=True,
                )
            else:
                sys.exit(
                    "winget not found. Install the App Installer from the Microsoft Store,\n"
                    "or download Ollama from https://ollama.com/download."
                )
        else:
            sys.exit(
                f"Unsupported OS: {system}. "
                f"Install Ollama manually from https://ollama.com/download."
            )


    def daemon_up() -> bool:
        """
        Probe whether the Ollama daemon is running.

        Returns
        -------
        bool
            ``True`` when ``ollama list`` returns successfully within ten seconds.
            Any other outcome (missing binary, timeout, non-zero exit) returns
            ``False``.
        """
        try:
            # ``log=False``: ensure_daemon polls this up to ten times, and the
            # same command line ten times over says nothing.
            proc = osh.system(["ollama", "list"], check_exitcode=False, timeout=10, log=False)
            return proc["code"] == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False


    def ensure_daemon() -> None:
        """
        Start the Ollama daemon in the background if it is not already running.

        The function polls :func:`daemon_up` for up to ten seconds after starting
        the process; if the daemon never reports ready, the script exits.
        """
        if daemon_up():
            return

        print("→ Starting the Ollama daemon in the background…", file=sys.stderr)
        # ``start_new_session=True`` detaches the daemon from the installer's
        # process group so closing this terminal does not kill the daemon.
        subprocess.Popen(
            ["ollama", "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        # Poll once per second. Ten seconds is generous on every supported host.
        for _ in range(10):
            time.sleep(1)
            if daemon_up():
                return
        sys.exit("Ollama did not start within 10 seconds.")


    def pull_model(tag: str) -> None:
        """
        Pull the requested model if it is not already present locally.

        Parameters
        ----------
        tag : str
            Ollama model tag (``mistral-5-nano``).

        Raises
        ------
        SystemExit
            When the pull fails. The error message names the override env var
            so the user can retry with a different tag.
        """
        listing: str = osh.system(
            ["ollama", "list"], check_exitcode=False, timeout=10, log=False,
        )["out"]
        # ``ollama list`` prints a header line; skip it and read the first field
        # of every remaining row (the tag).
        installed: list[str] = [
            line.split()[0] for line in listing.splitlines()[1:] if line.strip()
        ]
        if tag in installed:
            print(f"→ {tag} already present.", file=sys.stderr)
            return

        print(f"→ Pulling {tag}…", file=sys.stderr)
        proc = subprocess.run(["ollama", "pull", tag], stdout=2)
        if proc.returncode == 0:
            return

        # Fail loudly rather than silently downgrade. The default is the
        # ``mistral-5-nano``; when the registry does not have a
        # given (overridden) tag, the user is expected to ``ollama pull`` it
        # themselves rather than have us pick a different model on their
        # behalf — auto-swapping the model would change output quality under
        # the user's nose, which is worse than a clear error.
        sys.stderr.write(
            f"\nCould not pull `{tag}`. Check your network connection and the model tag.\n"
            "Pull it once, then re-run:\n"
            f"    ollama pull {tag}\n"
        )
        sys.exit(1)


    # ── CLI entry point ────────────────────────────────────────────────────────


    @sprezzature_command(
        "sprezzature-accessibility-install-alt",
        help=(
            "Check that an OpenAI-compatible server holds a vision model for "
            "`sprezzature-accessibility alt`, and say which one the drafter "
            "will use. Any such server works: llama-server, vLLM, LM Studio, "
            "Ollama, a cloud provider. With --ollama, and no server answering, "
            "install Ollama (Homebrew / official installer / winget), start "
            "it and pull the model.\n\n"
            # ``\b`` keeps the lines apart: click rewraps a paragraph otherwise.
            "\b\nEnv vars:\n"
            "  BEST_LLM_BASE_URL  Server address (default: "
            "http://localhost:11434; OLLAMA_URL read as a legacy alias).\n"
            "  BEST_LLM_VISION    Vision model id (default: mistral-5-nano).\n"
            "  BEST_LLM_API_KEY   Bearer token, for a server that wants one."
        ),
        epilog=(
            "\b\nExamples:\n"
            "  BEST_LLM_BASE_URL=http://localhost:8080 "
            "sprezzature-accessibility-install-alt\n"
            "  sprezzature-accessibility-install-alt --ollama\n"
        ),
    )
    @click.option(
        "--ollama",
        "with_ollama",
        is_flag=True,
        help=(
            "When no server answers, install Ollama, start it and pull the "
            "model. Optional: any OpenAI-compatible server does the job."
        ),
    )
    def _cli(with_ollama: bool) -> int:
        """Click command body for ``install_alt_ai``; returns an int exit code.

        Checks the configured server first and installs nothing when it
        already offers a model. The model is not selectable on the command
        line: :func:`pick_model` resolves it (``OLLAMA_MODEL`` remains only as
        a test seam).
        """
        model: str = pick_model()
        try:
            url: str = server_address()
        except ImportError:
            print(
                "The server check needs best-engine-ai-helper, a base dependency "
                "missing from this environment. Reinstall with:\n"
                "    pip install sprezzature-accessibility",
                file=sys.stderr,
            )
            return 1
        print(f"→ Platform: {platform.system()} {platform.machine()}", file=sys.stderr)
        print(f"→ Server address: {url}", file=sys.stderr)
        print(f"→ Vision model asked for: {model}", file=sys.stderr)

        status = check_server(url, model)
        if status is None and with_ollama:
            install_ollama()
            ensure_daemon()
            pull_model(model)
            status = check_server(url, model)
        if status is None:
            print(
                f"\nNo OpenAI-compatible server lists a model at {url}.\n"
                f"Start one that holds a vision model and point "
                f"BEST_LLM_BASE_URL at it, for example:\n"
                f"    llama-server -m model.gguf --mmproj mmproj.gguf --port 8080\n"
                f"    export BEST_LLM_BASE_URL=http://localhost:8080\n"
                f"or re-run with --ollama to install Ollama as that server.",
                file=sys.stderr,
            )
            return EXIT_NO_SERVER
        if status:
            return status

        print("\n→ Ready. Test with:", file=sys.stderr)
        print("    sprezzature-accessibility-alt /path/to/image.jpg", file=sys.stderr)
        return 0


    def main(argv: list[str] | None = None) -> int:
        """
        Run the install / start / pull pipeline end-to-end.

        Parameters
        ----------
        argv : list of str or None, optional
            Argument vector excluding ``argv[0]``. ``None`` (default) reads
            from ``sys.argv``.

        Returns
        -------
        int
            Process exit code. ``0`` on success; other return paths exit via
            :func:`sys.exit` with a context-specific code. A failure from
            outside the code (a network or file error) is one line on stderr
            and exit 1.
        """
        from sprezzature_accessibility._contract import run as run_contract

        return run_contract(_cli, argv)


    if __name__ == "__main__":
        sys.exit(main())
