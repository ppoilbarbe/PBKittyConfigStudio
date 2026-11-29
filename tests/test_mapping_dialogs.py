from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox

from pb_kitty_config_studio.core.mappings import KeyMapping, MouseMapping
from pb_kitty_config_studio.ui import mapping_dialogs
from pb_kitty_config_studio.ui.mapping_dialogs import (
    KeyMappingDialog,
    MouseMappingDialog,
)


def test_key_mapping_dialog_is_window_modal_not_application_modal(qtbot):
    # Application-modal (exec()'s default with no modality set) would also
    # block the separate, non-modal "Default Bindings" reference window —
    # defeating its purpose of staying usable for copy/paste while this
    # dialog is open. Window-modal blocks only this dialog's own parent
    # window (the main window), not unrelated top-level windows.
    dialog = KeyMappingDialog()
    qtbot.addWidget(dialog)
    assert dialog.windowModality() == Qt.WindowModality.WindowModal


def test_mouse_mapping_dialog_is_window_modal_not_application_modal(qtbot):
    dialog = MouseMappingDialog()
    qtbot.addWidget(dialog)
    assert dialog.windowModality() == Qt.WindowModality.WindowModal


def test_key_mapping_dialog_starts_empty_when_adding(qtbot):
    dialog = KeyMappingDialog()
    qtbot.addWidget(dialog)
    mapping = dialog.mapping()
    assert mapping == KeyMapping(key="", action_line="")


def test_key_mapping_dialog_fields_have_tooltips(qtbot):
    dialog = KeyMappingDialog()
    qtbot.addWidget(dialog)
    assert dialog._key_edit.toolTip()
    assert dialog._action_fields.action_combo.toolTip()
    assert dialog._action_fields.args_edit.toolTip()


def test_key_mapping_dialog_prefills_from_existing(qtbot):
    existing = KeyMapping(key="ctrl+shift+t", action_line="new_window less @selection")
    dialog = KeyMappingDialog(existing)
    qtbot.addWidget(dialog)
    assert dialog._key_edit.text() == "ctrl+shift+t"
    assert dialog._action_fields.action_combo.currentText() == "new_window"
    assert dialog._action_fields.args_edit.text() == "less @selection"


def test_key_mapping_dialog_mapping_recombines_action_and_arguments(qtbot):
    dialog = KeyMappingDialog()
    qtbot.addWidget(dialog)
    dialog._key_edit.setText("ctrl+a")
    dialog._action_fields.action_combo.setCurrentText("send_text")
    dialog._action_fields.args_edit.setText("all hello")
    assert dialog.mapping() == KeyMapping(
        key="ctrl+a", action_line="send_text all hello"
    )


def test_key_mapping_dialog_action_without_arguments_has_no_trailing_space(qtbot):
    dialog = KeyMappingDialog()
    qtbot.addWidget(dialog)
    dialog._key_edit.setText("ctrl+a")
    dialog._action_fields.action_combo.setCurrentText("new_tab")
    assert dialog.mapping().action_line == "new_tab"


def test_key_mapping_dialog_warns_on_invalid_key_but_stays_enabled(qtbot):
    dialog = KeyMappingDialog()
    qtbot.addWidget(dialog)
    dialog.show()
    dialog._key_edit.setText("not a key!!")
    assert dialog._key_warning.isVisible()


def test_key_mapping_dialog_hides_warning_for_valid_key(qtbot):
    dialog = KeyMappingDialog()
    qtbot.addWidget(dialog)
    dialog.show()
    dialog._key_edit.setText("not a key!!")
    dialog._key_edit.setText("ctrl+shift+t")
    assert not dialog._key_warning.isVisible()


def test_key_mapping_dialog_never_warns_while_typing_a_valid_key(qtbot):
    dialog = KeyMappingDialog()
    qtbot.addWidget(dialog)
    dialog.show()
    dialog._key_edit.setFocus()
    for char in "kitty_mod+shift+)":
        qtbot.keyClicks(dialog._key_edit, char)
        assert not dialog._key_warning.isVisible(), dialog._key_edit.text()
    assert dialog._key_edit.text() == "kitty_mod+shift+)"


def test_key_mapping_dialog_shows_no_warning_when_key_field_is_empty(qtbot):
    dialog = KeyMappingDialog()
    qtbot.addWidget(dialog)
    dialog.show()
    assert not dialog._key_warning.isVisible()


