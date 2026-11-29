"""Bundled non-Python assets (the application icon, UI icons)."""

from __future__ import annotations

from pathlib import Path

_DIR = Path(__file__).parent


def icon_path() -> Path | None:
    path = _DIR / "pbkittyconfigstudio.png"
    return path if path.is_file() else None


def cancel_icon_path() -> Path | None:
    """Icon for the "reset this setting to its default" button."""
    path = _DIR / "cancel.svg"
    return path if path.is_file() else None


def refresh_icon_path() -> Path | None:
    """Icon for the "reread file" menu action."""
    path = _DIR / "refresh.svg"
    return path if path.is_file() else None


def quit_icon_path() -> Path | None:
    """Icon for the "quit" menu action."""
    path = _DIR / "quit.svg"
    return path if path.is_file() else None


def save_icon_path() -> Path | None:
    """Icon for the "save" menu action."""
    path = _DIR / "save.svg"
    return path if path.is_file() else None


def save_as_icon_path() -> Path | None:
    """Icon for the "save as" menu action."""
    path = _DIR / "save-as.svg"
    return path if path.is_file() else None


def help_about_icon_path() -> Path | None:
    """Icon for the "about" menu action."""
    path = _DIR / "help-about.svg"
    return path if path.is_file() else None


def clear_config_icon_path() -> Path | None:
    """Icon for the "restore default configuration" menu action."""
    path = _DIR / "clear-all-data.svg"
    return path if path.is_file() else None


def previous_icon_path() -> Path | None:
    """Icon for the "revert this setting to its saved value" button, and
    the "find previous match" button in the Default Bindings window."""
    path = _DIR / "previous.svg"
    return path if path.is_file() else None


def next_icon_path() -> Path | None:
    """Icon for the "find next match" button in the Default Bindings window."""
    path = _DIR / "next.svg"
    return path if path.is_file() else None


def search_icon_path() -> Path | None:
    """Icon for the "search" button in the Default Bindings window."""
    path = _DIR / "search.svg"
    return path if path.is_file() else None


def expand_all_icon_path() -> Path | None:
    """Icon for the "expand all sections" button in the Default Bindings
    window."""
    path = _DIR / "expand-all.svg"
    return path if path.is_file() else None


def collapse_all_icon_path() -> Path | None:
    """Icon for the "collapse all sections" button in the Default Bindings
    window."""
    path = _DIR / "collapse-all.svg"
    return path if path.is_file() else None


def preferences_icon_path() -> Path | None:
    """Icon for the "preferences" menu action."""
    path = _DIR / "preferences-system.svg"
    return path if path.is_file() else None


def help_documentation_icon_path() -> Path | None:
    """Icon for the "kitty documentation" menu action."""
    path = _DIR / "help-user-manual.svg"
    return path if path.is_file() else None


def help_options_icon_path() -> Path | None:
    """Icon for the "kitty options reference" menu action."""
    path = _DIR / "help-config-options.svg"
    return path if path.is_file() else None
