#!/usr/bin/env python3
"""Regenerate the app's ``config/key_names.json`` directly from kitty's own
key-name tables (modifiers, functional keys, character key aliases — see
``extract_key_names.py``).

Usage: python3 build_key_names.py [output.json]

Prerequisite: run ``build_kitty.sh`` first (same as ``build_actions.py`` —
this needs the same kitty_source build, and the same bundled-Python re-exec;
see ``kitty_python.py``).

Like ``actions.json``, nothing here is hand-curated: the file is always
regenerated from scratch, no merge with a previous version, no backup.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from kitty_python import reexec_under_bundled_python

HERE = Path(__file__).resolve().parent
KITTY_SRC = HERE / "kitty_source"
APP_KEY_NAMES_PATH = (
    HERE.parent / "src" / "pb_kitty_config_studio" / "config" / "key_names.json"
)
_MOD_PREFIX = "GLFW_MOD_"


def main() -> None:
    reexec_under_bundled_python(__file__)

    sys.path.insert(0, str(KITTY_SRC))
    sys.path.insert(0, str(HERE))

    try:
        from gen.key_constants import functional_key_names
        from kitty import fast_data_types
        from kitty.key_names import (
            character_key_name_aliases,
            functional_key_name_aliases,
        )
        from kitty.options.definition import definition
        from kitty.options.utils import mod_map
    except ImportError as exc:
        sys.exit(
            "Could not import kitty's key-name tables — is kitty_source built?"
            f" Run {HERE / 'build_kitty.sh'} first.\n{exc}"
        )

    from extract_key_names import build_key_names_skeleton

    modifier_bits = {
        name.removeprefix(_MOD_PREFIX): getattr(fast_data_types, name)
        for name in dir(fast_data_types)
        if name.startswith(_MOD_PREFIX)
    }
    (kitty_mod,) = (o for o in definition.iter_all_options() if o.name == "kitty_mod")

    skeleton = build_key_names_skeleton(
        modifier_bits,
        mod_map,
        kitty_mod.defval_as_string,
        list(functional_key_names),
        functional_key_name_aliases,
        character_key_name_aliases,
    )

    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else APP_KEY_NAMES_PATH
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(skeleton, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"Wrote {out_path} ({len(skeleton['modifiers'])} modifiers,"
        f" {len(skeleton['functional_keys'])} functional keys,"
        f" {len(skeleton['character_names'])} named characters)"
    )


if __name__ == "__main__":
    main()
