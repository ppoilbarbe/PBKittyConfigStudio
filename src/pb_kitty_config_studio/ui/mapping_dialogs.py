"""Add/edit dialogs for the Mappings tab's two mapping types."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from pb_kitty_config_studio.core.mappings import (
    KeyMapping,
    MouseMapping,
    looks_like_incomplete_key_spec,
    looks_like_key_spec,
)

_KITTY_ACTIONS_URL = "https://sw.kovidgoyal.net/kitty/actions"


def _open_actions_help() -> None:
    QDesktopServices.openUrl(QUrl(_KITTY_ACTIONS_URL))


# Suggestions only — the combo boxes stay editable and accept any text, kitty
# itself has ~150 possible actions and no client-side validation is
# attempted here.
MAP_ACTION_SUGGESTIONS = [
    "new_tab",
    "new_window",
    "new_os_window",
    "close_window",
    "close_tab",
    "next_window",
    "previous_window",
    "next_tab",
    "previous_tab",
    "move_window_forward",
    "move_window_backward",
    "copy_to_clipboard",
    "paste_from_clipboard",
    "paste_from_selection",
    "pass_selection_to_program",
    "scroll_line_up",
    "scroll_line_down",
    "scroll_page_up",
    "scroll_page_down",
    "scroll_home",
    "scroll_end",
    "scroll_to_prompt",
    "show_scrollback",
    "increase_font_size",
    "decrease_font_size",
    "reset_font_size",
    "toggle_fullscreen",
    "toggle_maximized",
    "launch",
    "combine",
    "send_text",
    "open_url",
    "quit",
    "reload_config",
    "edit_config_file",
    "kitty_shell",
    "create_marker",
    "remove_marker",
    "signal_child",
]

MOUSE_MAP_ACTION_SUGGESTIONS = [
    "mouse_click_url",
    "mouse_click_url_or_select",
    "mouse_selection",
    "mouse_handle_click",
    "paste_from_selection",
    "paste_selection",
    "discard_event",
    "mouse_show_command_output",
]

MOUSE_BUTTON_SUGGESTIONS = ["left", "middle", "right", "b4", "b5"]

MOUSE_EVENT_TYPES = [
    "press",
    "release",
    "click",
    "doublepress",
    "triplepress",
    "doubleclick",
]

_WARNING_STYLE = "color: #b45309; font-size: 10px;"
_INVALID_FIELD_STYLE = "border: 1px solid #b45309;"


def _split_action_line(action_line: str) -> tuple[str, str]:
    parts = action_line.split(maxsplit=1)
    action = parts[0] if parts else ""
    args = parts[1] if len(parts) > 1 else ""
    return action, args


def _join_action_line(action: str, args: str) -> str:
    action = action.strip()
    args = args.strip()
    if not action:
        return ""
    return f"{action} {args}" if args else action


class _ActionFields:
    """The action-name combo + arguments field shared by both dialogs."""

    def __init__(
        self, suggestions: list[str], action_line: str, form: QFormLayout
    ) -> None:
        self.action_combo = QComboBox()
        self.action_combo.setEditable(True)
        self.action_combo.addItems(suggestions)
        self.action_combo.setToolTip(
            _(
                "The kitty action to run. Pick a suggestion or type any action"
                " name — not limited to this list."
            )
        )

        self.args_edit = QLineEdit()
        self.args_edit.setToolTip(
            _(
                "Arguments for the action, exactly as they would appear after"
                " the action name on the map/mouse_map line."
            )
        )

        action, args = _split_action_line(action_line)
        self.action_combo.setCurrentText(action)
        self.args_edit.setText(args)

        form.addRow(_("Action:"), self.action_combo)
        form.addRow(_("Arguments:"), self.args_edit)

    def action_line(self) -> str:
        return _join_action_line(self.action_combo.currentText(), self.args_edit.text())


class KeyMappingDialog(QDialog):
    """Add/edit dialog for one ``map`` (keyboard shortcut) line."""

    def __init__(
        self, existing: KeyMapping | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        title = _("Edit Key Mapping") if existing else _("Add Key Mapping")
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        # Window-modal, not exec()'s application-modal default: blocks only
        # the main window this dialog was opened from, so the "Default
        # Bindings" reference window (a separate top-level window, kept open
        # precisely to copy from while filling this dialog in) stays usable.
        self.setWindowModality(Qt.WindowModality.WindowModal)

        self._key_edit = QLineEdit(existing.key if existing else "")
        self._key_edit.setPlaceholderText("ctrl+shift+t")
        self._key_edit.setToolTip(
            _(
                "Key combination as kitty expects it, e.g. ctrl+shift+t or"
                " kitty_mod+enter. Chain combinations with '>' for a multi-key"
                " sequence, e.g. ctrl+x>ctrl+s."
            )
        )
        self._key_edit.textChanged.connect(self._update_key_hint)

        self._key_warning = QLabel(
            _(
                "This doesn't look like a valid key combination — it will be"
                " saved as-is."
            )
        )
        self._key_warning.setStyleSheet(_WARNING_STYLE)
        self._key_warning.setWordWrap(True)
        self._key_warning.setVisible(False)

        form = QFormLayout()
        form.addRow(_("Key:"), self._key_edit)
        form.addRow("", self._key_warning)
        self._action_fields = _ActionFields(
            MAP_ACTION_SUGGESTIONS, existing.action_line if existing else "", form
        )

        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Help
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        button_box.helpRequested.connect(_open_actions_help)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(button_box)

        self._update_key_hint(self._key_edit.text())

    def _update_key_hint(self, text: str) -> None:
        stripped = text.strip()
        invalid = (
            bool(stripped)
            and not looks_like_key_spec(stripped)
            and not looks_like_incomplete_key_spec(stripped)
        )
        self._key_warning.setVisible(invalid)
        self._key_edit.setStyleSheet(_INVALID_FIELD_STYLE if invalid else "")

    def mapping(self) -> KeyMapping:
        return KeyMapping(
            key=self._key_edit.text().strip(),
            action_line=self._action_fields.action_line(),
        )

    @staticmethod
    def get_mapping(
        parent: QWidget | None, existing: KeyMapping | None = None
    ) -> KeyMapping | None:
        dialog = KeyMappingDialog(existing, parent)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        mapping = dialog.mapping()
        return mapping if mapping.key else None


class MouseMappingDialog(QDialog):
    """Add/edit dialog for one ``mouse_map`` line."""

    def __init__(
        self, existing: MouseMapping | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        title = _("Edit Mouse Mapping") if existing else _("Add Mouse Mapping")
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        # See KeyMappingDialog's __init__ for why: keeps the "Default
        # Bindings" reference window usable while this dialog is open.
        self.setWindowModality(Qt.WindowModality.WindowModal)

        self._button_combo = QComboBox()
        self._button_combo.setEditable(True)
        self._button_combo.addItems(MOUSE_BUTTON_SUGGESTIONS)
        self._button_combo.setCurrentText(existing.button if existing else "left")
        self._button_combo.setToolTip(
            _(
                "Mouse button, optionally prefixed with modifiers, e.g. left or"
                " shift+left."
            )
        )

        self._event_combo = QComboBox()
        self._event_combo.addItems(MOUSE_EVENT_TYPES)
        if existing is not None and existing.event in MOUSE_EVENT_TYPES:
            self._event_combo.setCurrentText(existing.event)
        self._event_combo.setToolTip(_("Which mouse event triggers the action."))

        modes = set((existing.modes if existing else "ungrabbed").split(","))
        self._grabbed_check = QCheckBox(_("Grabbed"))
        self._grabbed_check.setChecked("grabbed" in modes)
        self._grabbed_check.setToolTip(
            _(
                "Apply this mapping even when the program running in the"
                " terminal (e.g. vim, tmux) has grabbed mouse input."
            )
        )
        self._ungrabbed_check = QCheckBox(_("Ungrabbed"))
        self._ungrabbed_check.setChecked("ungrabbed" in modes)
        self._ungrabbed_check.setToolTip(
            _(
                "Apply this mapping when the mouse is not grabbed by the"
                " program running in the terminal — kitty itself handles it."
            )
        )
        self._grabbed_check.toggled.connect(self._update_ok_enabled)
        self._ungrabbed_check.toggled.connect(self._update_ok_enabled)

        modes_row = QHBoxLayout()
        modes_row.addWidget(self._grabbed_check)
        modes_row.addWidget(self._ungrabbed_check)
        modes_row.addStretch(1)

        form = QFormLayout()
        form.addRow(_("Button:"), self._button_combo)
        form.addRow(_("Event type:"), self._event_combo)
        form.addRow(_("Modes:"), modes_row)
        self._action_fields = _ActionFields(
            MOUSE_MAP_ACTION_SUGGESTIONS, existing.action_line if existing else "", form
        )

        self._button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Help
        )
        self._button_box.accepted.connect(self.accept)
        self._button_box.rejected.connect(self.reject)
        self._button_box.helpRequested.connect(_open_actions_help)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._button_box)

        self._update_ok_enabled()

    def _update_ok_enabled(self) -> None:
        has_mode = self._grabbed_check.isChecked() or self._ungrabbed_check.isChecked()
        self._button_box.button(QDialogButtonBox.StandardButton.Ok).setEnabled(has_mode)

    def mapping(self) -> MouseMapping:
        modes = ",".join(
            mode
            for mode, checked in (
                ("grabbed", self._grabbed_check.isChecked()),
                ("ungrabbed", self._ungrabbed_check.isChecked()),
            )
            if checked
        )
        return MouseMapping(
            button=self._button_combo.currentText().strip(),
            event=self._event_combo.currentText(),
            modes=modes,
            action_line=self._action_fields.action_line(),
        )

    @staticmethod
    def get_mapping(
        parent: QWidget | None, existing: MouseMapping | None = None
    ) -> MouseMapping | None:
        dialog = MouseMappingDialog(existing, parent)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        mapping = dialog.mapping()
        return mapping if mapping.button else None
