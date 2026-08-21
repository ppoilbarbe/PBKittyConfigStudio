from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu, QMessageBox

from pb_kitty_config_studio.config import SchemaNotCuratedError
from pb_kitty_config_studio.ui import main_window as mw


def _make_schema():
    return {
        "groups": [
            {
                "name": "fonts",
                "title": "Fonts",
                "icon": "F",
                "description_html": "",
                "options": [
                    {
                        "name": "font_size",
                        "app_type": "float",
                        "label": "Font Size",
                        "default": "11.0",
                        "multi": False,
                        "description_html": "Point size of the font.",
                    }
                ],
                "subgroups": [
                    {
                        "name": "fonts.sub",
                        "title": "Font extras",
                        "icon": "",
                        "description_html": "",
                        "options": [
                            {
                                "name": "bold_font",
                                "app_type": "text",
                                "label": "Bold Font",
                                "default": "auto",
                                "multi": False,
                                "description_html": "",
                            }
                        ],
                        "subgroups": [],
                    },
                    {
                        "name": "fonts.empty_sub",
                        "title": "Unused subgroup",
                        "icon": "",
                        "description_html": "",
                        "options": [],
                        "subgroups": [],
                    },
                ],
            },
            {
                "name": "empty",
                "title": "Empty",
                "icon": "",
                "description_html": "",
                "options": [],
                "subgroups": [],
            },
        ]
    }


@pytest.fixture
def schema():
    return _make_schema()


@pytest.fixture
def window(qtbot, monkeypatch, schema, tmp_path):
    monkeypatch.setattr(mw, "load_schema", lambda: schema)
    win = mw.MainWindow(config_path=tmp_path / "kitty.conf")
    qtbot.addWidget(win)
    # isVisible() on a row/button reflects the whole ancestor chain, not just
    # its own setVisible() calls — the window itself must be shown too.
    win.show()
    return win


def _category_item(window, name: str):
    """Look up a sidebar tree item by its schema group ``name`` — positional
    indices aren't stable now that subgroups add child nodes."""
    return next(item for item, g in window._sidebar_categories if g["name"] == name)


# -- module-level helpers --------------------------------------------------


def test_has_options_true_for_direct_options():
    assert mw._has_options({"options": [{"name": "x"}], "subgroups": []})


def test_has_options_true_for_nested_subgroup_options():
    group = {
        "options": [],
        "subgroups": [{"options": [{"name": "x"}], "subgroups": []}],
    }
    assert mw._has_options(group)


def test_has_options_false_when_empty():
    assert not mw._has_options({"options": [], "subgroups": []})


def test_searchable_text_includes_key_and_lowercased_label():
    text = mw._searchable_text("font_size", {"label": "Font Size"})
    assert "font_size" in text
    assert "font size" in text


# -- window construction -----------------------------------------------------


def test_window_builds_a_sidebar_entry_per_category(window):
    labels = [
        window._sidebar.topLevelItem(i).text(0)
        for i in range(window._sidebar.topLevelItemCount())
    ]
    assert any("Fonts" in label for label in labels)
    assert any("Empty" in label for label in labels)


def test_window_creates_a_row_per_setting_including_subgroups(window):
    assert set(window._rows) == {"font_size", "bold_font"}


def test_non_empty_subgroup_becomes_a_child_node_with_its_own_page(window):
    fonts_item = _category_item(window, "fonts")
    assert fonts_item.childCount() == 1
    sub_item = fonts_item.child(0)
    assert sub_item.text(0) == "Font extras"

    # Its own page holds only its own setting — not folded into the
    # parent's, which is exactly what keeps a big subgroup from turning the
    # parent category into one giant scrolling page.
    window._sidebar.setCurrentItem(sub_item)
    assert window._rows["bold_font"].isVisible()
    assert not window._rows["font_size"].isVisible()


def test_empty_subgroup_gets_no_tree_node(window):
    fonts_item = _category_item(window, "fonts")
    child_titles = [fonts_item.child(i).text(0) for i in range(fonts_item.childCount())]
    assert "Unused subgroup" not in child_titles


def test_category_without_subgroups_has_no_child_nodes(window):
    assert _category_item(window, "empty").childCount() == 0


def test_on_category_changed_switches_page(window):
    sub_item = _category_item(window, "fonts.sub")
    expected_index = sub_item.data(0, Qt.ItemDataRole.UserRole + 1)

    window._on_category_changed(sub_item, None)
    assert window._pages.currentIndex() == expected_index

    window._on_category_changed(None, sub_item)
    assert window._pages.currentIndex() == expected_index  # unchanged for None


# -- search ---------------------------------------------------------------


def test_search_hides_non_matching_rows_and_categories(window):
    window._search_edit.setText("font_size")
    assert window._rows["font_size"].isVisible()
    assert window._rows["bold_font"].isHidden()
    assert _category_item(window, "fonts.sub").isHidden()
    assert _category_item(window, "empty").isHidden()


def test_search_moves_selection_away_from_a_category_hidden_by_the_search(window):
    window._sidebar.setCurrentItem(_category_item(window, "empty"))
    window._search_edit.setText("font_size")
    assert window._sidebar.currentItem() is _category_item(window, "fonts")


