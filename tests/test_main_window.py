from __future__ import annotations

import logging

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QMessageBox, QToolBar

from pb_kitty_config_studio.config import SchemaNotCuratedError
from pb_kitty_config_studio.core.mappings import KeyMapping, MouseMapping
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
    # Many tests leave the window with unsaved changes on purpose (that's
    # what they're testing) and never call close() themselves — qtbot does,
    # at teardown. Without this, MainWindow.closeEvent()'s real
    # QMessageBox.warning() would block forever waiting for a click that
    # never comes. A test that cares about the confirmation itself
    # overrides this with its own monkeypatch.setattr(QMessageBox, ...).
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *a, **k: QMessageBox.StandardButton.Yes
    )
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


def test_window_cannot_be_resized_below_its_computed_minimum_width(window):
    # Below the minimum, a setting row's key badge (worst case: the
    # longest label+key combination) gets pushed past the visible edge of
    # the scrollable settings page instead of shrinking gracefully with it.
    # The minimum itself is computed from actual widget metrics (see
    # _apply_minimum_window_width()), not a hardcoded pixel guess.
    assert window.minimumWidth() > 0
    window.resize(100, 800)
    assert window.width() == window.minimumWidth()


def test_minimum_width_is_capped_by_a_small_screen(
    qtbot, monkeypatch, schema, tmp_path
):
    monkeypatch.setattr(mw, "load_schema", lambda: schema)
    win = mw.MainWindow(config_path=tmp_path / "kitty.conf")
    qtbot.addWidget(win)

    class _FakeScreen:
        @staticmethod
        def availableGeometry():  # noqa: N802 (Qt API)
            return QRect(0, 0, 400, 800)

    monkeypatch.setattr(win, "screen", lambda: _FakeScreen())
    win.show()

    assert win.minimumWidth() == round(400 * mw._MAX_MINIMUM_WIDTH_SCREEN_FRACTION)


def test_minimum_width_is_not_capped_when_content_fits_the_screen(
    qtbot, monkeypatch, schema, tmp_path
):
    monkeypatch.setattr(mw, "load_schema", lambda: schema)
    win = mw.MainWindow(config_path=tmp_path / "kitty.conf")
    qtbot.addWidget(win)

    class _FakeScreen:
        @staticmethod
        def availableGeometry():  # noqa: N802 (Qt API)
            return QRect(0, 0, 4000, 800)

    monkeypatch.setattr(win, "screen", lambda: _FakeScreen())
    win.show()

    assert win.minimumWidth() < round(4000 * mw._MAX_MINIMUM_WIDTH_SCREEN_FRACTION)


def test_minimum_width_computation_is_a_noop_with_no_category_pages(
    qtbot, monkeypatch, tmp_path
):
    monkeypatch.setattr(mw, "load_schema", lambda: {"groups": []})
    win = mw.MainWindow(config_path=tmp_path / "kitty.conf")
    qtbot.addWidget(win)
    calls = []
    monkeypatch.setattr(win, "setMinimumWidth", lambda w: calls.append(w))

    win._apply_minimum_window_width()

    assert calls == []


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


def test_revert_and_reset_buttons_use_the_toolbar_icon_size(window):
    row = window._rows["font_size"]
    expected = row.style().pixelMetric(mw.QStyle.PixelMetric.PM_ToolBarIconSize)
    assert row._revert_button.iconSize() == mw.QSize(expected, expected)
    assert row._reset_button.iconSize() == mw.QSize(expected, expected)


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


def test_description_label_does_not_force_the_row_wider_than_needed(qtbot):
    # QLabel.minimumSizeHint() ignores setWordWrap() and returns the
    # unwrapped single-line width — for a long <pre> block (e.g.
    # scrollback_pager's neovim example, ~900px) that forces the whole
    # scrollable page never to shrink narrower than that. The description
    # label must use an Ignored horizontal size policy so its long content
    # wraps within whatever width the row is actually given instead of
    # dictating that width.
    long_description = "<pre><code>" + "x" * 500 + "</code></pre>"
    row = mw._SettingRow(
        "scrollback_pager",
        {
            "app_type": "text",
            "label": "Scrollback Pager",
            "default": "less",
            "multi": False,
            "description_html": long_description,
        },
    )
    qtbot.addWidget(row)
    desc_label = next(
        label
        for label in row.findChildren(mw.QLabel)
        if label.text() == long_description
    )
    assert desc_label.sizePolicy().horizontalPolicy() == mw.QSizePolicy.Policy.Ignored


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


