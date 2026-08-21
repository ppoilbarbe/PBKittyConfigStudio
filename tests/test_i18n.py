from __future__ import annotations

import builtins

from PySide6.QtCore import QSettings

from pb_kitty_config_studio import i18n


def test_system_language_prefers_language_env(monkeypatch):
    monkeypatch.setenv("LANGUAGE", "fr_FR.UTF-8:en")
    assert i18n.system_language() == "fr"


def test_system_language_falls_back_through_locale_env_vars(monkeypatch):
    monkeypatch.delenv("LANGUAGE", raising=False)
    monkeypatch.delenv("LC_ALL", raising=False)
    monkeypatch.delenv("LC_MESSAGES", raising=False)
    monkeypatch.setenv("LANG", "de_DE.UTF-8")
    assert i18n.system_language() == "de"


def test_system_language_falls_back_to_locale_module(monkeypatch):
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(i18n.locale, "getlocale", lambda: ("es_ES", "UTF-8"))
    assert i18n.system_language() == "es"


def test_system_language_defaults_to_en_when_nothing_is_set(monkeypatch):
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(i18n.locale, "getlocale", lambda: (None, None))
    assert i18n.system_language() == "en"


def test_system_language_tolerates_a_broken_locale_module(monkeypatch):
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(var, raising=False)

    def _raise():
        raise ValueError("unsupported locale setting")

    monkeypatch.setattr(i18n.locale, "getlocale", _raise)
    assert i18n.system_language() == "en"


def test_available_languages_includes_bundled_catalogues():
    langs = dict(i18n.available_languages())
    assert langs["en"] == "English"
    assert langs["fr"] == "Français"


def test_available_languages_skips_a_catalogue_that_disappears_mid_scan(monkeypatch):
    real_translation = i18n.gettext.translation

    def _flaky(domain, localedir, languages):
        if languages == ["fr"]:
            raise FileNotFoundError
        return real_translation(domain, localedir=localedir, languages=languages)

    monkeypatch.setattr(i18n.gettext, "translation", _flaky)
    langs = dict(i18n.available_languages())
    assert "fr" not in langs
    assert "en" in langs


def test_language_override_roundtrip(monkeypatch, tmp_path):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(i18n, "_settings", lambda: settings)

    assert i18n.get_language_override() == ""
    i18n.set_language_override("fr")
    assert i18n.get_language_override() == "fr"


def test_setup_installs_a_working_gettext_translation(qapp, monkeypatch):
    # Restore whatever builtins._ was before this test regardless of what
    # i18n.setup() below installs, so other tests aren't affected by
    # translation state leaking across the session.
    monkeypatch.setattr(builtins, "_", builtins._)
    monkeypatch.setattr(i18n, "get_language_override", lambda: "fr")

    i18n.setup(qapp)

    assert builtins._("language_name") == "Français"


def test_setup_falls_back_to_a_no_op_translation_for_unknown_language(
    qapp, monkeypatch
):
    monkeypatch.setattr(builtins, "_", builtins._)
    monkeypatch.setattr(i18n, "get_language_override", lambda: "xx-not-a-language")

    i18n.setup(qapp)

    assert builtins._("language_name") == "language_name"
