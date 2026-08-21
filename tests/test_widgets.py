from __future__ import annotations

import pytest
from PySide6.QtGui import QColor

from pb_kitty_config_studio.ui import widgets

# -- ColorSettingWidget -------------------------------------------------------


def test_color_widget_round_trips_value(qtbot):
    w = widgets.ColorSettingWidget("#101010")
    qtbot.addWidget(w)
    assert w.value() == "#101010"
    w.set_value("#ffffff")
    assert w.value() == "#ffffff"


def test_color_widget_emits_on_text_edit(qtbot):
    w = widgets.ColorSettingWidget("#101010")
    qtbot.addWidget(w)
    received = []
    w.value_changed.connect(received.append)
    w._edit.textEdited.emit("#abcdef")
    assert received == ["#abcdef"]


def test_color_widget_pick_color_updates_value_and_emits(qtbot, monkeypatch):
    w = widgets.ColorSettingWidget("#101010")
    qtbot.addWidget(w)
    monkeypatch.setattr(
        widgets.QColorDialog,
        "getColor",
        staticmethod(lambda *a, **k: QColor("#00ff00")),
    )
    received = []
    w.value_changed.connect(received.append)
    w._pick_color()
    assert w.value() == "#00ff00"
    assert received == ["#00ff00"]


def test_color_widget_pick_color_seeds_black_when_field_and_default_are_invalid(
    qtbot, monkeypatch
):
    w = widgets.ColorSettingWidget("not-a-color")
    qtbot.addWidget(w)
    w.set_value("also-not-a-color")
    captured = {}

    def _fake_get_color(seed, parent, title):
        captured["seed"] = QColor(seed)
        return QColor()  # cancelled

    monkeypatch.setattr(widgets.QColorDialog, "getColor", staticmethod(_fake_get_color))
    w._pick_color()
    assert captured["seed"] == QColor("#000000")


def test_color_widget_pick_color_cancelled_leaves_value_unchanged(qtbot, monkeypatch):
    w = widgets.ColorSettingWidget("#101010")
    qtbot.addWidget(w)
    monkeypatch.setattr(
        widgets.QColorDialog, "getColor", staticmethod(lambda *a, **k: QColor())
    )
    w._pick_color()
    assert w.value() == "#101010"


# -- FontSettingWidget ---------------------------------------------------------


def test_font_widget_allow_auto_adds_auto_as_first_option(qtbot):
    w = widgets.FontSettingWidget(allow_auto=True)
    qtbot.addWidget(w)
    assert w._combo.itemText(0) == "auto"


def test_font_widget_without_allow_auto_omits_auto_option(qtbot):
    w = widgets.FontSettingWidget(allow_auto=False)
    qtbot.addWidget(w)
    items = [w._combo.itemText(i) for i in range(w._combo.count())]
    assert "auto" not in items


def test_font_widget_set_value_for_known_family(qtbot):
    w = widgets.FontSettingWidget(allow_auto=False)
    qtbot.addWidget(w)
    w.set_value("monospace")
    assert w.value() == "monospace"


def test_font_widget_set_value_for_unlisted_family(qtbot):
    w = widgets.FontSettingWidget(allow_auto=False)
    qtbot.addWidget(w)
    w.set_value("Some Unlisted Font")
    assert w.value() == "Some Unlisted Font"


def test_font_widget_emits_on_selection_change(qtbot):
    w = widgets.FontSettingWidget(allow_auto=True)
    qtbot.addWidget(w)
    received = []
    w.value_changed.connect(received.append)
    w._combo.setCurrentIndex(1)
    assert received == [w._combo.itemText(1)]


# -- BooleanSettingWidget -------------------------------------------------------


def test_boolean_widget_set_value_recognises_truthy_strings(qtbot):
    w = widgets.BooleanSettingWidget()
    qtbot.addWidget(w)
    for truthy in ("yes", "true", "1", "YES", "True"):
        w.set_value(truthy)
        assert w.value() == "yes"


def test_boolean_widget_set_value_recognises_falsy_strings(qtbot):
    w = widgets.BooleanSettingWidget()
    qtbot.addWidget(w)
    for falsy in ("no", "false", "0", ""):
        w.set_value(falsy)
        assert w.value() == "no"


def test_boolean_widget_toggle_updates_label_and_emits(qtbot):
    w = widgets.BooleanSettingWidget()
    qtbot.addWidget(w)
    received = []
    w.value_changed.connect(received.append)

    w._check.setChecked(True)
    assert received == ["yes"]
    assert w._label.text() == "Enabled"

    w._check.setChecked(False)
    assert received == ["yes", "no"]
    assert w._label.text() == "Disabled"


# -- SelectSettingWidget --------------------------------------------------------


def test_select_widget_set_value_selects_matching_choice(qtbot):
    w = widgets.SelectSettingWidget(["a", "b", "c"])
    qtbot.addWidget(w)
    w.set_value("b")
    assert w.value() == "b"


def test_select_widget_set_value_falls_back_to_first_choice(qtbot):
    w = widgets.SelectSettingWidget(["a", "b", "c"])
    qtbot.addWidget(w)
    w.set_value("not-a-choice")
    assert w.value() == "a"


def test_select_widget_emits_on_change(qtbot):
    w = widgets.SelectSettingWidget(["a", "b"])
    qtbot.addWidget(w)
    received = []
    w.value_changed.connect(received.append)
    w._combo.setCurrentIndex(1)
    assert received == ["b"]


# -- TextSettingWidget ----------------------------------------------------------