def test_restore_defaults_action_is_enabled_by_default(window):
    # No longer gated on a locally installed kitty — the default config is
    # bundled at build time (schema_builder/build_default_config.py).
    file_menu = next(
        m for m in window.menuBar().findChildren(mw.QMenu) if m.title() == "&File"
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
    assert docs_action.shortcut() == mw.QKeySequence("F1")
    assert options_action.shortcut() == mw.QKeySequence("F2")

    opened = []
    monkeypatch.setattr(
        mw.QDesktopServices, "openUrl", lambda url: opened.append(url.toString())
    )
    docs_action.trigger()
    options_action.trigger()

    assert opened == [mw._KITTY_DOCS_URL, mw._KITTY_OPTIONS_URL]


def test_on_preferences_opens_preferences_dialog(window, monkeypatch):
    opened = []
    monkeypatch.setattr(mw.PreferencesDialog, "exec", lambda self: opened.append(True))
    window._on_preferences()
    assert opened == [True]


def test_file_menu_has_preferences_action(window):
    file_menu = next(
        m for m in window.menuBar().findChildren(mw.QMenu) if m.title() == "&File"
    )
    action = next(a for a in file_menu.actions() if "Preferences" in a.text())
    assert action.isEnabled()
    assert action.shortcut() == mw.QKeySequence("Ctrl+,")


# -- toolbars ---------------------------------------------------------------


def _toolbar(window, object_name: str) -> QToolBar:
    return next(
        tb for tb in window.findChildren(QToolBar) if tb.objectName() == object_name
    )


def test_file_toolbar_has_the_requested_actions_in_order(window):
    toolbar = _toolbar(window, "fileToolBar")
    items = [
        None if a.isSeparator() else a.text().replace("&", "")
        for a in toolbar.actions()
    ]
    assert items == [
        "Quit",
        None,
        "Save",
        "Save As…",
        None,
        "Reread File",
        "Restore Default Configuration…",
        None,
        "Preferences…",
    ]


def test_help_toolbar_has_the_requested_actions_in_order(window):
    toolbar = _toolbar(window, "helpToolBar")
    assert [a.text().replace("&", "") for a in toolbar.actions()] == [
        "kitty Documentation",
        "kitty Options Reference",
    ]


def test_toolbar_actions_are_the_same_objects_as_the_menu_actions(window):
    file_menu = next(
        m for m in window.menuBar().findChildren(mw.QMenu) if m.title() == "&File"
    )
    save_menu_action = next(
        a for a in file_menu.actions() if "Save" == a.text().replace("&", "")
    )
    save_toolbar_action = next(
        a
        for a in _toolbar(window, "fileToolBar").actions()
        if not a.isSeparator() and a.text().replace("&", "") == "Save"
    )
    assert save_menu_action is save_toolbar_action


# -- unsaved-changes confirmation on quit -----------------------------------


def test_has_unsaved_changes_is_false_right_after_loading(window):
    assert not window._has_unsaved_changes()


def test_has_unsaved_changes_true_after_editing_a_setting(window):
    window._rows["font_size"].set_value("20.0")
    assert window._has_unsaved_changes()


def test_has_unsaved_changes_false_again_after_save(window, monkeypatch):
    window._rows["font_size"].set_value("20.0")
    monkeypatch.setattr(mw.kitty_conf, "reload_kitty", lambda: True)
    window._on_save()
    assert not window._has_unsaved_changes()


def test_has_unsaved_changes_true_after_editing_a_mapping(window, monkeypatch):
    monkeypatch.setattr(
        mw.KeyMappingDialog,
        "get_mapping",
        staticmethod(lambda *a, **k: KeyMapping(key="a", action_line="new_tab")),
    )
    window._key_mapping_page._on_add()
    assert window._has_unsaved_changes()


def test_close_warns_when_there_are_unsaved_changes(window, monkeypatch):
    window._rows["font_size"].set_value("20.0")
    calls = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda *a, **k: (calls.append(True), QMessageBox.StandardButton.Yes)[1],
    )
    window.close()
    assert calls == [True]
    assert not window.isVisible()


