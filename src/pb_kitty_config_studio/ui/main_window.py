"""The application's single window: a category sidebar plus a settings form."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import Any

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QStatusBar,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pb_kitty_config_studio import i18n
from pb_kitty_config_studio.config import SchemaNotCuratedError, load_schema
from pb_kitty_config_studio.core import kitty_conf
from pb_kitty_config_studio.resources import (
    cancel_icon_path,
    clear_config_icon_path,
    help_about_icon_path,
    previous_icon_path,
    quit_icon_path,
    refresh_icon_path,
    save_as_icon_path,
    save_icon_path,
)
from pb_kitty_config_studio.ui.about_dialog import AboutDialog
from pb_kitty_config_studio.ui.widgets import build_setting_widget

_log = logging.getLogger(__name__)

_KITTY_DOCS_URL = "https://sw.kovidgoyal.net/kitty"
_KITTY_OPTIONS_URL = "https://sw.kovidgoyal.net/kitty/conf"


def _has_options(group: dict[str, Any]) -> bool:
    return bool(group["options"]) or any(_has_options(sg) for sg in group["subgroups"])


def _searchable_text(key: str, setting: dict[str, Any]) -> str:
    return f"{key} {setting.get('label', '')}".lower()


class _SettingRow(QFrame):
    """One editable setting: label + key badge + status badge, input widget,
    description.
    """

    def __init__(self, key: str, setting: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("settingRow")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._setting = setting
        self._search_text = _searchable_text(key, setting)

        header = QHBoxLayout()
        # Indirected through a local var: pybabel's Python extractor is a
        # naive token scanner, not AST-aware — `_(setting["label"])` makes
        # it wrongly extract the literal "label" as a msgid. The real label
        # text is extracted from schema.json itself (see
        # config/_babel_extractor.py); `_()` here only needs to *look up*
        # the already-known string at runtime.
        label_text = setting["label"]
        label = QLabel(_(label_text))
        label.setStyleSheet("font-weight: 600;")
        badge = QLabel(key)
        badge.setStyleSheet(
            "font-family: monospace; font-size: 10px; color: #c7d2fe;"
            " background: #1e1b4b; padding: 1px 6px; border-radius: 3px;"
        )
        self._status_badge = QLabel()
        self._status_badge.setStyleSheet("font-size: 10px; padding: 1px 6px;")

        self._revert_button = QToolButton()
        self._revert_button.setAutoRaise(True)
        self._revert_button.setToolTip(_("Revert to saved value"))
        self._revert_button.setIconSize(QSize(14, 14))
        icon_path = previous_icon_path()
        if icon_path is not None:
            self._revert_button.setIcon(QIcon(str(icon_path)))
        self._revert_button.clicked.connect(self._revert_to_saved)
        self._revert_button.setVisible(False)

        self._reset_button = QToolButton()
        self._reset_button.setAutoRaise(True)
        self._reset_button.setToolTip(_("Reset to default"))
        self._reset_button.setIconSize(QSize(14, 14))
        icon_path = cancel_icon_path()
        if icon_path is not None:
            self._reset_button.setIcon(QIcon(str(icon_path)))
        self._reset_button.clicked.connect(self._reset_to_default)
        self._reset_button.setVisible(False)

        header.addWidget(label)
        header.addStretch(1)
        header.addWidget(self._revert_button)
        header.addWidget(self._reset_button)
        header.addWidget(self._status_badge)
        header.addWidget(badge)

        self.widget = build_setting_widget(setting)
        self._saved_value = self.widget.value()
        self.widget.value_changed.connect(self._update_status_badge)

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addWidget(self.widget)

        description = setting.get("description_html")
        if description:
            desc_label = QLabel(description)
            desc_label.setTextFormat(Qt.TextFormat.RichText)
            desc_label.setWordWrap(True)
            desc_label.setOpenExternalLinks(True)
            desc_label.setStyleSheet(
                "color: #4338ca; font-size: 11px; font-style: italic;"
            )
            layout.addWidget(desc_label)

    def matches_search(self, text: str) -> bool:
        return text in self._search_text

    def _update_status_badge(self) -> None:
        value = self.widget.value()
        is_default = kitty_conf.is_default_value(value, self._setting)
        self._reset_button.setVisible(not is_default)
        self._revert_button.setVisible(
            not kitty_conf.values_equal(value, self._saved_value)
        )
        if is_default:
            self._status_badge.setText(_("default"))
            self._status_badge.setStyleSheet(
                "font-size: 10px; padding: 1px 6px; color: #6b7280;"
            )
        else:
            self._status_badge.setText(_("modified"))
            self._status_badge.setStyleSheet(
                "font-size: 10px; padding: 1px 6px; color: #b45309; font-weight: 600;"
            )

    def _reset_to_default(self) -> None:
        self.set_value(kitty_conf.default_value(self._setting))

    def _revert_to_saved(self) -> None:
        self.set_value(self._saved_value)

    def set_value(self, value: str | list[str]) -> None:
        self.widget.set_value(value)
        self._update_status_badge()

    def set_saved_value(self, value: str | list[str]) -> None:
        """Record *value* as the value currently on disk, and display it."""
        self._saved_value = value
        self.set_value(value)

    def mark_saved(self) -> None:
        """Record the row's current value as the new on-disk value, after a
        successful save (the widget itself is left untouched)."""
        self._saved_value = self.widget.value()
        self._revert_button.setVisible(False)


class MainWindow(QMainWindow):
    def __init__(
        self, config_path: Path | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._config_path = config_path or kitty_conf.default_config_path()
        self._schema = load_schema()
        self._rows: dict[str, _SettingRow] = {}
        self._sidebar_categories: list[tuple[QTreeWidgetItem, dict]] = []

        self.setWindowTitle(_("PBKittyConfigStudio"))
        self.resize(1200, 800)

        self._build_ui()
        self._build_menu()
        self._load_config()

    # -- UI construction ----------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        body = QHBoxLayout()
        root.addLayout(body, 1)

        sidebar_box = QVBoxLayout()
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText(_("Search settings…"))
        self._search_edit.textChanged.connect(self._on_search_changed)
        sidebar_box.addWidget(self._search_edit)

        self._sidebar = QTreeWidget()
        self._sidebar.setHeaderHidden(True)
        self._sidebar.setFixedWidth(240)
        self._sidebar.currentItemChanged.connect(self._on_category_changed)
        sidebar_box.addWidget(self._sidebar, 1)
        body.addLayout(sidebar_box)

        self._pages = QStackedWidget()
        body.addWidget(self._pages, 1)

        for group in self._schema["groups"]:
            self._add_sidebar_node(None, group, top_level=True)
        self._sidebar.expandAll()

        if self._sidebar_categories:
            self._sidebar.setCurrentItem(self._sidebar_categories[0][0])

        footer = QHBoxLayout()
        self._count_label = QLabel()
        footer.addWidget(self._count_label)
        footer.addStretch(1)
        self._file_path_label = QLabel()
        self._file_path_label.setStyleSheet("color: #6b7280;")
        footer.addWidget(self._file_path_label)
        root.addLayout(footer)

        self.setStatusBar(QStatusBar())
        self._set_status(_("Ready"))

    def _add_sidebar_node(
        self, parent_item: QTreeWidgetItem | None, group: dict, *, top_level: bool
    ) -> None:
        """Add one sidebar tree node (and its own settings page) for *group*,
        recursing into its subgroups — each becomes its own node/page rather
        than being folded into its parent's, so a category with a large
        subgroup (e.g. "Color scheme"'s 22-row color table) doesn't turn
        into one giant scrolling page with its subgroup buried far below
        the fold."""
        if not top_level and not _has_options(group):
            return

        title_text = group["title"]
        label = (
            f"{group.get('icon', '')}  {_(title_text)}" if top_level else _(title_text)
        )
        item = QTreeWidgetItem([label])
        item.setData(0, Qt.ItemDataRole.UserRole, group)
        if parent_item is None:
            self._sidebar.addTopLevelItem(item)
        else:
            parent_item.addChild(item)

        page_index = self._pages.count()
        self._pages.addWidget(self._build_category_page(group))
        item.setData(0, Qt.ItemDataRole.UserRole + 1, page_index)
        self._sidebar_categories.append((item, group))

        for subgroup in group["subgroups"]:
            self._add_sidebar_node(item, subgroup, top_level=False)

    def _build_category_page(self, group: dict) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        content = QWidget()
        layout = QVBoxLayout(content)
        for setting in group["options"]:
            row = _SettingRow(setting["name"], setting)
            self._rows[setting["name"]] = row
            layout.addWidget(row)
        layout.addStretch(1)

        scroll.setWidget(content)
        return scroll

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu(_("&File"))

        save_action = self._add_action(
            file_menu,
            save_icon_path(),
            _("&Save"),
            QKeySequence.StandardKey.Save,
        )
        save_action.triggered.connect(self._on_save)

        save_as_action = self._add_action(
            file_menu,
            save_as_icon_path(),
            _("Save &As…"),
            QKeySequence.StandardKey.SaveAs,
        )
        save_as_action.triggered.connect(self._on_save_as)

        file_menu.addSeparator()

        reload_action = self._add_action(
            file_menu,
            refresh_icon_path(),
            _("&Reread File"),
            QKeySequence.StandardKey.Refresh,
        )
        reload_action.triggered.connect(self._load_config)

        file_menu.addSeparator()

        restore_defaults_action = self._add_action(
            file_menu,
            clear_config_icon_path(),
            _("Restore &Default Configuration…"),
        )
        restore_defaults_action.setEnabled(kitty_conf.kitty_available())
        restore_defaults_action.triggered.connect(self._on_restore_defaults)

        file_menu.addSeparator()

        quit_action = self._add_action(
            file_menu,
            quit_icon_path(),
            _("&Quit"),
            QKeySequence.StandardKey.Quit,
        )
        quit_action.triggered.connect(self.close)

        lang_menu = self.menuBar().addMenu(_("&Language"))
        self._build_language_menu(lang_menu)

        help_menu = self.menuBar().addMenu(_("&Help"))

        docs_action = help_menu.addAction(_("kitty &Documentation"))
        docs_action.triggered.connect(lambda: self._open_url(_KITTY_DOCS_URL))

        options_action = help_menu.addAction(_("kitty &Options Reference"))
        options_action.triggered.connect(lambda: self._open_url(_KITTY_OPTIONS_URL))

        help_menu.addSeparator()

        about_action = self._add_action(help_menu, help_about_icon_path(), _("&About"))
        about_action.triggered.connect(self._on_about)

    def _add_action(
        self,
        menu: QMenu,
        icon_path: Path | None,
        text: str,
        shortcut: QKeySequence.StandardKey | None = None,
    ) -> QAction:
        action = QAction(QIcon(str(icon_path)) if icon_path else QIcon(), text, self)
        if shortcut is not None:
            action.setShortcut(QKeySequence(shortcut))
        menu.addAction(action)
        return action

    def _build_language_menu(self, menu: QMenu) -> None:
        current = i18n.get_language_override()

        def make_setter(code: str):
            def _set() -> None:
                i18n.set_language_override(code)
                QMessageBox.information(
                    self,
                    _("Language changed"),
                    _(
                        "Restart PBKittyConfigStudio for the new language to take"
                        " effect."
                    ),
                )

            return _set

        group = QActionGroup(menu)
        group.setExclusive(True)

        system_action = menu.addAction(_("System default"))
        system_action.setCheckable(True)
        system_action.setChecked(current == "")
        system_action.triggered.connect(make_setter(""))
        group.addAction(system_action)

        menu.addSeparator()
        for code, name in i18n.available_languages():
            action = menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(current == code)
            action.triggered.connect(make_setter(code))
            group.addAction(action)

    # -- Search ---------------------------------------------------------------

    def _on_search_changed(self, text: str) -> None:
        needle = text.strip().lower()

        def _apply(item: QTreeWidgetItem) -> bool:
            group = item.data(0, Qt.ItemDataRole.UserRole)
            own_match = False
            for setting in group["options"]:
                row = self._rows[setting["name"]]
                visible = not needle or row.matches_search(needle)
                row.setVisible(visible)
                own_match = own_match or visible
            # A list, not a generator: every child must be visited (to
            # update its rows' visibility) regardless of an earlier match.
            child_matches = [_apply(item.child(i)) for i in range(item.childCount())]
            has_match = own_match or any(child_matches)
            item.setHidden(not has_match)
            if any(child_matches):
                item.setExpanded(True)
            return has_match

        for i in range(self._sidebar.topLevelItemCount()):
            _apply(self._sidebar.topLevelItem(i))

        current = self._sidebar.currentItem()
        if current is None or current.isHidden():
            for item, _group in self._sidebar_categories:
                if not item.isHidden():
                    self._sidebar.setCurrentItem(item)
                    break

    # -- Config I/O -----------------------------------------------------------

    def _load_config(self) -> None:
        raw = kitty_conf.read_raw(self._config_path)
        values = kitty_conf.parse_config(raw, self._schema)
        for key, row in self._rows.items():
            row.set_saved_value(values.get(key, ""))
        self._count_label.setText(
            _("{count} settings loaded").format(count=len(self._rows))
        )
        self._file_path_label.setText(str(self._config_path))
        self._set_status(_("Ready"))

    def _on_save(self) -> None:
        self._save_to(self._config_path)

    def _on_save_as(self) -> None:
        path_str, _filter = QFileDialog.getSaveFileName(
            self, _("Save As"), str(self._config_path)
        )
        if not path_str:
            return
        path = Path(path_str)
        self._save_to(path)
        self._config_path = path
        self._file_path_label.setText(str(self._config_path))

    def _save_to(self, path: Path) -> None:
        self._set_status(_("Synchronizing…"))
        try:
            settings = {
                key: self._current_value(row) for key, row in self._rows.items()
            }
            kitty_conf.backup(path)
            raw = kitty_conf.read_raw(path)
            new_text = kitty_conf.apply_settings(raw, settings, self._schema)
            kitty_conf.write_config(path, new_text)
            reloaded = kitty_conf.reload_kitty()
        except OSError as exc:
            _log.exception("Failed to save kitty.conf")
            self._set_status(_("Save failed: {error}").format(error=exc))
            QMessageBox.critical(self, _("Save failed"), str(exc))
            return

        for row in self._rows.values():
            row.mark_saved()

        self._set_status(
            _("Config saved and reloaded")
            if reloaded
            else _("Config saved (reload kitty manually)")
        )

    def _on_restore_defaults(self) -> None:
        answer = QMessageBox.warning(
            self,
            _("Restore Default Configuration"),
            _(
                "This will overwrite {path} with kitty's own pristine,"
                " fully-commented example configuration, discarding every"
                " setting currently in this file. A timestamped backup is"
                " made first, but this cannot be undone from within"
                " PBKittyConfigStudio.\n\nContinue?"
            ).format(path=self._config_path),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self._set_status(_("Generating default configuration…"))
        try:
            default_text = kitty_conf.generate_default_config()
            kitty_conf.backup(self._config_path)
            kitty_conf.write_config(self._config_path, default_text)
        except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
            _log.exception("Failed to restore default kitty.conf")
            self._set_status(_("Restore failed: {error}").format(error=exc))
            QMessageBox.critical(self, _("Restore failed"), str(exc))
            return

        self._load_config()
        self._set_status(_("Default configuration restored"))

    @staticmethod
    def _current_value(row: _SettingRow) -> str | list[str]:
        return row.widget.value()

    def _set_status(self, text: str) -> None:
        self.statusBar().showMessage(text)

    def _on_about(self) -> None:
        AboutDialog(self).exec()

    @staticmethod
    def _open_url(url: str) -> None:
        QDesktopServices.openUrl(QUrl(url))

    def _on_category_changed(
        self, current: QTreeWidgetItem | None, previous: QTreeWidgetItem | None
    ) -> None:
        if current is not None:
            self._pages.setCurrentIndex(current.data(0, Qt.ItemDataRole.UserRole + 1))


def try_load_main_window(config_path: Path | None = None) -> MainWindow:
    """Build the ``MainWindow``, turning a not-yet-curated schema into a
    clear, actionable startup error instead of a stack trace.
    """
    try:
        return MainWindow(config_path=config_path)
    except SchemaNotCuratedError as exc:
        import sys

        print(str(exc), file=sys.stderr)
        QMessageBox.critical(None, _("Schema not curated"), str(exc))
        raise SystemExit(1) from exc
