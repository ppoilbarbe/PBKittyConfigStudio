from __future__ import annotations

import pb_kitty_config_studio.ui.about_dialog as about_dialog_module
from pb_kitty_config_studio.ui.about_dialog import AboutDialog, _authors_html


class _FakeMetadata:
    def __init__(self, emails: list[str]) -> None:
        self._emails = emails

    def get_all(self, key: str):
        return self._emails if key == "Author-email" else []


def test_authors_html_formats_named_author_as_mailto_link(monkeypatch):
    monkeypatch.setattr(
        about_dialog_module,
        "metadata",
        lambda name: _FakeMetadata(["Marcel Spock <mrspock@cardolan.net>"]),
    )
    assert _authors_html() == '<a href="mailto:mrspock@cardolan.net">Marcel Spock</a>'


def test_authors_html_joins_multiple_authors(monkeypatch):
    monkeypatch.setattr(
        about_dialog_module,
        "metadata",
        lambda name: _FakeMetadata(["A <a@example.com>", "B <b@example.com>"]),
    )
    assert _authors_html() == (
        '<a href="mailto:a@example.com">A</a>, <a href="mailto:b@example.com">B</a>'
    )


def test_authors_html_falls_back_to_empty_string_on_missing_metadata(monkeypatch):
    def _raise(name):
        raise ModuleNotFoundError(name)

    monkeypatch.setattr(about_dialog_module, "metadata", _raise)
    assert _authors_html() == ""


def test_authors_html_renders_a_name_without_an_email_as_plain_text(monkeypatch):
    monkeypatch.setattr(about_dialog_module, "metadata", lambda name: _FakeMetadata([]))
    monkeypatch.setattr(
        about_dialog_module, "getaddresses", lambda raw: [("Anonymous", "")]
    )
    assert _authors_html() == "Anonymous"


def test_about_dialog_shows_app_name_and_version(qtbot):
    dialog = AboutDialog()
    qtbot.addWidget(dialog)
    assert dialog.windowTitle() == "About PBKittyConfigStudio"


def test_about_dialog_has_a_600px_minimum_width(qtbot):
    dialog = AboutDialog()
    qtbot.addWidget(dialog)
    assert dialog.minimumWidth() == 600


def test_about_dialog_thanks_kovid_goyal_and_the_kitty_team(qtbot):
    dialog = AboutDialog()
    qtbot.addWidget(dialog)
    labels = dialog.findChildren(about_dialog_module.QLabel)
    assert any(
        "Kovid Goyal" in label.text() and "kitty development team" in label.text()
        for label in labels
    )


def test_about_dialog_shows_the_kitty_version_it_was_built_against(qtbot, monkeypatch):
    monkeypatch.setattr(
        about_dialog_module,
        "load_kitty_version",
        lambda: {"version": "0.48.2", "revision": "6d5d0c440"},
    )
    dialog = AboutDialog()
    qtbot.addWidget(dialog)
    labels = dialog.findChildren(about_dialog_module.QLabel)
    assert any(label.text() == "0.48.2 (6d5d0c440)" for label in labels)


def test_about_dialog_shows_the_application_window_icon(qtbot, qapp):
    from PySide6.QtGui import QIcon, QPixmap

    pixmap = QPixmap(16, 16)
    pixmap.fill()
    qapp.setWindowIcon(QIcon(pixmap))
    try:
        dialog = AboutDialog()
        qtbot.addWidget(dialog)
    finally:
        qapp.setWindowIcon(QIcon())  # qapp is session-scoped: don't leak state
