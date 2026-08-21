"""Internationalisation bootstrap.

Call ``setup(app)`` once, before creating the main window. It:
  * reads the language override from QSettings (if set),
  * detects the system language as a fallback,
  * loads the matching gettext catalogue (falls back to a no-op),
  * installs ``_()`` as a builtin for every Python-side string.
"""

from __future__ import annotations

import gettext
import locale
import os
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QSettings, QTranslator
from PySide6.QtWidgets import QApplication

_DOMAIN = "pb_kitty_config_studio"
_LOCALE_DIR = Path(__file__).parent / "locale"
_ORG = "cardolan"
_APP = "PBKittyConfigStudio"
_SETTINGS_KEY = "language/override"


def system_language() -> str:
    """Best-effort system language code (e.g. "fr", "en")."""
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var)
        if val:
            return val.split(":")[0].split(".")[0].split("_")[0]
    try:
        lang, _enc = locale.getlocale()
        if lang:
            return lang.split("_")[0]
    except (ValueError, TypeError):
        pass
    return "en"


def available_languages() -> list[tuple[str, str]]:
    """Return ``[(lang_code, lang_name_in_that_language), …]`` sorted by code.

    Discovered dynamically from the ``.mo`` files under the locale
    directory; each catalogue must define a ``language_name`` msgid.
    """
    result: list[tuple[str, str]] = []
    for mo_path in sorted(_LOCALE_DIR.glob(f"*/LC_MESSAGES/{_DOMAIN}.mo")):
        lang_code = mo_path.parts[-3]
        try:
            t = gettext.translation(
                _DOMAIN, localedir=str(_LOCALE_DIR), languages=[lang_code]
            )
        except FileNotFoundError:
            continue
        lang_name = t.gettext("language_name")
        result.append(
            (lang_code, lang_name if lang_name != "language_name" else lang_code)
        )
    return result


def _settings() -> QSettings:
    return QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, _ORG, _APP)


def get_language_override() -> str:
    """Return the saved language code, or "" for the system default."""
    val = _settings().value(_SETTINGS_KEY, "")
    return val if isinstance(val, str) else ""


def set_language_override(code: str) -> None:
    """Persist *code* as the language override ("" clears the override)."""
    _settings().setValue(_SETTINGS_KEY, code)


class _GettextTranslator(QTranslator):
    """Qt translator delegating every lookup to a gettext catalogue."""

    def __init__(
        self, translation: gettext.NullTranslations, parent: QApplication
    ) -> None:
        super().__init__(parent)
        self._t = translation

    def translate(self, context, source_text, disambiguation=None, n=-1) -> str:  # noqa: ANN001
        return self._t.gettext(source_text)


def setup(app: QApplication) -> None:
    """Install translations for *app*. Safe to call more than once."""
    override = get_language_override()
    lang = override if override else system_language()

    try:
        t: gettext.NullTranslations = gettext.translation(
            _DOMAIN, localedir=str(_LOCALE_DIR), languages=[lang]
        )
    except FileNotFoundError:
        t = gettext.NullTranslations()

    t.install()
    # Marks "language_name" for pybabel extraction: available_languages()
    # below looks it up dynamically via a per-catalogue gettext.translation()
    # object, which pybabel's static `_()` scan cannot see.
    _("language_name")

    app.installTranslator(_GettextTranslator(t, app))

    qt_translations = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    qt_translator = QTranslator(app)
    if qt_translator.load(f"qtbase_{lang.split('_')[0]}", qt_translations):
        app.installTranslator(qt_translator)