def test_text_widget_round_trip_and_emit(qtbot):
    w = widgets.TextSettingWidget("placeholder")
    qtbot.addWidget(w)
    w.set_value("hello")
    assert w.value() == "hello"
    received = []
    w.value_changed.connect(received.append)
    w._edit.textEdited.emit("world")
    assert received == ["world"]


# -- NumberSettingWidget --------------------------------------------------------


def test_number_widget_formats_int_without_decimals(qtbot):
    w = widgets.NumberSettingWidget(is_int=True, minimum=0, maximum=10, step=1)
    qtbot.addWidget(w)
    w.set_value("5")
    assert w.value() == "5"


def test_number_widget_formats_float_with_two_decimals(qtbot):
    w = widgets.NumberSettingWidget(is_int=False, minimum=None, maximum=None, step=0.5)
    qtbot.addWidget(w)
    w.set_value("1.5")
    assert w.value() == "1.50"


def test_number_widget_ignores_unparseable_set_value(qtbot):
    w = widgets.NumberSettingWidget(is_int=True, minimum=0, maximum=10, step=1)
    qtbot.addWidget(w)
    w.set_value("5")
    w.set_value("not-a-number")
    assert w.value() == "5"


def test_number_widget_emits_formatted_value_on_change(qtbot):
    w = widgets.NumberSettingWidget(is_int=False, minimum=0, maximum=10, step=0.5)
    qtbot.addWidget(w)
    received = []
    w.value_changed.connect(received.append)
    w._spin.setValue(3.0)
    assert received == ["3.00"]


# -- MultiLineSettingWidget -----------------------------------------------------


def test_multiline_widget_set_value_and_value_roundtrip(qtbot):
    w = widgets.MultiLineSettingWidget("placeholder")
    qtbot.addWidget(w)
    w.set_value(["a", "b"])
    assert w.value() == ["a", "b"]


def test_multiline_widget_add_appends_and_emits(qtbot, monkeypatch):
    w = widgets.MultiLineSettingWidget("placeholder")
    qtbot.addWidget(w)
    monkeypatch.setattr(
        widgets.QInputDialog,
        "getText",
        staticmethod(lambda *a, **k: ("new line", True)),
    )
    received = []
    w.value_changed.connect(received.append)
    w._on_add()
    assert w.value() == ["new line"]
    assert received == [["new line"]]


def test_multiline_widget_add_cancelled_does_nothing(qtbot, monkeypatch):
    w = widgets.MultiLineSettingWidget("placeholder")
    qtbot.addWidget(w)
    monkeypatch.setattr(
        widgets.QInputDialog,
        "getText",
        staticmethod(lambda *a, **k: ("ignored", False)),
    )
    w._on_add()
    assert w.value() == []


def test_multiline_widget_add_blank_text_is_ignored(qtbot, monkeypatch):
    w = widgets.MultiLineSettingWidget("placeholder")
    qtbot.addWidget(w)
    monkeypatch.setattr(
        widgets.QInputDialog, "getText", staticmethod(lambda *a, **k: ("   ", True))
    )
    w._on_add()
    assert w.value() == []


def test_multiline_widget_edit_updates_selected_row(qtbot, monkeypatch):
    w = widgets.MultiLineSettingWidget("placeholder")
    qtbot.addWidget(w)
    w.set_value(["a", "b"])
    w._list.setCurrentRow(0)
    monkeypatch.setattr(
        widgets.QInputDialog, "getText", staticmethod(lambda *a, **k: ("edited", True))
    )
    w._on_edit()
    assert w.value() == ["edited", "b"]


def test_multiline_widget_edit_without_selection_does_nothing(qtbot):
    w = widgets.MultiLineSettingWidget("placeholder")
    qtbot.addWidget(w)
    w._on_edit()
    assert w.value() == []


def test_multiline_widget_remove_deletes_selected_row(qtbot):
    w = widgets.MultiLineSettingWidget("placeholder")
    qtbot.addWidget(w)
    w.set_value(["a", "b"])
    w._list.setCurrentRow(0)
    w._on_remove()
    assert w.value() == ["b"]


def test_multiline_widget_remove_without_selection_does_nothing(qtbot):
    w = widgets.MultiLineSettingWidget("placeholder")
    qtbot.addWidget(w)
    w._on_remove()
    assert w.value() == []


# -- build_setting_widget dispatcher --------------------------------------------


@pytest.mark.parametrize(
    ("setting", "expected_type"),
    [
        ({"app_type": "font_features"}, widgets.MultiLineSettingWidget),
        ({"app_type": "modify_font"}, widgets.MultiLineSettingWidget),
        (
            {"app_type": "text", "multi": True, "default": ""},
            widgets.MultiLineSettingWidget,
        ),
        ({"app_type": "color", "default": "#000000"}, widgets.ColorSettingWidget),
        ({"app_type": "font", "allow_auto": True}, widgets.FontSettingWidget),
        ({"app_type": "bool"}, widgets.BooleanSettingWidget),
        ({"app_type": "select", "choices": ["a", "b"]}, widgets.SelectSettingWidget),
        ({"app_type": "int"}, widgets.NumberSettingWidget),
        ({"app_type": "float"}, widgets.NumberSettingWidget),
        ({"app_type": "text", "default": ""}, widgets.TextSettingWidget),
    ],
)
def test_build_setting_widget_dispatches_by_app_type(qtbot, setting, expected_type):
    widget = widgets.build_setting_widget(setting)
    qtbot.addWidget(widget)
    assert isinstance(widget, expected_type)