def test_close_is_silent_when_nothing_changed(window, monkeypatch):
    called = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: called.append(True))
    window.close()
    assert called == []
    assert not window.isVisible()


def test_close_cancelled_keeps_window_open_and_skips_geometry_save(window, monkeypatch):
    window._rows["font_size"].set_value("20.0")
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *a, **k: QMessageBox.StandardButton.No
    )
    saved = []
    monkeypatch.setattr(
        mw.app_settings,
        "save_window_geometry",
        lambda key, geometry: saved.append(key),
    )
    window.close()
    assert window.isVisible()
    assert saved == []


# -- window geometry persistence -------------------------------------------


def test_close_saves_main_window_geometry(window, monkeypatch):
    saved = {}
    monkeypatch.setattr(
        mw.app_settings,
        "save_window_geometry",
        lambda key, geometry: saved.setdefault(key, geometry),
    )
    window.close()
    assert saved == {"main": window.geometry()}


def test_init_restores_main_window_geometry(qtbot, monkeypatch, schema, tmp_path):
    monkeypatch.setattr(mw, "load_schema", lambda: schema)
    geometry = QRect(12, 34, 900, 700)
    monkeypatch.setattr(
        mw.app_settings,
        "load_window_geometry",
        lambda key: geometry if key == "main" else None,
    )
    win = mw.MainWindow(config_path=tmp_path / "kitty.conf")
    qtbot.addWidget(win)
    assert win.geometry() == geometry


# -- try_load_main_window ------------------------------------------------


def test_try_load_main_window_returns_window_on_success(
    qtbot, monkeypatch, schema, tmp_path
):
    monkeypatch.setattr(mw, "load_schema", lambda: schema)
    win = mw.try_load_main_window(config_path=tmp_path / "kitty.conf")
    qtbot.addWidget(win)
    assert isinstance(win, mw.MainWindow)


def test_try_load_main_window_exits_on_uncurated_schema(monkeypatch, caplog):
    def _raise():
        raise SchemaNotCuratedError(["group > option"])

    monkeypatch.setattr(mw, "load_schema", _raise)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: None)

    with caplog.at_level(logging.INFO), pytest.raises(SystemExit) as excinfo:
        mw.try_load_main_window()

    assert excinfo.value.code == 1
    assert "group > option" in caplog.text


# -- Mappings tab ---------------------------------------------------------


