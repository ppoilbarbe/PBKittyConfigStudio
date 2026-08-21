"""Shared test setup.

Three things every test needs, regardless of what it imports:
  * an offscreen Qt platform, since CI (and most dev machines running the
    suite headless) has no display server;
  * a `_()` builtin, since gettext normally installs it at app startup
    (`i18n.setup()`) but the UI modules call it unconditionally — tests that
    care about real translations install their own via `i18n.setup()`;
  * `schema_builder/` on `sys.path` — it is a standalone tool, not part of
    the `pb_kitty_config_studio` package (no `__init__.py`, imported as
    bare top-level modules — see `merge_schema.py`/`extract_definition.py`),
    so its modules aren't importable without this. Only `merge_schema.py`
    and `rst_clean.py` are actually exercised this way (pure, dependency-
    free — see CODING.md's "Testing schema_builder" section); anything
    importing real kitty source (`extract_definition.py`'s production path)
    still needs `kitty_source/` built and is out of scope for this suite.
"""

from __future__ import annotations

import builtins
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

if not hasattr(builtins, "_"):
    builtins._ = lambda s: s

_SCHEMA_BUILDER_DIR = Path(__file__).resolve().parent.parent / "schema_builder"
if str(_SCHEMA_BUILDER_DIR) not in sys.path:
    sys.path.insert(0, str(_SCHEMA_BUILDER_DIR))
