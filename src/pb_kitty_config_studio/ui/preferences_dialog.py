"""Preferences dialog: language override and logging verbosity.

Replaces the old top-level "&Language" menu — its "System default" / language
list and restart notice are reused verbatim here as a form row instead.
"""

from __future__ import annotations

import logging

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from pb_kitty_config_studio import app_settings, i18n

_log = logging.getLogger(__name__)


class PreferencesDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(_("Preferences"))

        # Index 0 is always "System default" (code ""); the rest mirrors
        # i18n.available_languages() — index into this list is how the
        # combo box's current selection maps back to a language code.
        self._language_codes: list[str] = [""]
        self._language_combo = QComboBox()
        self._language_combo.addItem(_("System default"))
        for code, name in i18n.available_languages():
            self._language_codes.append(code)
            self._language_combo.addItem(name)

        current_language = i18n.get_language_override()
        self._language_combo.setCurrentIndex(
            self._language_codes.index(current_language)
            if current_language in self._language_codes
            else 0
        )

        self._log_level_combo = QComboBox()
        self._log_level_combo.addItems(app_settings.LOG_LEVELS)
        self._log_level_combo.setCurrentText(app_settings.get_log_level())

        form = QFormLayout()
        form.addRow(_("Language:"), self._language_combo)
        form.addRow(_("Log level:"), self._log_level_combo)

        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._on_accept)
        button_box.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(button_box)

    def _on_accept(self) -> None:
        previous_language = i18n.get_language_override()
        new_language = self._language_codes[self._language_combo.currentIndex()]
        if new_language != previous_language:
            i18n.set_language_override(new_language)
            _log.info(
                "Language override changed: %r -> %r", previous_language, new_language
            )

        new_level = self._log_level_combo.currentText()
        if new_level != app_settings.get_log_level():
            _log.info("Log level changed to %s", new_level)
        app_settings.set_log_level(new_level)
        logging.getLogger().setLevel(new_level)

        self.accept()

        if new_language != previous_language:
            QMessageBox.information(
                self,
                _("Language changed"),
                _("Restart PBKittyConfigStudio for the new language to take effect."),
            )