def test_load_config_populates_key_and_mouse_mapping_pages(
    qtbot, monkeypatch, schema, tmp_path
):
    conf = tmp_path / "kitty.conf"
    conf.write_text(
        "map ctrl+shift+t new_tab\nmouse_map left click ungrabbed mouse_click_url\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(mw, "load_schema", lambda: schema)
    win = mw.MainWindow(config_path=conf)
    qtbot.addWidget(win)
    assert win._key_mapping_page.mappings() == [
        KeyMapping(key="ctrl+shift+t", action_line="new_tab")
    ]
    assert win._mouse_mapping_page.mappings() == [
        MouseMapping(
            button="left",
            event="click",
            modes="ungrabbed",
            action_line="mouse_click_url",
        )
    ]


def test_mapping_list_page_edit_and_remove_disabled_when_list_is_empty(window):
    assert not window._key_mapping_page._edit_button.isEnabled()
    assert not window._key_mapping_page._remove_button.isEnabled()


def test_mapping_list_page_edit_and_remove_disabled_without_a_selection(window):
    window._key_mapping_page.set_mappings([KeyMapping(key="ctrl+a", action_line="one")])
    assert not window._key_mapping_page._edit_button.isEnabled()
    assert not window._key_mapping_page._remove_button.isEnabled()


def test_mapping_list_page_edit_and_remove_enabled_once_selected(window):
    window._key_mapping_page.set_mappings([KeyMapping(key="ctrl+a", action_line="one")])
    window._key_mapping_page._list.setCurrentRow(0)
    assert window._key_mapping_page._edit_button.isEnabled()
    assert window._key_mapping_page._remove_button.isEnabled()


def test_mapping_list_page_add_selects_and_enables_edit_and_remove(window, monkeypatch):
    monkeypatch.setattr(
        mw.KeyMappingDialog,
        "get_mapping",
        staticmethod(
            lambda parent, existing=None: KeyMapping(
                key="ctrl+a", action_line="new_tab"
            )
        ),
    )
    window._key_mapping_page._on_add()
    assert window._key_mapping_page._edit_button.isEnabled()
    assert window._key_mapping_page._remove_button.isEnabled()


def test_mapping_list_page_remove_disables_buttons_once_list_is_empty_again(window):
    window._key_mapping_page.set_mappings([KeyMapping(key="ctrl+a", action_line="one")])
    window._key_mapping_page._list.setCurrentRow(0)
    window._key_mapping_page._on_remove()
    assert not window._key_mapping_page._edit_button.isEnabled()
    assert not window._key_mapping_page._remove_button.isEnabled()


def test_mapping_list_page_add_appends_from_dialog(window, monkeypatch):
    monkeypatch.setattr(
        mw.KeyMappingDialog,
        "get_mapping",
        staticmethod(
            lambda parent, existing=None: KeyMapping(
                key="ctrl+a", action_line="new_tab"
            )
        ),
    )
    window._key_mapping_page._on_add()
    assert window._key_mapping_page.mappings() == [
        KeyMapping(key="ctrl+a", action_line="new_tab")
    ]


def test_mapping_list_page_edit_replaces_selected_item(window, monkeypatch):
    window._key_mapping_page.set_mappings([KeyMapping(key="ctrl+a", action_line="old")])
    window._key_mapping_page._list.setCurrentRow(0)
    monkeypatch.setattr(
        mw.KeyMappingDialog,
        "get_mapping",
        staticmethod(
            lambda parent, existing=None: KeyMapping(key="ctrl+a", action_line="new")
        ),
    )
    window._key_mapping_page._on_edit()
    assert window._key_mapping_page.mappings() == [
        KeyMapping(key="ctrl+a", action_line="new")
    ]


def test_mapping_list_page_edit_does_nothing_without_a_selection(window, monkeypatch):
    calls = []
    monkeypatch.setattr(
        mw.KeyMappingDialog,
        "get_mapping",
        staticmethod(lambda parent, existing=None: calls.append(1)),
    )
    window._key_mapping_page._on_edit()
    assert calls == []


def test_mapping_list_page_remove_deletes_selected_item(window):
    window._key_mapping_page.set_mappings([KeyMapping(key="ctrl+a", action_line="one")])
    window._key_mapping_page._list.setCurrentRow(0)
    window._key_mapping_page._on_remove()
    assert window._key_mapping_page.mappings() == []


def test_save_writes_key_and_mouse_mapping_lines(window, monkeypatch):
    monkeypatch.setattr(mw.kitty_conf, "reload_kitty", lambda: True)
    window._key_mapping_page.set_mappings(
        [KeyMapping(key="ctrl+shift+t", action_line="new_tab")]
    )
    window._mouse_mapping_page.set_mappings(
        [
            MouseMapping(
                button="left",
                event="click",
                modes="ungrabbed",
                action_line="mouse_click_url",
            )
        ]
    )
    window._on_save()
    saved = window._config_path.read_text(encoding="utf-8")
    assert "map ctrl+shift+t new_tab" in saved
    assert "mouse_map left click ungrabbed mouse_click_url" in saved


# -- Default bindings reference window -------------------------------------


def test_default_bindings_button_is_enabled_by_default(window):
    # No longer gated on a locally installed kitty — the default config is
    # bundled at build time (schema_builder/build_default_config.py).
    assert window._key_mapping_page._defaults_button.isEnabled()
    assert window._mouse_mapping_page._defaults_button.isEnabled()


def test_show_default_bindings_creates_window_and_selects_matching_tab(
    window, monkeypatch
):
    monkeypatch.setattr(
        mw.mappings,
        "default_bindings_sections",
        lambda directive: ((directive, f"<p>{directive}</p>"),),
    )
    monkeypatch.setattr(
        mw.actions, "actions_reference_sections", lambda: (("actions", "<p>a</p>"),)
    )
    window._show_default_bindings("map")
    assert window._defaults_window is not None


def test_default_bindings_window_has_no_qt_parent(window, monkeypatch):
    # A Window-modal Add/Edit mapping dialog (see mapping_dialogs.py) blocks
    # its parent window's whole owned sub-tree, not just that one window —
    # parenting this window to MainWindow would put it right back in the
    # blocked set it's meant to stay out of (see mapping_dialogs.py).
    monkeypatch.setattr(
        mw.mappings,
        "default_bindings_sections",
        lambda directive: ((directive, f"<p>{directive}</p>"),),
    )
    monkeypatch.setattr(
        mw.actions, "actions_reference_sections", lambda: (("actions", "<p>a</p>"),)
    )
    window._show_default_bindings("map")
    assert window._defaults_window.parent() is None


def test_close_also_closes_the_default_bindings_window(window, monkeypatch):
    monkeypatch.setattr(
        mw.mappings,
        "default_bindings_sections",
        lambda directive: ((directive, f"<p>{directive}</p>"),),
    )
    monkeypatch.setattr(
        mw.actions, "actions_reference_sections", lambda: (("actions", "<p>a</p>"),)
    )
    window._show_default_bindings("map")
    defaults_window = window._defaults_window
    window.close()
    assert not defaults_window.isVisible()
    assert window._defaults_window._tabs.currentIndex() == 0


def test_show_default_bindings_reuses_the_same_window_for_the_other_directive(
    window, monkeypatch
):
    monkeypatch.setattr(
        mw.mappings,
        "default_bindings_sections",
        lambda directive: ((directive, f"<p>{directive}</p>"),),
    )
    monkeypatch.setattr(
        mw.actions, "actions_reference_sections", lambda: (("actions", "<p>a</p>"),)
    )
    window._show_default_bindings("map")
    first = window._defaults_window
    window._show_default_bindings("mouse_map")
    assert window._defaults_window is first
    assert window._defaults_window._tabs.currentIndex() == 1


def test_default_bindings_window_has_actions_and_key_names_tabs(window, monkeypatch):
    monkeypatch.setattr(
        mw.mappings,
        "default_bindings_sections",
        lambda directive: ((directive, f"<p>{directive}</p>"),),
    )
    monkeypatch.setattr(
        mw.actions, "actions_reference_sections", lambda: (("actions", "<p>a</p>"),)
    )
    window._show_default_bindings("map")
    tabs = window._defaults_window._tabs
    assert tabs.count() == 4
    assert [tabs.tabText(i) for i in range(4)] == [
        "Keyboard Shortcuts",
        "Mouse",
        "Actions",
        "Key Names",
    ]
    assert tabs.widget(2).toHtml().find("actions") != -1
    assert "Modifiers" in tabs.widget(3).toPlainText()


def test_show_default_bindings_reports_fetch_failure_and_creates_no_window(
    window, monkeypatch
):
    def _raise(directive):
        raise FileNotFoundError("kitty executable not found on PATH")

    monkeypatch.setattr(mw.mappings, "default_bindings_sections", _raise)
    monkeypatch.setattr(mw.QMessageBox, "critical", lambda *a, **k: None)

    window._show_default_bindings("map")
    assert window._defaults_window is None


def test_default_bindings_button_click_opens_the_window(window, monkeypatch):
    monkeypatch.setattr(
        mw.mappings,
        "default_bindings_sections",
        lambda directive: ((directive, f"<p>{directive}</p>"),),
    )
    monkeypatch.setattr(
        mw.actions, "actions_reference_sections", lambda: (("actions", "<p>a</p>"),)
    )
    # Force-enabled regardless of whether this machine actually has kitty on
    # PATH — only the click-wiring is under test here, not the enabled gate
    # (covered separately above).
    window._key_mapping_page._defaults_button.setEnabled(True)
    window._key_mapping_page._defaults_button.click()
    assert window._defaults_window is not None


def test_default_bindings_window_restores_saved_geometry(window, monkeypatch):
    monkeypatch.setattr(
        mw.mappings,
        "default_bindings_sections",
        lambda directive: ((directive, f"<p>{directive}</p>"),),
    )
    monkeypatch.setattr(
        mw.actions, "actions_reference_sections", lambda: (("actions", "<p>a</p>"),)
    )
    geometry = QRect(5, 6, 500, 400)
    monkeypatch.setattr(
        mw.app_settings,
        "load_window_geometry",
        lambda key: geometry if key == "help" else None,
    )
    window._show_default_bindings("map")
    assert window._defaults_window.geometry() == geometry


def test_default_bindings_window_close_saves_geometry(window, monkeypatch):
    monkeypatch.setattr(
        mw.mappings,
        "default_bindings_sections",
        lambda directive: ((directive, f"<p>{directive}</p>"),),
    )
    monkeypatch.setattr(
        mw.actions, "actions_reference_sections", lambda: (("actions", "<p>a</p>"),)
    )
    window._show_default_bindings("map")
    saved = {}
    monkeypatch.setattr(
        mw.app_settings,
        "save_window_geometry",
        lambda key, geometry: saved.setdefault(key, geometry),
    )
    defaults_window = window._defaults_window
    defaults_window.close()
    assert saved == {"help": defaults_window.geometry()}


# -- Default bindings window search ----------------------------------------


def _open_defaults_window_with_text(window, monkeypatch, html: str):
    sections = (("Section", html),)
    monkeypatch.setattr(
        mw.mappings, "default_bindings_sections", lambda directive: sections
    )
    monkeypatch.setattr(mw.actions, "actions_reference_sections", lambda: sections)
    window._show_default_bindings("map")
    return window._defaults_window


def test_search_bar_buttons_use_the_toolbar_icon_size(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world</p>"
    )
    expected = defaults_window.style().pixelMetric(
        mw.QStyle.PixelMetric.PM_ToolBarIconSize
    )
    size = mw.QSize(expected, expected)
    assert defaults_window._search_button.iconSize() == size
    assert defaults_window._previous_button.iconSize() == size
    assert defaults_window._next_button.iconSize() == size
    assert defaults_window._expand_all_button.iconSize() == size
    assert defaults_window._collapse_all_button.iconSize() == size


def test_expand_and_collapse_all_buttons_use_their_icons(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world</p>"
    )
    assert not defaults_window._expand_all_button.icon().isNull()
    assert not defaults_window._collapse_all_button.icon().isNull()
    assert defaults_window._expand_all_button.toolTip() == "Expand All"
    assert defaults_window._collapse_all_button.toolTip() == "Collapse All"


def test_find_next_selects_the_match(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world</p>"
    )
    defaults_window._search_edit.setText("world")
    defaults_window._find_next()
    browser = defaults_window._tabs.currentWidget()
    assert browser.textCursor().selectedText() == "world"


def test_find_next_wraps_around_to_the_first_match(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world, hello again</p>"
    )
    defaults_window._search_edit.setText("hello")
    defaults_window._find_next()
    browser = defaults_window._tabs.currentWidget()
    first_match = browser.textCursor().selectionStart()

    defaults_window._find_next()
    second_match = browser.textCursor().selectionStart()
    assert second_match > first_match

    defaults_window._find_next()  # wraps: back to the first occurrence
    assert browser.textCursor().selectionStart() == first_match


def test_find_previous_wraps_around_to_the_last_match(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world, hello again</p>"
    )
    defaults_window._search_edit.setText("hello")
    # Nothing selected yet: searching backward from the very start has
    # nothing before it, so it must wrap straight to the last occurrence.
    defaults_window._find_previous()
    browser = defaults_window._tabs.currentWidget()
    assert browser.textCursor().selectedText() == "hello"
    assert browser.textCursor().selectionStart() > 0


def test_find_shows_not_found_style_and_dialog_for_absent_text(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world</p>"
    )
    informed = []
    monkeypatch.setattr(
        mw.QMessageBox, "information", lambda *a, **k: informed.append(True)
    )
    defaults_window._search_edit.setText("notthere")
    defaults_window._find_next()
    assert defaults_window._search_edit.styleSheet() == mw._SEARCH_NOT_FOUND_STYLE
    assert informed == [True]


def test_find_not_found_disables_previous_and_next_buttons(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world</p>"
    )
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a, **k: None)
    defaults_window._search_edit.setText("hello")
    defaults_window._find_next()
    assert defaults_window._previous_button.isEnabled()
    assert defaults_window._next_button.isEnabled()

    defaults_window._search_edit.setText("notthere")
    defaults_window._find_next()
    assert not defaults_window._previous_button.isEnabled()
    assert not defaults_window._next_button.isEnabled()