def test_key_mapping_dialog_help_button_opens_kitty_actions_docs(qtbot, monkeypatch):
    opened = []
    monkeypatch.setattr(
        mapping_dialogs.QDesktopServices,
        "openUrl",
        lambda url: opened.append(url.toString()),
    )
    dialog = KeyMappingDialog()
    qtbot.addWidget(dialog)
    button_box = dialog.findChild(QDialogButtonBox)
    button_box.helpRequested.emit()
    assert opened == ["https://sw.kovidgoyal.net/kitty/actions"]


def test_key_mapping_dialog_get_mapping_returns_none_when_cancelled(qtbot, monkeypatch):
    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.DialogCode.Rejected)
    assert KeyMappingDialog.get_mapping(None) is None


def test_key_mapping_dialog_get_mapping_returns_none_when_key_is_blank(
    qtbot, monkeypatch
):
    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    assert KeyMappingDialog.get_mapping(None) is None


def test_key_mapping_dialog_get_mapping_returns_mapping_when_accepted(
    qtbot, monkeypatch
):
    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    original = KeyMappingDialog.__init__

    def _init_and_fill(self, existing=None, parent=None):
        original(self, existing, parent)
        self._key_edit.setText("ctrl+shift+t")
        self._action_fields.action_combo.setCurrentText("new_tab")

    monkeypatch.setattr(KeyMappingDialog, "__init__", _init_and_fill)
    result = KeyMappingDialog.get_mapping(None)
    assert result == KeyMapping(key="ctrl+shift+t", action_line="new_tab")


def test_mouse_mapping_dialog_fields_have_tooltips(qtbot):
    dialog = MouseMappingDialog()
    qtbot.addWidget(dialog)
    assert dialog._button_combo.toolTip()
    assert dialog._event_combo.toolTip()
    assert dialog._grabbed_check.toolTip()
    assert dialog._ungrabbed_check.toolTip()
    assert dialog._action_fields.action_combo.toolTip()
    assert dialog._action_fields.args_edit.toolTip()


def test_mouse_mapping_dialog_defaults_to_left_click_ungrabbed(qtbot):
    dialog = MouseMappingDialog()
    qtbot.addWidget(dialog)
    mapping = dialog.mapping()
    assert mapping.button == "left"
    assert mapping.modes == "ungrabbed"


def test_mouse_mapping_dialog_prefills_from_existing(qtbot):
    existing = MouseMapping(
        button="shift+left",
        event="press",
        modes="grabbed,ungrabbed",
        action_line="mouse_selection normal",
    )
    dialog = MouseMappingDialog(existing)
    qtbot.addWidget(dialog)
    assert dialog._button_combo.currentText() == "shift+left"
    assert dialog._event_combo.currentText() == "press"
    assert dialog._grabbed_check.isChecked()
    assert dialog._ungrabbed_check.isChecked()
    assert dialog._action_fields.action_combo.currentText() == "mouse_selection"
    assert dialog._action_fields.args_edit.text() == "normal"


def test_mouse_mapping_dialog_joins_both_modes_when_checked(qtbot):
    dialog = MouseMappingDialog()
    qtbot.addWidget(dialog)
    dialog._grabbed_check.setChecked(True)
    assert dialog.mapping().modes == "grabbed,ungrabbed"


def test_mouse_mapping_dialog_disables_ok_when_no_mode_checked(qtbot):
    dialog = MouseMappingDialog()
    qtbot.addWidget(dialog)
    dialog._ungrabbed_check.setChecked(False)
    ok_button = dialog._button_box.button(QDialogButtonBox.StandardButton.Ok)
    assert not ok_button.isEnabled()


def test_mouse_mapping_dialog_help_button_opens_kitty_actions_docs(qtbot, monkeypatch):
    opened = []
    monkeypatch.setattr(
        mapping_dialogs.QDesktopServices,
        "openUrl",
        lambda url: opened.append(url.toString()),
    )
    dialog = MouseMappingDialog()
    qtbot.addWidget(dialog)
    dialog._button_box.helpRequested.emit()
    assert opened == ["https://sw.kovidgoyal.net/kitty/actions"]


def test_mouse_mapping_dialog_get_mapping_returns_none_when_cancelled(
    qtbot, monkeypatch
):
    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.DialogCode.Rejected)
    assert MouseMappingDialog.get_mapping(None) is None


def test_mouse_mapping_dialog_get_mapping_returns_none_when_button_is_blank(
    qtbot, monkeypatch
):
    monkeypatch.setattr(QDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    original = MouseMappingDialog.__init__

    def _init_and_clear(self, existing=None, parent=None):
        original(self, existing, parent)
        self._button_combo.setCurrentText("")

    monkeypatch.setattr(MouseMappingDialog, "__init__", _init_and_clear)
    assert MouseMappingDialog.get_mapping(None) is None
