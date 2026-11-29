"""The application's single window: a category sidebar plus a settings form."""

from __future__ import annotations

import html
import logging
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QDesktopServices,
    QIcon,
    QKeySequence,
    QPalette,
    QShowEvent,
    QTextCursor,
    QTextDocument,
    QTextDocumentFragment,
)
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QStatusBar,
    QStyle,
    QTabWidget,
    QTextBrowser,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pb_kitty_config_studio import app_settings
from pb_kitty_config_studio.config import SchemaNotCuratedError, load_schema
from pb_kitty_config_studio.core import actions, key_names, kitty_conf, mappings
from pb_kitty_config_studio.resources import (
    cancel_icon_path,
    clear_config_icon_path,
    collapse_all_icon_path,
    expand_all_icon_path,
    help_about_icon_path,
    help_documentation_icon_path,
    help_options_icon_path,
    next_icon_path,
    preferences_icon_path,
    previous_icon_path,
    quit_icon_path,
    refresh_icon_path,
    save_as_icon_path,
    save_icon_path,
    search_icon_path,
)
from pb_kitty_config_studio.ui.about_dialog import AboutDialog
from pb_kitty_config_studio.ui.mapping_dialogs import (
    KeyMappingDialog,
    MouseMappingDialog,
)
from pb_kitty_config_studio.ui.preferences_dialog import PreferencesDialog
from pb_kitty_config_studio.ui.widgets import build_setting_widget

_log = logging.getLogger(__name__)

_KITTY_DOCS_URL = "https://sw.kovidgoyal.net/kitty"
_KITTY_OPTIONS_URL = "https://sw.kovidgoyal.net/kitty/conf"

# Keys the two top-level windows' geometry is saved/restored under (see
# app_settings.save_window_geometry()/load_window_geometry()).
_MAIN_WINDOW_GEOMETRY_KEY = "main"
_HELP_WINDOW_GEOMETRY_KEY = "help"

# Ceiling for the computed minimum window width (see
# MainWindow._apply_minimum_window_width()), as a fraction of the screen's
# available width — a translation whose labels run unusually long shouldn't
# be able to demand a minimum wider than the screen itself.
_MAX_MINIMUM_WIDTH_SCREEN_FRACTION = 0.75

# Matches mapping_dialogs.py's _INVALID_FIELD_STYLE — same "something's
# wrong with this field" visual language across the app.
_SEARCH_NOT_FOUND_STYLE = "border: 1px solid #b45309;"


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

        # Matches the toolbar icons' size (also theme/OS-driven) rather than
        # QToolButton's own default (QStyle.PixelMetric.PM_ButtonIconSize,
        # generally smaller) — these buttons sit right next to a settings
        # row's text and need to stay easy to hit.
        toolbar_icon_size = self.style().pixelMetric(
            QStyle.PixelMetric.PM_ToolBarIconSize
        )

        self._revert_button = QToolButton()
        self._revert_button.setAutoRaise(True)
        self._revert_button.setToolTip(_("Revert to saved value"))
        self._revert_button.setIconSize(QSize(toolbar_icon_size, toolbar_icon_size))
        icon_path = previous_icon_path()
        if icon_path is not None:
            self._revert_button.setIcon(QIcon(str(icon_path)))
        self._revert_button.clicked.connect(self._revert_to_saved)
        self._revert_button.setVisible(False)

        self._reset_button = QToolButton()
        self._reset_button.setAutoRaise(True)
        self._reset_button.setToolTip(_("Reset to default"))
        self._reset_button.setIconSize(QSize(toolbar_icon_size, toolbar_icon_size))
        icon_path = cancel_icon_path()
        if icon_path is not None:
            self._reset_button.setIcon(QIcon(str(icon_path)))
        self._reset_button.clicked.connect(self._reset_to_default)
        self._reset_button.setVisible(False)

        header.addWidget(label, 0, Qt.AlignmentFlag.AlignVCenter)
        header.addStretch(1)
        header.addWidget(self._revert_button)
        header.addWidget(self._reset_button)
        header.addWidget(self._status_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        header.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)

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
            # A QLabel's minimumSizeHint() is its unwrapped single-line
            # width, ignoring setWordWrap() entirely — for descriptions
            # containing a long <pre> block (e.g. scrollback_pager's neovim
            # example) that's ~900px, forcing the whole scrollable page (and
            # every other row in it) to never shrink narrower than that
            # (setMinimumWidth(0) doesn't help: Qt's layout only honors an
            # explicit minimum size when it's *larger* than the size hint,
            # never smaller). An Ignored horizontal size policy makes Qt
            # drop the hint from the minimum-size computation entirely, so
            # the label just wraps within whatever width the row ends up
            # getting instead of dictating it.
            desc_label.setSizePolicy(
                QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
            )
            desc_label.setOpenExternalLinks(True)
            desc_label.setStyleSheet(
                "color: #4338ca; font-size: 11px; font-style: italic;"
            )
            layout.addWidget(desc_label)

    def matches_search(self, text: str) -> bool:
        return text in self._search_text

    def is_modified(self) -> bool:
        """Whether the widget's current value differs from what's on disk."""
        return not kitty_conf.values_equal(self.widget.value(), self._saved_value)

    def _update_status_badge(self) -> None:
        value = self.widget.value()
        is_default = kitty_conf.is_default_value(value, self._setting)
        self._reset_button.setVisible(not is_default)
        self._revert_button.setVisible(self.is_modified())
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


