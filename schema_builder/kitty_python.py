"""Re-exec under kitty's own bundled Python interpreter.

``kitty.fast_data_types`` (needed to import ``kitty.options.definition``)
and several other kitty extension modules are compiled against the specific
Python interpreter kitty downloaded for its own build
(``kitty_source/dependencies/<platform>/bin/python3``), not against this
project's own Python — any schema_builder script that needs to import real
kitty modules must first re-exec itself under that interpreter. Shared by
``build_schema.py`` and ``build_actions.py``.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_KITTY_SRC = Path(__file__).resolve().parent / "kitty_source"


def bundled_python() -> Path | None:
    dep_dir = _KITTY_SRC / "dependencies"
    if not dep_dir.is_dir():
        return None
    # The directory name encodes platform/arch (e.g. "linux-amd64"); dev.sh
    # only ever downloads the one matching the host, so just take it.
    for candidate in sorted(dep_dir.iterdir()):
        py = candidate / "bin" / "python3"
        if py.is_file():
            return py
    return None


def reexec_under_bundled_python(script_path: str) -> None:
    """Re-exec the current process as ``script_path`` under kitty's bundled
    Python — a no-op if already running under it. Exits with an error
    message if ``kitty_source`` hasn't been built yet (see
    ``build_kitty.sh``)."""
    bundled = bundled_python()
    if bundled is None:
        here = Path(script_path).resolve().parent
        sys.exit(f"kitty_source is not built yet. Run {here / 'build_kitty.sh'} first.")
    if Path(sys.executable).resolve() == bundled.resolve():
        return
    env = dict(os.environ)
    lib_dir = str(bundled.parent.parent / "lib")
    existing = env.get("LD_LIBRARY_PATH", "")
    env["LD_LIBRARY_PATH"] = f"{lib_dir}{os.pathsep}{existing}" if existing else lib_dir
    os.execve(str(bundled), [str(bundled), script_path, *sys.argv[1:]], env)