def test_search_clearing_shows_everything_again(window):
    window._search_edit.setText("font_size")
    window._search_edit.setText("")
    assert window._rows["font_size"].isVisible()
    assert not window._rows["bold_font"].isHidden()


# -- config loading ---------------------------------------------------------


def test_load_config_populates_rows_from_file(qtbot, monkeypatch, schema, tmp_path):
    conf = tmp_path / "kitty.conf"
    conf.write_text("font_size 16.0\n", encoding="utf-8")
    monkeypatch.setattr(mw, "load_schema", lambda: schema)
    win = mw.MainWindow(config_path=conf)
    qtbot.addWidget(win)
    # NumberSettingWidget always formats a float with 2 decimals.
    assert win._rows["font_size"].widget.value() == "16.00"
    assert win._rows["bold_font"].widget.value() == "auto"


def test_reread_file_action_reloads_current_values(window):
    window._config_path.write_text("font_size 99.0\n", encoding="utf-8")
    window._load_config()
    assert window._rows["font_size"].widget.value() == "99.00"


# -- setting rows: reset / status badge --------------------------------------


def test_reset_button_restores_default_value(window):
    row = window._rows["font_size"]
    row.set_value("20.0")
    assert row._reset_button.isVisible()
    row._reset_to_default()
    assert row.widget.value() == "11.00"
    assert not row._reset_button.isVisible()


def test_revert_button_restores_saved_value(window):
    row = window._rows["font_size"]
    assert not row._revert_button.isVisible()
    row.set_value("20.0")
    assert row._revert_button.isVisible()
    row._revert_to_saved()
    assert row.widget.value() == "11.00"
    assert not row._revert_button.isVisible()


def test_status_badge_reflects_default_vs_modified(window):
    row = window._rows["font_size"]
    row.set_value("11.0")
    assert row._status_badge.text() == "default"
    row.set_value("12.0")
    assert row._status_badge.text() == "modified"


def test_row_matches_search_on_key_or_label():
    row = mw._SettingRow(
        "font_size",
        {
            "app_type": "text",
            "label": "Font Size",
            "default": "",
            "multi": False,
        },
    )
    assert row.matches_search("font_size")
    assert row.matches_search("font size")
    assert not row.matches_search("shell")


# -- saving -------------------------------------------------------------------


def test_save_writes_config_and_reports_reload(window, monkeypatch):
    monkeypatch.setattr(mw.kitty_conf, "reload_kitty", lambda: True)
    window._rows["font_size"].set_value("18.0")
    window._on_save()
    saved = window._config_path.read_text(encoding="utf-8")
    assert "font_size 18.00" in saved
    assert window.statusBar().currentMessage() == "Config saved and reloaded"


def test_save_reports_when_reload_was_not_possible(window, monkeypatch):
    monkeypatch.setattr(mw.kitty_conf, "reload_kitty", lambda: False)
    window._on_save()
    assert window.statusBar().currentMessage() == "Config saved (reload kitty manually)"


def test_save_reports_failure_on_os_error(window, monkeypatch):
    def _raise(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(mw.kitty_conf, "write_config", _raise)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: None)
    window._on_save()
    assert "Save failed" in window.statusBar().currentMessage()


def test_save_as_updates_config_path_and_writes_file(window, monkeypatch, tmp_path):
    new_path = tmp_path / "other.conf"
    monkeypatch.setattr(
        mw.QFileDialog,
        "getSaveFileName",
        staticmethod(lambda *a, **k: (str(new_path), "")),
    )
    monkeypatch.setattr(mw.kitty_conf, "reload_kitty", lambda: False)
    window._on_save_as()
    assert window._config_path == new_path
    assert new_path.is_file()
    assert window._file_path_label.text() == str(new_path)


def test_save_marks_current_values_as_the_new_saved_value(window, monkeypatch):
    monkeypatch.setattr(mw.kitty_conf, "reload_kitty", lambda: True)
    row = window._rows["font_size"]
    row.set_value("20.0")
    assert row._revert_button.isVisible()
    window._on_save()
    assert not row._revert_button.isVisible()
    row.set_value("30.0")
    row._revert_to_saved()
    assert row.widget.value() == "20.00"


def test_save_as_cancelled_leaves_config_path_unchanged(window, monkeypatch):
    original = window._config_path
    monkeypatch.setattr(
        mw.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: ("", ""))
    )
    window._on_save_as()
    assert window._config_path == original


# -- restore defaults ------------------------------------------------------


def test_restore_defaults_action_disabled_when_kitty_unavailable(
    qtbot, monkeypatch, schema, tmp_path
):
    monkeypatch.setattr(mw, "load_schema", lambda: schema)
    monkeypatch.setattr(mw.kitty_conf, "kitty_available", lambda: False)
    win = mw.MainWindow(config_path=tmp_path / "kitty.conf")
    qtbot.addWidget(win)
    file_menu = next(
        m for m in win.menuBar().findChildren(mw.QMenu) if m.title() == "&File"
    )
    action = next(a for a in file_menu.actions() if "Default Configuration" in a.text())
    assert not action.isEnabled()


