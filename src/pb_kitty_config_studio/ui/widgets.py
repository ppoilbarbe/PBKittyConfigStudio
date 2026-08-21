"""One widget class per schema setting ``app_type``.

Every widget exposes the same tiny contract so ``main_window.py`` can build
and wire them up generically:

  * ``value_changed`` — Signal emitted whenever the user changes the
    control, carrying the new value in the same shape ``value()`` returns
    (``str`` for single-value settings, ``list[str]`` for a multi-value one
    — i.e. any setting with ``setting["multi"]`` true, such as
    ``font_features``/``modify_font``).
  * ``set_value(...)`` — programmatically set the displayed value without
    emitting ``value_changed``.
  * ``value()`` — the current value in kitty.conf-ready text form.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

# Numeric bounds used when a schema entry declares no min/max of its own —
# wide enough to be effectively "no control", as the schema says it should
# be in that case.
_UNBOUNDED_INT = (-2_000_000_000, 2_000_000_000)
_UNBOUNDED_FLOAT = (-1_000_000.0, 1_000_000.0)


class ColorSettingWidget(QWidget):
    value_changed = Signal(str)

    def __init__(self, default: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._default = default

        self._swatch = QPushButton()
        self._swatch.setFixedSize(32, 24)
        self._swatch.clicked.connect(self._pick_color)

        self._edit = QLineEdit()
        self._edit.textEdited.connect(self._on_text_edited)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._swatch)
        layout.addWidget(self._edit, 1)

        self.set_value(default)

    def _paint_swatch(self, text: str) -> None:
        color = QColor(text)
        css = text if color.isValid() else "transparent"
        border = "#4338ca"
        self._swatch.setStyleSheet(
            f"background-color: {css}; border: 1px solid {border}; border-radius: 4px;"
        )

    def _on_text_edited(self, text: str) -> None:
        self._paint_swatch(text)
        self.value_changed.emit(text)

    def _pick_color(self) -> None:
        seed = QColor(self._edit.text())
        if not seed.isValid():
            seed = QColor(
                self._default if QColor(self._default).isValid() else "#000000"
            )
        color = QColorDialog.getColor(seed, self, "")
        if not color.isValid():
            return
        self.set_value(color.name())
        self.value_changed.emit(color.name())

    def set_value(self, value: str) -> None:
        self._edit.setText(value)
        self._paint_swatch(value)

    def value(self) -> str:
        return self._edit.text()


class FontSettingWidget(QWidget):
    value_changed = Signal(str)

    def __init__(self, allow_auto: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from PySide6.QtGui import QFontDatabase

        self._combo = QComboBox()
        self._combo.setEditable(True)

        items: list[str] = []
        if allow_auto:
            items.append("auto")
        items.append("monospace")
        families = sorted(
            f for f in QFontDatabase.families() if QFontDatabase.isFixedPitch(f)
        )
        items.extend(f for f in families if f not in items)
        self._combo.addItems(items)
        self._combo.currentTextChanged.connect(self.value_changed.emit)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._combo)

    def set_value(self, value: str) -> None:
        self._combo.blockSignals(True)
        idx = self._combo.findText(value)
        if idx >= 0:
            self._combo.setCurrentIndex(idx)
        else:
            self._combo.setCurrentText(value)
        self._combo.blockSignals(False)

    def value(self) -> str:
        return self._combo.currentText()


class BooleanSettingWidget(QWidget):
    value_changed = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._check = QCheckBox()
        self._label = QLabel()
        self._check.toggled.connect(self._on_toggled)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._check)
        layout.addWidget(self._label)
        layout.addStretch(1)

    def _refresh_label(self, checked: bool) -> None:
        self._label.setText(_("Enabled") if checked else _("Disabled"))

    def _on_toggled(self, checked: bool) -> None:
        self._refresh_label(checked)
        self.value_changed.emit("yes" if checked else "no")

    def set_value(self, value: str) -> None:
        checked = str(value).strip().lower() in ("yes", "true", "1")
        self._check.blockSignals(True)
        self._check.setChecked(checked)
        self._refresh_label(checked)
        self._check.blockSignals(False)

    def value(self) -> str:
        return "yes" if self._check.isChecked() else "no"


class SelectSettingWidget(QWidget):
    value_changed = Signal(str)

    def __init__(self, choices: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._combo = QComboBox()
        self._combo.addItems(choices)
        self._combo.currentTextChanged.connect(self.value_changed.emit)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._combo)

    def set_value(self, value: str) -> None:
        self._combo.blockSignals(True)
        idx = self._combo.findText(value)
        self._combo.setCurrentIndex(idx if idx >= 0 else 0)
        self._combo.blockSignals(False)

    def value(self) -> str:
        return self._combo.currentText()


class TextSettingWidget(QWidget):
    value_changed = Signal(str)

    def __init__(self, placeholder: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._edit = QLineEdit()
        self._edit.setPlaceholderText(placeholder)
        self._edit.textEdited.connect(self.value_changed.emit)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._edit)

    def set_value(self, value: str) -> None:
        self._edit.setText(value)

    def value(self) -> str:
        return self._edit.text()


class NumberSettingWidget(QWidget):
    """A spin box for ``app_type`` ``"int"``/``"float"``.

    ``minimum``/``maximum`` are optional: absent, the schema says the value
    is "quelconque" (unconstrained) — a wide default range is used instead
    of disabling bounds entirely, since Qt spin boxes always need one.
    """

    value_changed = Signal(str)

    def __init__(
        self,
        is_int: bool,
        minimum: float | None,
        maximum: float | None,
        step: float | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._decimals = 0 if is_int else 2
        default_min, default_max = _UNBOUNDED_INT if is_int else _UNBOUNDED_FLOAT

        self._spin = QDoubleSpinBox()
        self._spin.setDecimals(self._decimals)
        self._spin.setRange(
            minimum if minimum is not None else default_min,
            maximum if maximum is not None else default_max,
        )
        self._spin.setSingleStep(step if step is not None else 1)
        self._spin.valueChanged.connect(self._on_changed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._spin)

    def _format(self, value: float) -> str:
        return f"{value:.{self._decimals}f}" if self._decimals else str(int(value))

    def _on_changed(self, value: float) -> None:
        self.value_changed.emit(self._format(value))

    def set_value(self, value: str) -> None:
        self._spin.blockSignals(True)
        try:
            self._spin.setValue(float(value))
        except ValueError:
            pass
        self._spin.blockSignals(False)

    def value(self) -> str:
        return self._format(self._spin.value())


class MultiLineSettingWidget(QWidget):
    """A list editor for a multi-value setting (``setting["multi"]``):
    kitty accepts one line per repetition of the directive (e.g.
    ``font_features``, ``modify_font``, ``symbol_map``, ``env``, ...). Each
    row here is the raw text of one such line, verbatim.
    """

    value_changed = Signal(list)

    def __init__(self, placeholder: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._placeholder = placeholder

        self._list = QListWidget()

        add_button = QPushButton(_("Add…"))
        add_button.clicked.connect(self._on_add)
        edit_button = QPushButton(_("Edit…"))
        edit_button.clicked.connect(self._on_edit)
        remove_button = QPushButton(_("Remove"))
        remove_button.clicked.connect(self._on_remove)

        buttons = QHBoxLayout()
        buttons.addWidget(add_button)
        buttons.addWidget(edit_button)
        buttons.addWidget(remove_button)
        buttons.addStretch(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._list)
        layout.addLayout(buttons)

    def _emit_changed(self) -> None:
        self.value_changed.emit(self.value())

    def _on_add(self) -> None:
        text, ok = QInputDialog.getText(self, _("Add line"), self._placeholder)
        if ok and text.strip():
            self._list.addItem(text.strip())
            self._emit_changed()

    def _on_edit(self) -> None:
        item = self._list.currentItem()
        if item is None:
            return
        text, ok = QInputDialog.getText(
            self, _("Edit line"), self._placeholder, text=item.text()
        )
        if ok and text.strip():
            item.setText(text.strip())
            self._emit_changed()

    def _on_remove(self) -> None:
        row = self._list.currentRow()
        if row >= 0:
            self._list.takeItem(row)
            self._emit_changed()

    def set_value(self, values: list[str]) -> None:
        self._list.blockSignals(True)
        self._list.clear()
        self._list.addItems(values)
        self._list.blockSignals(False)

    def value(self) -> list[str]:
        return [self._list.item(i).text() for i in range(self._list.count())]


def build_setting_widget(setting: dict[str, Any]) -> QWidget:
    """Instantiate the right widget class for *setting* (a schema entry)."""
    app_type = setting["app_type"]

    if app_type == "font_features":
        return MultiLineSettingWidget(
            _("One font family + feature tags per line, e.g.: Family +ss01 -calt")
        )
    if app_type == "modify_font":
        return MultiLineSettingWidget(
            _("One directive per line, e.g.: underline_position 2")
        )
    if setting.get("multi"):
        return MultiLineSettingWidget(_("One line per entry"))

    if app_type == "color":
        return ColorSettingWidget(str(setting["default"]))
    if app_type == "font":
        return FontSettingWidget(allow_auto=setting.get("allow_auto", False))
    if app_type == "bool":
        return BooleanSettingWidget()
    if app_type == "select":
        return SelectSettingWidget(setting["choices"])
    if app_type in ("int", "float"):
        return NumberSettingWidget(
            is_int=app_type == "int",
            minimum=setting.get("min"),
            maximum=setting.get("max"),
            step=setting.get("step"),
        )
    return TextSettingWidget(str(setting["default"]))