def test_find_clears_not_found_style_once_the_query_changes(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world</p>"
    )
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a, **k: None)
    defaults_window._search_edit.setText("notthere")
    defaults_window._find_next()
    assert defaults_window._search_edit.styleSheet() == mw._SEARCH_NOT_FOUND_STYLE

    defaults_window._search_edit.setText("hello")
    assert defaults_window._search_edit.styleSheet() == ""


def test_previous_and_next_buttons_start_disabled(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world</p>"
    )
    assert not defaults_window._previous_button.isEnabled()
    assert not defaults_window._next_button.isEnabled()


def test_typing_a_new_query_disables_previous_and_next_buttons_again(
    window, monkeypatch
):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world</p>"
    )
    defaults_window._search_edit.setText("hello")
    defaults_window._find_next()
    assert defaults_window._previous_button.isEnabled()

    defaults_window._search_edit.setText("hello ")
    assert not defaults_window._previous_button.isEnabled()
    assert not defaults_window._next_button.isEnabled()


def test_find_next_does_nothing_with_an_empty_query(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world</p>"
    )
    browser = defaults_window._tabs.currentWidget()
    defaults_window._find_next()
    assert browser.textCursor().selectedText() == ""


def test_search_button_and_return_pressed_trigger_find_next(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world</p>"
    )
    browser = defaults_window._tabs.currentWidget()

    defaults_window._search_edit.setText("world")
    defaults_window._search_button.click()
    assert browser.textCursor().selectedText() == "world"

    browser.setTextCursor(mw.QTextCursor(browser.document()))
    defaults_window._search_edit.returnPressed.emit()
    assert browser.textCursor().selectedText() == "world"