def test_restore_defaults_action_enabled_when_kitty_available(
    qtbot, monkeypatch, schema, tmp_path
):
    monkeypatch.setattr(mw, "load_schema", lambda: schema)
    monkeypatch.setattr(mw.kitty_conf, "kitty_available", lambda: True)
    win = mw.MainWindow(config_path=tmp_path / "kitty.conf")
    qtbot.addWidget(win)
    file_menu = next(
        m for m in win.menuBar().findChildren(mw.QMenu) if m.title() == "&File"
    )
    action = next(a for a in file_menu.actions() if "Default Configuration" in a.text())
    assert action.isEnabled()


def test_restore_defaults_cancelled_when_user_declines(window, monkeypatch):
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *a, **k: QMessageBox.StandardButton.No
    )
    called = []
    monkeypatch.setattr(
        mw.kitty_conf, "generate_default_config", lambda: called.append(True)
    )
    window._on_restore_defaults()
    assert called == []


def test_restore_defaults_writes_generated_config_and_reloads_form(window, monkeypatch):
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
    monkeypatch.setattr(
        mw.kitty_conf,
        "generate_default_config",
        lambda: "# generated by kitty\nfont_size 20.0\n",
    )
    window._on_restore_defaults()
    assert (
        window._config_path.read_text(encoding="utf-8")
        == "# generated by kitty\nfont_size 20.0\n"
    )
    assert window._rows["font_size"].widget.value() == "20.00"
    assert window.statusBar().currentMessage() == "Default configuration restored"


def test_restore_defaults_reports_failure(window, monkeypatch):
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *a, **k: QMessageBox.StandardButton.Yes
    )

    def _raise():
        raise FileNotFoundError("kitty executable not found on PATH")

    monkeypatch.setattr(mw.kitty_conf, "generate_default_config", _raise)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: None)
    window._on_restore_defaults()
    assert "Restore failed" in window.statusBar().currentMessage()


# -- menu actions ---------------------------------------------------------


def test_on_about_opens_about_dialog(window, monkeypatch):
    opened = []
    monkeypatch.setattr(mw.AboutDialog, "exec", lambda self: opened.append(True))
    window._on_about()
    assert opened == [True]


def test_open_url_delegates_to_qdesktopservices(monkeypatch):
    opened = []
    monkeypatch.setattr(
        mw.QDesktopServices, "openUrl", lambda url: opened.append(url.toString())
    )
    mw.MainWindow._open_url("https://example.invalid")
    assert opened == ["https://example.invalid"]


def test_help_menu_has_kitty_documentation_and_options_links(window, monkeypatch):
    help_menu = next(
        m for m in window.menuBar().findChildren(mw.QMenu) if m.title() == "&Help"
    )
    docs_action = next(a for a in help_menu.actions() if "Documentation" in a.text())
    options_action = next(
        a for a in help_menu.actions() if "Options Reference" in a.text()
    )

    opened = []
    monkeypatch.setattr(
        mw.QDesktopServices, "openUrl", lambda url: opened.append(url.toString())
    )
    docs_action.trigger()
    options_action.trigger()

    assert opened == [mw._KITTY_DOCS_URL, mw._KITTY_OPTIONS_URL]


def test_build_language_menu_marks_current_override(window, monkeypatch):
    monkeypatch.setattr(mw.i18n, "get_language_override", lambda: "fr")
    monkeypatch.setattr(
        mw.i18n,
        "available_languages",
        lambda: [("en", "English"), ("fr", "Français")],
    )
    menu = QMenu()
    window._build_language_menu(menu)
    checked = {a.text(): a.isChecked() for a in menu.actions() if a.isCheckable()}
    assert checked == {
        "System default": False,
        "English": False,
        "Français": True,
    }


def test_language_menu_action_persists_override(window, monkeypatch):
    calls = []
    monkeypatch.setattr(mw.i18n, "get_language_override", lambda: "")
    monkeypatch.setattr(mw.i18n, "available_languages", lambda: [("fr", "Français")])
    monkeypatch.setattr(
        mw.i18n, "set_language_override", lambda code: calls.append(code)
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)

    menu = QMenu()
    window._build_language_menu(menu)
    next(a for a in menu.actions() if a.text() == "Français").trigger()

    assert calls == ["fr"]


# -- try_load_main_window ------------------------------------------------


def test_try_load_main_window_returns_window_on_success(
    qtbot, monkeypatch, schema, tmp_path
):
    monkeypatch.setattr(mw, "load_schema", lambda: schema)
    win = mw.try_load_main_window(config_path=tmp_path / "kitty.conf")
    qtbot.addWidget(win)
    assert isinstance(win, mw.MainWindow)


def test_try_load_main_window_exits_on_uncurated_schema(monkeypatch, capsys):
    def _raise():
        raise SchemaNotCuratedError(["group > option"])

    monkeypatch.setattr(mw, "load_schema", _raise)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: None)

    with pytest.raises(SystemExit) as excinfo:
        mw.try_load_main_window()

    assert excinfo.value.code == 1
    assert "group > option" in capsys.readouterr().err
