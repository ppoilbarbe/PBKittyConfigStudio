#!/usr/bin/env python3
"""Regenerate the app's ``config/kitty_default.conf`` and
``config/kitty_version.json`` from kitty's own source.

Usage: python3 build_default_config.py

Prerequisite: run ``build_kitty.sh`` first (same as ``build_schema.py``/
``build_actions.py`` — this needs the same kitty_source build, and the
same bundled-Python re-exec; see ``kitty_python.py``).

Like ``actions.json``, nothing here is hand-curated: both files are always
regenerated from scratch, no merge with a previous version, no backup —
every field comes straight from kitty itself. Writing both from the same
run keeps them (and ``schema.json``/``actions.json``, generated in the same
``build_kitty.sh`` invocation) tied to the exact same kitty revision, so the
app never needs a real kitty installation, and never mixes data captured
from different kitty versions.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from kitty_python import reexec_under_bundled_python

HERE = Path(__file__).resolve().parent
KITTY_SRC = HERE / "kitty_source"
APP_CONFIG_DIR = HERE.parent / "src" / "pb_kitty_config_studio" / "config"
APP_DEFAULT_CONFIG_PATH = APP_CONFIG_DIR / "kitty_default.conf"
APP_VERSION_PATH = APP_CONFIG_DIR / "kitty_version.json"


def _kitty_source_revision() -> str:
    result = subprocess.run(
        ["git", "-C", str(KITTY_SRC), "rev-parse", "--short", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def main() -> None:
    reexec_under_bundled_python(__file__)
    # Only reached once already running under the bundled interpreter —
    # os.execve() replaces the process image entirely, so anything computed
    # before the call above would simply be lost on the first (re-exec'ing)
    # invocation.
    revision = _kitty_source_revision()

    sys.path.insert(0, str(KITTY_SRC))
    sys.path.insert(0, str(HERE))

    try:
        from kitty.config import commented_out_default_config
        from kitty.constants import str_version
    except ImportError as exc:
        sys.exit(
            "Could not import kitty.config/kitty.constants — is kitty_source"
            f" built? Run {HERE / 'build_kitty.sh'} first.\n{exc}"
        )

    APP_CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    default_config = commented_out_default_config()
    APP_DEFAULT_CONFIG_PATH.write_text(default_config, encoding="utf-8")
    print(f"Wrote {APP_DEFAULT_CONFIG_PATH} ({len(default_config)} bytes)")

    version_info = {"version": str_version, "revision": revision}
    APP_VERSION_PATH.write_text(
        json.dumps(version_info, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {APP_VERSION_PATH} ({version_info['version']} {revision})")


if __name__ == "__main__":
    main()
