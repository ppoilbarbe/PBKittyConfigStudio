"""Per-platform standard user configuration directory.

Deliberately hand-rolled rather than delegated to
``QStandardPaths.writableLocation(AppConfigLocation)``: that call resolves
against whatever organization/application name is currently registered on
the running ``QCoreApplication`` (see ``i18n.py``'s former ``_ORG``/``_APP``),
which is exactly the coupling this module exists to remove — every part of
the app that needs the config directory now gets the same, Qt-independent
answer regardless of what's registered on the application object.

Also Qt-free by the same reasoning as ``platform/desktop.py``'s
``_xdg_data_home()``: it must be usable before any ``QApplication`` exists.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_APP_ID = "pbkittyconfigstudio"
_APP_NAME = "PBKittyConfigStudio"


def config_dir() -> Path:
    """Return this app's user config directory for the current platform,
    creating it (and any missing parents) if it doesn't already exist.

    - Linux: ``$XDG_CONFIG_HOME/pbkittyconfigstudio`` (falls back to
      ``~/.config/pbkittyconfigstudio`` per the XDG Base Directory spec).
    - macOS: ``~/Library/Application Support/PBKittyConfigStudio``.
    - Windows: ``%APPDATA%\\PBKittyConfigStudio`` (falls back to
      ``~/AppData/Roaming/PBKittyConfigStudio`` if unset).
    """
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / _APP_NAME
    elif sys.platform.startswith("win"):
        appdata = os.environ.get("APPDATA", "")
        root = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        base = root / _APP_NAME
    else:
        xdg_config_home = os.environ.get("XDG_CONFIG_HOME", "")
        p = Path(xdg_config_home) if xdg_config_home else None
        root = p if (p and p.is_absolute()) else Path.home() / ".config"
        base = root / _APP_ID

    base.mkdir(parents=True, exist_ok=True)
    return base