class _MappingListPage(QWidget):
    """One Mappings-tab sub-page: a list of parsed mapping dataclasses (each
    item carries its dataclass via ``Qt.ItemDataRole.UserRole``) plus
    Add…/Edit…/Remove buttons opening *dialog_cls* — the same
    add/edit/remove shape as ``widgets.MultiLineSettingWidget``, but backed
    by a structured dataclass and a specialized dialog instead of raw text
    and ``QInputDialog``.
    """

    def __init__(
        self,
        dialog_cls,
        summary: Any,
        directive: str,
        on_show_defaults: Callable[[str], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._dialog_cls = dialog_cls
        self._summary = summary
        self._directive = directive
        self._saved_mappings: list = []

        self._list = QListWidget()
        self._list.itemDoubleClicked.connect(lambda _item: self._on_edit())
        self._list.currentItemChanged.connect(
            lambda *_args: self._update_button_states()
        )

        add_button = QPushButton(_("Add…"))
        add_button.clicked.connect(self._on_add)
        self._edit_button = QPushButton(_("Edit…"))
        self._edit_button.clicked.connect(self._on_edit)
        self._remove_button = QPushButton(_("Remove"))
        self._remove_button.clicked.connect(self._on_remove)

        self._defaults_button = QPushButton(_("Default Bindings…"))
        self._defaults_button.clicked.connect(lambda: on_show_defaults(self._directive))

        buttons = QHBoxLayout()
        buttons.addWidget(add_button)
        buttons.addWidget(self._edit_button)
        buttons.addWidget(self._remove_button)
        buttons.addStretch(1)
        buttons.addWidget(self._defaults_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self._list, 1)
        layout.addLayout(buttons)

        self._update_button_states()

    def _update_button_states(self) -> None:
        has_selection = self._list.currentItem() is not None
        self._edit_button.setEnabled(has_selection)
        self._remove_button.setEnabled(has_selection)

    def set_mappings(self, items: list) -> None:
        """Populate the list from *items* — the state just read from disk,
        so it also becomes the new "saved" baseline (see ``is_modified()``).
        """
        self._list.clear()
        for item in items:
            self._add_item(item)
        self._update_button_states()
        self._saved_mappings = list(items)

    def mappings(self) -> list:
        return [
            self._list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self._list.count())
        ]

    def mark_saved(self) -> None:
        """Record the page's current mappings as the new on-disk state,
        after a successful save (the list itself is left untouched)."""
        self._saved_mappings = self.mappings()

    def is_modified(self) -> bool:
        return self.mappings() != self._saved_mappings

    def _add_item(self, mapping: Any) -> QListWidgetItem:
        list_item = QListWidgetItem(self._summary(mapping))
        list_item.setData(Qt.ItemDataRole.UserRole, mapping)
        self._list.addItem(list_item)
        return list_item

    def _on_add(self) -> None:
        mapping = self._dialog_cls.get_mapping(self)
        if mapping is not None:
            item = self._add_item(mapping)
            self._list.setCurrentItem(item)

    def _on_edit(self) -> None:
        item = self._list.currentItem()
        if item is None:
            return
        existing = item.data(Qt.ItemDataRole.UserRole)
        mapping = self._dialog_cls.get_mapping(self, existing)
        if mapping is not None:
            item.setData(Qt.ItemDataRole.UserRole, mapping)
            item.setText(self._summary(mapping))

    def _on_remove(self) -> None:
        row = self._list.currentRow()
        if row >= 0:
            self._list.takeItem(row)
        self._update_button_states()


def _key_mapping_summary(mapping: mappings.KeyMapping) -> str:
    action = mapping.action_line or _("(unbind)")
    return f"{mapping.key}  →  {action}"


def _mouse_mapping_summary(mapping: mappings.MouseMapping) -> str:
    action = mapping.action_line or _("(no action)")
    return f"{mapping.button} {mapping.event} {mapping.modes}  →  {action}"


# Scheme of the links _CollapsibleSectionsBrowser puts on its section
# headings ("section:<index>") to toggle them, as opposed to a real link
# inside a section's own content.
_SECTION_URL_SCHEME = "section"


# Style sheet of _CollapsibleSectionsBrowser's documents: the look of the
# tables its sections may contain (class names from core.key_names) — grid
# lines around every cell, header row in a darker gray, odd data rows white
# and even ones light gray. Qt's rich-text CSS is only a subset of CSS 2.1:
# - no :nth-child(), so the content marks rows "odd"/"even" itself (a
#   tr:nth-child() rule isn't rejected either: Qt drops the pseudo-class
#   and applies the rule to every row);
# - backgrounds go on the cells, not the row: a <tr> background hides the
#   horizontal grid lines.
# Fixed colors rather than the palette's, so the text color is forced too:
# with a dark theme's light text, a white row would be unreadable.
_SECTIONS_STYLE_SHEET = f"""
table.{key_names.TABLE_CLASS} {{ border-collapse: collapse; }}
table.{key_names.TABLE_CLASS} th, table.{key_names.TABLE_CLASS} td {{
    border: 1px solid #a0a0a0;
    padding: 4px;
    color: #000000;
    text-align: left;
}}
table.{key_names.TABLE_CLASS} th {{ background-color: #d4d4d4; }}
table.{key_names.TABLE_CLASS} tr.odd td {{ background-color: #ffffff; }}
table.{key_names.TABLE_CLASS} tr.even td {{ background-color: #ececec; }}
"""


class _CollapsibleSectionsBrowser(QTextBrowser):
    """Read-only HTML reference split into sections, each one collapsible
    by clicking its heading — collapsed by default, so the whole list of
    sections fits at a glance.

    Qt's rich-text engine has no ``<details>``/``<summary>``: the document
    is simply re-rendered with only the expanded sections' bodies whenever
    one is toggled. Collapsed sections' text isn't in the document at all,
    so searching it relies on ``expand_matching()`` first.
    """

    def __init__(
        self, sections: tuple[tuple[str, str], ...], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        # Handle every click ourselves: left to QTextBrowser, a click on a
        # heading's "section:N" link would try to navigate to it.
        self.setOpenLinks(False)
        self.anchorClicked.connect(self._on_anchor_clicked)
        self._sections = sections
        # Lower-cased like QTextDocument.find()'s default (case-insensitive)
        # matching, so expand_matching() agrees with what find() will find.
        self._search_texts = [
            f"{title}\n{QTextDocumentFragment.fromHtml(body).toPlainText()}".lower()
            for title, body in sections
        ]
        self._expanded: set[int] = set()
        self.document().setDefaultStyleSheet(_SECTIONS_STYLE_SHEET)
        self._render()

    def is_expanded(self, index: int) -> bool:
        return index in self._expanded

    def toggle_section(self, index: int) -> None:
        self._expanded ^= {index}
        # Only the clicked section's own body changes, below its heading:
        # keeping the scroll position keeps that heading where it was.
        self._render(keep_scroll=True)

    def expand_all(self) -> None:
        self._expanded = set(range(len(self._sections)))
        self._render()

    def collapse_all(self) -> None:
        self._expanded = set()
        self._render()

    def expand_matching(self, text: str) -> None:
        """Expand every collapsed section containing *text*, so find() can
        reach it. Re-renders (moving the cursor back to the start) only if
        that actually expands something."""
        needle = text.lower()
        matching = {i for i, t in enumerate(self._search_texts) if needle in t}
        if not matching <= self._expanded:
            self._expanded |= matching
            self._render()

    def _render(self, *, keep_scroll: bool = False) -> None:
        scroll = self.verticalScrollBar().value()
        # A link's default blue/underline would make every heading look
        # like a hyperlink rather than a heading.
        color = self.palette().color(QPalette.ColorRole.Text).name()
        parts: list[str] = []
        for index, (title, body) in enumerate(self._sections):
            expanded = index in self._expanded
            marker = "▾" if expanded else "▸"
            parts.append(
                f'<h2><a href="{_SECTION_URL_SCHEME}:{index}"'
                f' style="color: {color}; text-decoration: none">'
                f"{marker} {html.escape(title)}</a></h2>"
            )
            if expanded:
                parts.append(body)
        self.setHtml("\n".join(parts))
        if keep_scroll:
            self.verticalScrollBar().setValue(scroll)

    def _on_anchor_clicked(self, url: QUrl) -> None:
        if url.scheme() == _SECTION_URL_SCHEME:
            self.toggle_section(int(url.path()))
        else:
            QDesktopServices.openUrl(url)


class _DefaultBindingsWindow(QWidget):
    """Non-modal, singleton reference window: kitty's compiled-in default
    ``map``/``mouse_map`` bindings (real, copy-pasteable examples — see
    ``mappings.default_bindings_sections()``) plus a full action reference
    (see ``core.actions.actions_reference_sections()``) and the names kitty
    accepts for keys and modifiers (see ``core.key_names``), each one a
    ``_CollapsibleSectionsBrowser`` — the first two tabs use the
    same labels as the Mappings tab's own sub-tabs so the two stay
    recognizable as showing the same two categories.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle(_("kitty Default Bindings"))
        self.resize(760, 640)
        geometry = app_settings.load_window_geometry(_HELP_WINDOW_GEOMETRY_KEY)
        if geometry is not None:
            self.setGeometry(geometry)

        self._tabs = QTabWidget()
        self._tabs.addTab(self._build_browser("map"), _("Keyboard Shortcuts"))
        self._tabs.addTab(self._build_browser("mouse_map"), _("Mouse"))
        self._tabs.addTab(self._build_actions_browser(), _("Actions"))
        self._tabs.addTab(
            _CollapsibleSectionsBrowser(key_names.key_names_sections()),
            _("Key Names"),
        )

        layout = QVBoxLayout(self)
        layout.addLayout(self._build_search_bar())
        layout.addWidget(self._tabs)

    def _build_search_bar(self) -> QHBoxLayout:
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText(_("Search…"))
        self._search_edit.textChanged.connect(self._on_search_text_changed)
        self._search_edit.returnPressed.connect(self._find_next)

        # Matches MainWindow's setting-row revert/reset buttons: size from
        # the style/theme's own toolbar icon metric rather than whatever a
        # bare QToolButton defaults to.
        icon_size = self.style().pixelMetric(QStyle.PixelMetric.PM_ToolBarIconSize)

        self._search_button = self._search_bar_button(
            search_icon_path(), _("Search"), icon_size, self._find_next
        )
        self._previous_button = self._search_bar_button(
            previous_icon_path(), _("Previous match"), icon_size, self._find_previous
        )
        self._next_button = self._search_bar_button(
            next_icon_path(), _("Next match"), icon_size, self._find_next
        )
        # Nothing to navigate to until a search actually finds a match.
        self._previous_button.setEnabled(False)
        self._next_button.setEnabled(False)

        self._expand_all_button = self._search_bar_button(
            expand_all_icon_path(),
            _("Expand All"),
            icon_size,
            lambda: self._current_browser().expand_all(),
        )
        self._collapse_all_button = self._search_bar_button(
            collapse_all_icon_path(),
            _("Collapse All"),
            icon_size,
            lambda: self._current_browser().collapse_all(),
        )

        bar = QHBoxLayout()
        bar.addWidget(self._search_edit, 1)
        bar.addWidget(self._search_button)
        bar.addWidget(self._previous_button)
        bar.addWidget(self._next_button)
        bar.addWidget(self._expand_all_button)
        bar.addWidget(self._collapse_all_button)
        return bar

    def _current_browser(self) -> _CollapsibleSectionsBrowser:
        return self._tabs.currentWidget()

    @staticmethod
    def _search_bar_button(
        icon_path: Path | None,
        tooltip: str,
        icon_size: int,
        slot: Callable[[], None],
    ) -> QToolButton:
        button = QToolButton()
        button.setAutoRaise(True)
        button.setToolTip(tooltip)
        button.setIconSize(QSize(icon_size, icon_size))
        if icon_path is not None:
            button.setIcon(QIcon(str(icon_path)))
        button.clicked.connect(slot)
        return button

    def _on_search_text_changed(self) -> None:
        self._search_edit.setStyleSheet("")
        self._previous_button.setEnabled(False)
        self._next_button.setEnabled(False)

    def _find_next(self) -> None:
        self._find(backward=False)

    def _find_previous(self) -> None:
        self._find(backward=True)

    def _find(self, *, backward: bool) -> None:
        """Select the next/previous occurrence of the search text in the
        currently visible tab's browser, wrapping circularly to the start
        (or, searching backward, the end) if none is found from the
        current cursor position onward. Collapsed sections containing the
        text are expanded first, so a match is never hidden in one. If the
        text isn't in the document at all, reports it and leaves nothing
        to navigate to."""
        text = self._search_edit.text()
        if not text:
            return
        browser = self._current_browser()
        browser.expand_matching(text)
        flags = (
            QTextDocument.FindFlag.FindBackward
            if backward
            else QTextDocument.FindFlag(0)
        )
        found = browser.find(text, flags)
        if not found:
            cursor = browser.textCursor()
            cursor.movePosition(
                QTextCursor.MoveOperation.End
                if backward
                else QTextCursor.MoveOperation.Start
            )
            browser.setTextCursor(cursor)
            found = browser.find(text, flags)

        self._previous_button.setEnabled(found)
        self._next_button.setEnabled(found)
        if found:
            self._search_edit.setStyleSheet("")
        else:
            self._search_edit.setStyleSheet(_SEARCH_NOT_FOUND_STYLE)
            QMessageBox.information(
                self,
                _("Not Found"),
                _('No match found for "{text}".').format(text=text),
            )

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 (Qt override)
        app_settings.save_window_geometry(_HELP_WINDOW_GEOMETRY_KEY, self.geometry())
        _log.debug("Saved help window geometry: %s", self.geometry())
        super().closeEvent(event)

    @staticmethod
    def _build_browser(directive: str) -> _CollapsibleSectionsBrowser:
        return _CollapsibleSectionsBrowser(
            mappings.default_bindings_sections(directive)
        )

    @staticmethod
    def _build_actions_browser() -> _CollapsibleSectionsBrowser:
        return _CollapsibleSectionsBrowser(actions.actions_reference_sections())

    def show_directive(self, directive: str) -> None:
        self._tabs.setCurrentIndex(0 if directive == "map" else 1)


class MainWindow(QMainWindow):
    def __init__(
        self, config_path: Path | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._config_path = config_path or kitty_conf.default_config_path()
        self._schema = load_schema()
        self._rows: dict[str, _SettingRow] = {}
        self._sidebar_categories: list[tuple[QTreeWidgetItem, dict]] = []
        self._defaults_window: _DefaultBindingsWindow | None = None
        self._minimum_width_applied = False

        self.setWindowTitle(_("PBKittyConfigStudio"))
        self.resize(1200, 800)
        geometry = app_settings.load_window_geometry(_MAIN_WINDOW_GEOMETRY_KEY)
        if geometry is not None:
            self.setGeometry(geometry)

        self._build_ui()
        self._build_menu()
        self._build_toolbars()
        self._load_config()
        _log.debug("Main window initialized (config path: %s)", self._config_path)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 (Qt override)
        if self._has_unsaved_changes():
            answer = QMessageBox.warning(
                self,
                _("Unsaved changes"),
                _(
                    "Some settings have been changed but not saved to"
                    " {path}. Quit anyway?"
                ).format(path=self._config_path),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                _log.debug("Quit cancelled: unsaved changes")
                event.ignore()
                return

        app_settings.save_window_geometry(_MAIN_WINDOW_GEOMETRY_KEY, self.geometry())
        _log.debug("Saved main window geometry: %s", self.geometry())
        # Not a Qt child of this window (see _show_default_bindings()), so
        # it wouldn't be destroyed automatically along with MainWindow —
        # left open, it would also keep the app running past this point
        # (QApplication.quitOnLastWindowClosed sees a visible window left).
        if self._defaults_window is not None:
            self._defaults_window.close()
        super().closeEvent(event)

    def _has_unsaved_changes(self) -> bool:
        return (
            any(row.is_modified() for row in self._rows.values())
            or self._key_mapping_page.is_modified()
            or self._mouse_mapping_page.is_modified()
        )

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 (Qt override)
        super().showEvent(event)
        # Deferred to first show rather than done in __init__: every child
        # widget needs a real, laid-out geometry for minimumSizeHint() to
        # be meaningful (see _apply_minimum_window_width()'s docstring),
        # which isn't the case yet right after construction.
        if not self._minimum_width_applied:
            self._apply_minimum_window_width()
            self._minimum_width_applied = True

    # -- UI construction ----------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        tabs = QTabWidget()
        root.addWidget(tabs, 1)
        tabs.addTab(self._build_options_tab(), _("Options"))
        tabs.addTab(self._build_mappings_tab(), _("Mappings"))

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

    def _apply_minimum_window_width(self) -> None:
        """Refuse to resize narrower than the widest settings row needs to
        show its full label + status/key badges without a horizontal
        scrollbar — a fixed pixel guess would drift with font/DPI/style
        (and with translated label lengths); this measures it instead.

        ``QScrollArea.minimumSizeHint()`` doesn't reflect its content's
        width by design (that's the whole point of a scroll area: content
        can exceed the viewport), so Qt's normal size-hint propagation
        from `_pages` up to the window never sees it either — each
        category page's actual content widget has to be measured directly.

        A page that has never been the *current* one in `_pages` (a
        `QStackedWidget`) reports a smaller, not-yet-accurate
        `minimumSizeHint()` — its layout hasn't actually run yet. Cycling
        through every page first forces that, same as a user clicking
        through the sidebar would; this all happens before the window's
        first paint, so it isn't visible.

        Capped at `_MAX_MINIMUM_WIDTH_SCREEN_FRACTION` of the current
        screen's available width, so an unusually long translation can't
        demand a minimum wider than the screen itself — past that point a
        horizontal scrollbar is the lesser evil.
        """
        original_index = self._pages.currentIndex()
        content_min_width = 0
        for i in range(self._pages.count()):
            self._pages.setCurrentIndex(i)
            page = self._pages.widget(i)
            content = page.widget() if isinstance(page, QScrollArea) else None
            if content is not None:
                content_min_width = max(
                    content_min_width, content.minimumSizeHint().width()
                )
        self._pages.setCurrentIndex(original_index)
        if content_min_width == 0:
            return

        scrollbar_extent = self.style().pixelMetric(
            QStyle.PixelMetric.PM_ScrollBarExtent
        )
        # Everything besides the page content, at the window's current
        # width (the sidebar, layout spacing/margins around it), stays
        # constant as the window resizes — measuring it once here is exact
        # rather than re-deriving every margin by hand.
        chrome_width = self.width() - self._pages.width()
        minimum_width = chrome_width + content_min_width + scrollbar_extent

        screen = self.screen()
        if screen is not None:
            max_width = round(
                screen.availableGeometry().width() * _MAX_MINIMUM_WIDTH_SCREEN_FRACTION
            )
            minimum_width = min(minimum_width, max_width)

        self.setMinimumWidth(minimum_width)

    def _build_options_tab(self) -> QWidget:
        options_tab = QWidget()
        body = QHBoxLayout(options_tab)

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

        return options_tab

    def _build_mappings_tab(self) -> QWidget:
        mappings_tab = QWidget()
        layout = QVBoxLayout(mappings_tab)

        sub_tabs = QTabWidget()
        layout.addWidget(sub_tabs)

        self._key_mapping_page = _MappingListPage(
            KeyMappingDialog, _key_mapping_summary, "map", self._show_default_bindings
        )
        sub_tabs.addTab(self._key_mapping_page, _("Keyboard Shortcuts"))

        self._mouse_mapping_page = _MappingListPage(
            MouseMappingDialog,
            _mouse_mapping_summary,
            "mouse_map",
            self._show_default_bindings,
        )
        sub_tabs.addTab(self._mouse_mapping_page, _("Mouse"))

        return mappings_tab

    def _show_default_bindings(self, directive: str) -> None:
        if self._defaults_window is None:
            try:
                # No Qt parent (unlike most of this app's dialogs/windows):
                # a Window-modal QDialog (see mapping_dialogs.py) blocks not
                # just its own parent window but that window's entire owned
                # sub-tree — parenting this window to MainWindow would put
                # it right back in the blocked set the Add/Edit mapping
                # dialogs are meant to leave it out of. MainWindow still
                # keeps it alive via self._defaults_window and closes it
                # explicitly in closeEvent().
                self._defaults_window = _DefaultBindingsWindow()
            except (OSError, subprocess.SubprocessError) as exc:
                _log.exception("Failed to fetch kitty's default bindings")
                QMessageBox.critical(
                    self, _("Could not fetch kitty defaults"), str(exc)
                )
                return
        self._defaults_window.show_directive(directive)
        self._defaults_window.show()
        self._defaults_window.raise_()
        self._defaults_window.activateWindow()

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

        self._save_action = self._add_action(
            file_menu,
            save_icon_path(),
            _("&Save"),
            QKeySequence.StandardKey.Save,
        )
        self._save_action.triggered.connect(self._on_save)

        self._save_as_action = self._add_action(
            file_menu,
            save_as_icon_path(),
            _("Save &As…"),
            QKeySequence.StandardKey.SaveAs,
        )
        self._save_as_action.triggered.connect(self._on_save_as)

        file_menu.addSeparator()

        self._reload_action = self._add_action(
            file_menu,
            refresh_icon_path(),
            _("&Reread File"),
            QKeySequence.StandardKey.Refresh,
        )
        self._reload_action.triggered.connect(self._load_config)

        file_menu.addSeparator()

        self._restore_defaults_action = self._add_action(
            file_menu,
            clear_config_icon_path(),
            _("Restore &Default Configuration…"),
        )
        self._restore_defaults_action.triggered.connect(self._on_restore_defaults)

        file_menu.addSeparator()

        # Not QKeySequence.StandardKey.Preferences: on a Linux desktop with
        # no window-manager-defined Ctrl+, binding, Qt falls back to
        # whatever key that platform *does* define for it — here the
        # XF86Settings multimedia key, whose localized display name reads
        # oddly next to the menu text. "Ctrl+," is the de facto
        # cross-platform convention (Chrome, VS Code, …) and Qt already
        # maps "Ctrl" to Cmd on macOS.
        self._preferences_action = self._add_action(
            file_menu,
            preferences_icon_path(),
            _("&Preferences…"),
            "Ctrl+,",
        )
        self._preferences_action.triggered.connect(self._on_preferences)

        file_menu.addSeparator()

        self._quit_action = self._add_action(
            file_menu,
            quit_icon_path(),
            _("&Quit"),
            QKeySequence.StandardKey.Quit,
        )
        self._quit_action.triggered.connect(self.close)

        help_menu = self.menuBar().addMenu(_("&Help"))

        self._docs_action = self._add_action(
            help_menu,
            help_documentation_icon_path(),
            _("kitty &Documentation"),
            "F1",
        )
        self._docs_action.triggered.connect(lambda: self._open_url(_KITTY_DOCS_URL))

        self._options_action = self._add_action(
            help_menu,
            help_options_icon_path(),
            _("kitty &Options Reference"),
            "F2",
        )
        self._options_action.triggered.connect(
            lambda: self._open_url(_KITTY_OPTIONS_URL)
        )

        help_menu.addSeparator()

        about_action = self._add_action(help_menu, help_about_icon_path(), _("&About"))
        about_action.triggered.connect(self._on_about)

    def _build_toolbars(self) -> None:
        """Two toolbars sharing their QActions with the menus built above —
        adding the same QAction to a QToolBar keeps it in sync with its
        QMenu counterpart (enabled state, icon, shortcut) instead of
        duplicating it."""
        file_toolbar = self.addToolBar(_("File"))
        file_toolbar.setObjectName("fileToolBar")
        file_toolbar.addAction(self._quit_action)
        file_toolbar.addSeparator()
        file_toolbar.addAction(self._save_action)
        file_toolbar.addAction(self._save_as_action)
        file_toolbar.addSeparator()
        file_toolbar.addAction(self._reload_action)
        file_toolbar.addAction(self._restore_defaults_action)
        file_toolbar.addSeparator()
        file_toolbar.addAction(self._preferences_action)

        help_toolbar = self.addToolBar(_("Help"))
        help_toolbar.setObjectName("helpToolBar")
        help_toolbar.addAction(self._docs_action)
        help_toolbar.addAction(self._options_action)

    def _add_action(
        self,
        menu: QMenu,
        icon_path: Path | None,
        text: str,
        shortcut: QKeySequence.StandardKey | str | None = None,
    ) -> QAction:
        action = QAction(QIcon(str(icon_path)) if icon_path else QIcon(), text, self)
        if shortcut is not None:
            action.setShortcut(QKeySequence(shortcut))
        menu.addAction(action)
        return action

    def _on_preferences(self) -> None:
        PreferencesDialog(self).exec()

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
        self._key_mapping_page.set_mappings(mappings.parse_key_mappings(raw))
        self._mouse_mapping_page.set_mappings(mappings.parse_mouse_mappings(raw))
        self._count_label.setText(
            _("{count} settings loaded").format(count=len(self._rows))
        )
        self._file_path_label.setText(str(self._config_path))
        self._set_status(_("Ready"))
        _log.debug("Loaded %d settings from %s", len(self._rows), self._config_path)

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
            new_text = mappings.apply_key_mappings(
                new_text, self._key_mapping_page.mappings()
            )
            new_text = mappings.apply_mouse_mappings(
                new_text, self._mouse_mapping_page.mappings()
            )
            kitty_conf.write_config(path, new_text)
            reloaded = kitty_conf.reload_kitty()
        except OSError as exc:
            _log.exception("Failed to save kitty.conf")
            self._set_status(_("Save failed: {error}").format(error=exc))
            QMessageBox.critical(self, _("Save failed"), str(exc))
            return

        for row in self._rows.values():
            row.mark_saved()
        self._key_mapping_page.mark_saved()
        self._mouse_mapping_page.mark_saved()

        _log.info("Saved kitty.conf to %s (reloaded: %s)", path, reloaded)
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
        _log.info("Restored default kitty.conf at %s", self._config_path)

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
        _log.info(str(exc))
        QMessageBox.critical(None, _("Schema not curated"), str(exc))
        raise SystemExit(1) from exc