def test_previous_and_next_buttons_trigger_find(window, monkeypatch):
    defaults_window = _open_defaults_window_with_text(
        window, monkeypatch, "<p>hello world, hello again</p>"
    )
    browser = defaults_window._tabs.currentWidget()

    defaults_window._search_edit.setText("hello")
    # The Next/Previous buttons start disabled (nothing to navigate to
    # until a search finds something) — the search button performs that
    # first search.
    defaults_window._search_button.click()
    first_match = browser.textCursor().selectionStart()

    defaults_window._next_button.click()
    assert browser.textCursor().selectionStart() > first_match

    defaults_window._previous_button.click()
    assert browser.textCursor().selectionStart() == first_match


# -- Default bindings window collapsible sections ----------------------------

_TWO_SECTIONS = (
    ("Clipboard", "<p>copy_to_clipboard body</p>"),
    ("Scrolling", "<p>scroll_line_up body</p>"),
)


def _sections_browser(qtbot, sections=_TWO_SECTIONS):
    browser = mw._CollapsibleSectionsBrowser(sections)
    qtbot.addWidget(browser)
    return browser


def test_sections_start_collapsed_showing_only_their_titles(qtbot):
    browser = _sections_browser(qtbot)
    text = browser.toPlainText()
    assert "Clipboard" in text and "Scrolling" in text
    assert "copy_to_clipboard" not in text
    assert "scroll_line_up" not in text
    assert not browser.is_expanded(0)


