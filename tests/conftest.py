"""Shared test setup.

Four things every test needs, regardless of what it imports:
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
  * an isolated `app_settings` backing file, since `qtbot.addWidget()`
    closes every registered window at teardown — for `MainWindow`/
    `_DefaultBindingsWindow` that fires the real `closeEvent`, which would
    otherwise write real window geometry to the developer's actual
    `platform.xdg.config_dir()` (e.g. `~/.config/pbkittyconfigstudio/`) on
    every test run. A test that wants to assert on the real save/load calls
    still can — it just overrides this fixture's monkeypatch itself.
"""

from __future__ import annotations

import builtins
import os
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

if not hasattr(builtins, "_"):
    builtins._ = lambda s: s

_SCHEMA_BUILDER_DIR = Path(__file__).resolve().parent.parent / "schema_builder"
if str(_SCHEMA_BUILDER_DIR) not in sys.path:
    sys.path.insert(0, str(_SCHEMA_BUILDER_DIR))


@pytest.fixture(autouse=True)
def _isolated_app_settings(tmp_path, monkeypatch):
    from pb_kitty_config_studio import app_settings

    ini_path = tmp_path / "settings.ini"
    monkeypatch.setattr(
        app_settings,
        "settings",
        lambda: QSettings(str(ini_path), QSettings.Format.IniFormat),
    )
