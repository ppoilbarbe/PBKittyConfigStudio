from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from pb_kitty_config_studio.ui.preferences_dialog import PreferencesDialog


def test_dialog_lists_system_default_and_available_languages(qtbot, monkeypatch):
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.available_languages",
        lambda: [("en", "English"), ("fr", "Français")],
    )
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.get_language_override",
        lambda: "",
    )
    dialog = PreferencesDialog()
    qtbot.addWidget(dialog)
    items = [
        dialog._language_combo.itemText(i)
        for i in range(dialog._language_combo.count())
    ]
    assert items == ["System default", "English", "Français"]
    assert dialog._language_combo.currentIndex() == 0


def test_dialog_preselects_current_language_override(qtbot, monkeypatch):
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.available_languages",
        lambda: [("en", "English"), ("fr", "Français")],
    )
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.get_language_override",
        lambda: "fr",
    )
    dialog = PreferencesDialog()
    qtbot.addWidget(dialog)
    assert dialog._language_combo.currentText() == "Français"


def test_dialog_preselects_current_log_level(qtbot, monkeypatch):
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.available_languages",
        lambda: [],
    )
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.app_settings.get_log_level",
        lambda: "DEBUG",
    )
    dialog = PreferencesDialog()
    qtbot.addWidget(dialog)
    assert dialog._log_level_combo.currentText() == "DEBUG"


def test_accept_persists_log_level_and_applies_it_immediately(qtbot, monkeypatch):
    import logging

    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.available_languages",
        lambda: [],
    )
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.app_settings.get_log_level",
        lambda: "INFO",
    )
    persisted = []
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.app_settings.set_log_level",
        lambda level: persisted.append(level),
    )

    dialog = PreferencesDialog()
    qtbot.addWidget(dialog)
    dialog._log_level_combo.setCurrentText("DEBUG")
    dialog._on_accept()

    assert persisted == ["DEBUG"]
    assert logging.getLogger().level == logging.DEBUG
    logging.getLogger().setLevel(logging.WARNING)  # don't leak into other tests


def test_accept_persists_language_and_shows_restart_notice(qtbot, monkeypatch):
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.available_languages",
        lambda: [("fr", "Français")],
    )
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.get_language_override",
        lambda: "",
    )
    persisted = []
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.set_language_override",
        lambda code: persisted.append(code),
    )
    informed = []
    monkeypatch.setattr(
        QMessageBox, "information", lambda *a, **k: informed.append(True)
    )

    dialog = PreferencesDialog()
    qtbot.addWidget(dialog)
    dialog._language_combo.setCurrentIndex(1)
    dialog._on_accept()

    assert persisted == ["fr"]
    assert informed == [True]


def test_accept_does_not_show_restart_notice_when_language_unchanged(
    qtbot, monkeypatch
):
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.available_languages",
        lambda: [("fr", "Français")],
    )
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.get_language_override",
        lambda: "",
    )
    monkeypatch.setattr(
        "pb_kitty_config_studio.ui.preferences_dialog.i18n.set_language_override",
        lambda code: (_ for _ in ()).throw(AssertionError("should not be called")),
    )
    informed = []
    monkeypatch.setattr(
        QMessageBox, "information", lambda *a, **k: informed.append(True)
    )

    dialog = PreferencesDialog()
    qtbot.addWidget(dialog)
    dialog._on_accept()

    assert informed == []
