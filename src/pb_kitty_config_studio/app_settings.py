"""Persistent application settings: window geometry and logging verbosity.

Backed by a single QSettings INI file under the platform's standard user
config directory (``platform.xdg.config_dir()``) — replaces the previous
per-module ``QSettings(IniFormat, UserScope, "cardolan", "PBKittyConfigStudio")``
layout, which wrote to ``~/.config/cardolan/`` on Linux instead of the
XDG-standard ``~/.config/pbkittyconfigstudio/``.

The language override lives here too, but is read/written through
``i18n.get_language_override()``/``set_language_override()`` — this module
only owns the underlying ``QSettings`` instance.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, QSettings

from pb_kitty_config_studio.platform.xdg import config_dir

_SETTINGS_FILE = "settings.ini"

_LOG_LEVEL_KEY = "logging/level"
DEFAULT_LOG_LEVEL = "INFO"
LOG_LEVELS = ("ERROR", "WARNING", "INFO", "DEBUG")


def settings() -> QSettings:
    return QSettings(str(config_dir() / _SETTINGS_FILE), QSettings.Format.IniFormat)


def get_log_level() -> str:
    """Return the persisted logging verbosity, or ``DEFAULT_LOG_LEVEL``."""
    val = settings().value(_LOG_LEVEL_KEY, DEFAULT_LOG_LEVEL)
    return val if isinstance(val, str) and val in LOG_LEVELS else DEFAULT_LOG_LEVEL


def set_log_level(level: str) -> None:
    """Persist *level* (one of ``LOG_LEVELS``) as the logging verbosity."""
    settings().setValue(_LOG_LEVEL_KEY, level)


def save_window_geometry(key: str, geometry: QRect) -> None:
    """Persist *geometry* (x, y, width, height) under *key* (e.g. "main")."""
    s = settings()
    s.beginGroup(f"window/{key}")
    s.setValue("x", geometry.x())
    s.setValue("y", geometry.y())
    s.setValue("width", geometry.width())
    s.setValue("height", geometry.height())
    s.endGroup()


def load_window_geometry(key: str) -> QRect | None:
    """Return the geometry previously saved under *key*, or None if there
    is none (first run, or an older settings file predating this feature)."""
    s = settings()
    s.beginGroup(f"window/{key}")
    try:
        if not all(s.contains(field) for field in ("x", "y", "width", "height")):
            return None
        return QRect(
            int(s.value("x")),
            int(s.value("y")),
            int(s.value("width")),
            int(s.value("height")),
        )
    finally:
        s.endGroup()