def test_clicking_a_section_heading_toggles_only_that_section(qtbot):
    browser = _sections_browser(qtbot)
    browser.anchorClicked.emit(mw.QUrl("section:1"))
    assert browser.is_expanded(1)
    assert "scroll_line_up" in browser.toPlainText()
    assert "copy_to_clipboard" not in browser.toPlainText()

    browser.anchorClicked.emit(mw.QUrl("section:1"))
    assert not browser.is_expanded(1)
    assert "scroll_line_up" not in browser.toPlainText()


def test_heading_marker_reflects_the_section_state(qtbot):
    browser = _sections_browser(qtbot)
    assert "▸ Clipboard" in browser.toPlainText()
    browser.toggle_section(0)
    assert "▾ Clipboard" in browser.toPlainText()


def test_toggling_a_section_keeps_the_scroll_position(qtbot):
    sections = tuple(
        (f"Section {i}", "<p>" + "line<br>" * 40 + "</p>") for i in range(30)
    )
    browser = _sections_browser(qtbot, sections)
    browser.resize(400, 300)
    browser.show()
    browser.expand_all()
    browser.verticalScrollBar().setValue(500)
    browser.toggle_section(29)  # far below the viewport
    assert browser.verticalScrollBar().value() == 500


def test_a_non_section_link_opens_externally(qtbot, monkeypatch):
    opened = []
    monkeypatch.setattr(mw.QDesktopServices, "openUrl", opened.append)
    browser = _sections_browser(qtbot)
    url = mw.QUrl("https://example.org")
    browser.anchorClicked.emit(url)
    assert opened == [url]
    assert not browser.is_expanded(0) and not browser.is_expanded(1)


