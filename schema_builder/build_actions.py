#!/usr/bin/env python3
"""Regenerate the app's ``config/actions.json`` directly from kitty's own
``kitty.actions.get_all_actions()`` registry (see ``extract_actions.py``).

Usage: python3 build_actions.py [output.json]

Prerequisite: run ``build_kitty.sh`` first (same as ``build_schema.py`` —
this needs the same kitty_source build, and the same bundled-Python re-exec;
see ``kitty_python.py``).

Unlike ``schema.json``, nothing here is hand-curated: the file is always
regenerated from scratch, no merge with a previous version, no backup —
every field comes straight from kitty's own action registry.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from kitty_python import reexec_under_bundled_python

HERE = Path(__file__).resolve().parent
KITTY_SRC = HERE / "kitty_source"
APP_ACTIONS_PATH = (
    HERE.parent / "src" / "pb_kitty_config_studio" / "config" / "actions.json"
)


def main() -> None:
    reexec_under_bundled_python(__file__)

    sys.path.insert(0, str(KITTY_SRC))
    sys.path.insert(0, str(HERE))

    try:
        from kitty.actions import get_all_actions, groups
    except ImportError as exc:
        sys.exit(
            "Could not import kitty.actions — is kitty_source built?"
            f" Run {HERE / 'build_kitty.sh'} first.\n{exc}"
        )

    from extract_actions import build_actions_skeleton

    skeleton = build_actions_skeleton(get_all_actions(), groups)

    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else APP_ACTIONS_PATH
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(skeleton, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    n_actions = sum(len(g["actions"]) for g in skeleton["groups"])
    print(f"Wrote {out_path} ({len(skeleton['groups'])} groups, {n_actions} actions)")


if __name__ == "__main__":
    main()
