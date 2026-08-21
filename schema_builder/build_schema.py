#!/usr/bin/env python3
"""Regenerate the app's ``config/schema.json`` directly from kitty's own
``kitty.options.definition.definition`` object (see
``extract_definition.py``), merging in the curated UI-only fields already
present in the app's current schema (see ``merge_schema.py``).

Usage: python3 build_schema.py [output.json]

Prerequisite: run ``build_kitty.sh`` first (it clones/updates
``kitty_source`` and builds the ``kitty.fast_data_types`` C extension that
``kitty.options.definition`` needs — see that script for why).

``fast_data_types.so`` is linked against the specific Python interpreter
kitty downloaded for its own build (``kitty_source/dependencies/<platform>/
bin/python3``), not against this project's own Python. This script detects
that and transparently re-execs itself under that interpreter.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
KITTY_SRC = HERE / "kitty_source"
APP_SCHEMA_PATH = (
    HERE.parent / "src" / "pb_kitty_config_studio" / "config" / "schema.json"
)


def _bundled_python() -> Path | None:
    dep_dir = KITTY_SRC / "dependencies"
    if not dep_dir.is_dir():
        return None
    # The directory name encodes platform/arch (e.g. "linux-amd64"); dev.sh
    # only ever downloads the one matching the host, so just take it.
    for candidate in sorted(dep_dir.iterdir()):
        py = candidate / "bin" / "python3"
        if py.is_file():
            return py
    return None


def _reexec_under_bundled_python() -> None:
    bundled = _bundled_python()
    if bundled is None:
        sys.exit(f"kitty_source is not built yet. Run {HERE / 'build_kitty.sh'} first.")
    if Path(sys.executable).resolve() == bundled.resolve():
        return
    env = dict(os.environ)
    lib_dir = str(bundled.parent.parent / "lib")
    existing = env.get("LD_LIBRARY_PATH", "")
    env["LD_LIBRARY_PATH"] = f"{lib_dir}{os.pathsep}{existing}" if existing else lib_dir
    os.execve(str(bundled), [str(bundled), __file__, *sys.argv[1:]], env)


def _backup(path: Path) -> Path | None:
    """Copy *path* to a timestamped sibling before it gets overwritten.

    A small standalone re-implementation of ``core.kitty_conf.backup()``:
    this script runs under kitty's own bundled Python interpreter, which has
    neither PySide6 nor the app package on its path, so importing the app's
    own helper isn't an option here.
    """
    if not path.is_file():
        return None
    stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    backup_path = path.with_name(f"{path.name}.bak_{stamp}")
    backup_path.write_bytes(path.read_bytes())
    return backup_path


def main() -> None:
    _reexec_under_bundled_python()

    sys.path.insert(0, str(KITTY_SRC))
    sys.path.insert(0, str(HERE))

    try:
        from kitty.options.definition import definition
    except ImportError as exc:
        sys.exit(
            "Could not import kitty.options.definition — is kitty_source built?"
            f" Run {HERE / 'build_kitty.sh'} first.\n{exc}"
        )

    from extract_definition import build_skeleton
    from merge_schema import merge_schema

    skeleton = build_skeleton(definition)

    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else APP_SCHEMA_PATH
    existing = None
    if out_path.is_file():
        existing = json.loads(out_path.read_text(encoding="utf-8"))
        backup_path = _backup(out_path)
        if backup_path:
            print(f"Backed up previous schema to {backup_path}")

    merged = merge_schema(skeleton, existing)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    def _count(groups: list) -> tuple[int, int, int]:
        n_opts = sum(len(g["options"]) for g in groups)
        n_unknown = sum(
            1
            for g in groups
            for o in g["options"]
            if o["app_type"] == "UNKNOWN" or o["label"] == "UNKNOWN"
        )
        n_unknown += sum(1 for g in groups if g.get("icon") == "UNKNOWN")
        for g in groups:
            sub_opts, sub_unknown, _ = _count(g["subgroups"])
            n_opts += sub_opts
            n_unknown += sub_unknown
        return n_opts, n_unknown, len(groups)

    n_options, n_unknown, n_groups = _count(merged["groups"])
    print(
        f"Wrote {out_path} ({n_groups} top-level groups, {n_options} options,"
        f" {n_unknown} field(s) still UNKNOWN)"
    )


if __name__ == "__main__":
    main()