def test_expand_all_and_collapse_all(qtbot):
    browser = _sections_browser(qtbot)
    browser.expand_all()
    assert browser.is_expanded(0) and browser.is_expanded(1)
    browser.collapse_all()
    assert not browser.is_expanded(0) and not browser.is_expanded(1)


def test_expand_matching_expands_only_sections_containing_the_text(qtbot):
    browser = _sections_browser(qtbot)
    browser.expand_matching("SCROLL_LINE")  # case-insensitive, like find()
    assert browser.is_expanded(1)
    assert not browser.is_expanded(0)


def test_expand_matching_leaves_the_cursor_alone_when_nothing_new_expands(qtbot):
    browser = _sections_browser(qtbot)
    browser.toggle_section(1)
    assert browser.find("scroll_line_up")
    selection = browser.textCursor().selectionStart()
    browser.expand_matching("scroll_line_up")
    assert browser.textCursor().selectionStart() == selection


def test_window_expand_and_collapse_all_buttons_act_on_the_current_tab(
    window, monkeypatch
):
    monkeypatch.setattr(
        mw.mappings, "default_bindings_sections", lambda directive: _TWO_SECTIONS
    )
    monkeypatch.setattr(mw.actions, "actions_reference_sections", lambda: _TWO_SECTIONS)
    window._show_default_bindings("map")
    defaults_window = window._defaults_window
    current = defaults_window._current_browser()
    other = defaults_window._tabs.widget(1)

    defaults_window._expand_all_button.click()
    assert current.is_expanded(0) and current.is_expanded(1)
    assert not other.is_expanded(0)

    defaults_window._collapse_all_button.click()
    assert not current.is_expanded(0) and not current.is_expanded(1)


def test_search_expands_the_collapsed_section_holding_the_match(window, monkeypatch):
    monkeypatch.setattr(
        mw.mappings, "default_bindings_sections", lambda directive: _TWO_SECTIONS
    )
    monkeypatch.setattr(mw.actions, "actions_reference_sections", lambda: _TWO_SECTIONS)
    window._show_default_bindings("map")
    defaults_window = window._defaults_window
    defaults_window._search_edit.setText("scroll_line_up")
    defaults_window._find_next()
    browser = defaults_window._current_browser()
    assert browser.textCursor().selectedText() == "scroll_line_up"
    assert browser.is_expanded(1)
    assert not browser.is_expanded(0)


def test_sections_browser_styles_tables_with_alternating_rows(qtbot):
    table = (
        "<table class='grid'><tr><th>H</th></tr>"
        "<tr class='odd'><td>first</td></tr>"
        "<tr class='even'><td>second</td></tr></table>"
    )
    browser = _sections_browser(qtbot, (("Table", table),))
    browser.expand_all()
    style_sheet = browser.document().defaultStyleSheet()
    assert "tr.odd td { background-color: #ffffff; }" in style_sheet
    assert "tr.even td { background-color: #ececec; }" in style_sheet

    def cell_background(text):
        cursor = browser.document().find(text)
        cell = cursor.currentTable().cellAt(cursor)
        return cell.format().background().color().name()

    assert cell_background("first") == "#ffffff"
    assert cell_background("second") == "#ececec"
