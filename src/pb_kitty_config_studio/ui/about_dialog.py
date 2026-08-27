"""About dialog."""

from __future__ import annotations

import sys
from email.utils import getaddresses
from importlib.metadata import metadata

from PySide6 import __version__ as _pyside_version
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
)

from pb_kitty_config_studio import __version__
from pb_kitty_config_studio.config import load_kitty_version


class AboutDialog(QDialog):
    """Application About dialog."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(600)
        self.resize(600, 320)
        self.setWindowTitle(_("About PBKittyConfigStudio"))

        layout = QVBoxLayout(self)
        content = QHBoxLayout()

        icon_col = QVBoxLayout()
        icon_label = QLabel(self)
        icon_label.setFixedSize(64, 64)
        icon_label.setAlignment(
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop
        )
        icon_label.setScaledContents(True)
        icon = QApplication.windowIcon()
        if not icon.isNull():
            icon_label.setPixmap(icon.pixmap(64, 64))
        icon_col.addWidget(icon_label)
        icon_col.addItem(
            QSpacerItem(
                20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding
            )
        )
        content.addLayout(icon_col)

        frame = QFrame(self)
        frame.setFrameShape(QFrame.Shape.Panel)
        frame.setFrameShadow(QFrame.Shadow.Raised)
        frame.setLineWidth(3)
        frame_layout = QVBoxLayout(frame)

        frame_layout.addItem(
            QSpacerItem(
                20, 20, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding
            )
        )

        app_name_label = QLabel(
            '<b style="font-size: 14pt;">PBKittyConfigStudio</b>', frame
        )
        app_name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        frame_layout.addWidget(app_name_label)

        version_label = QLabel(__version__, frame)
        version_label.setToolTip(_("Application version"))
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        frame_layout.addWidget(version_label)

        authors_label = QLabel(_authors_html(), frame)
        authors_label.setTextFormat(Qt.TextFormat.RichText)
        authors_label.setOpenExternalLinks(True)
        authors_label.setWordWrap(True)
        authors_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        frame_layout.addWidget(authors_label)

        description_label = QLabel(
            _("A desktop GUI for configuring the kitty terminal."), frame
        )
        description_label.setWordWrap(True)
        description_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        frame_layout.addWidget(description_label)

        thanks_label = QLabel(
            _(
                "Many thanks to Kovid Goyal and the kitty development team for"
                ' the <a href="https://github.com/kovidgoyal/kitty">kitty</a>'
                " terminal this app configures."
            ),
            frame,
        )
        thanks_label.setTextFormat(Qt.TextFormat.RichText)
        thanks_label.setOpenExternalLinks(True)
        thanks_label.setWordWrap(True)
        thanks_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        frame_layout.addWidget(thanks_label)

        form = QFormLayout()
        form.setLabelAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignTrailing
            | Qt.AlignmentFlag.AlignVCenter
        )

        license_label = QLabel("GPL-3.0-or-later", frame)
        form.addRow(_("License:"), license_label)

        python_version = sys.version_info
        python_version_label = QLabel(
            f"{python_version.major}.{python_version.minor}.{python_version.micro}",
            frame,
        )
        form.addRow(_("Python version:"), python_version_label)

        pyside_version_label = QLabel(_pyside_version, frame)
        form.addRow(_("PySide6 version:"), pyside_version_label)

        kitty_version = load_kitty_version()
        kitty_version_label = QLabel(
            f"{kitty_version['version']} ({kitty_version['revision']})", frame
        )
        form.addRow(_("Settings based on kitty:"), kitty_version_label)

        frame_layout.addLayout(form)

        frame_layout.addItem(
            QSpacerItem(
                20, 20, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding
            )
        )

        content.addWidget(frame)
        layout.addLayout(content)

        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        button_box.setCenterButtons(True)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)


def _authors_html() -> str:
    try:
        meta = metadata("PBKittyConfigStudio")
        raw = meta.get_all("Author-email") or []
        pairs = getaddresses(raw)
    except Exception:  # noqa: BLE001
        pairs = []

    parts = []
    for name, addr in pairs:
        label = name or addr
        if addr:
            parts.append(f'<a href="mailto:{addr}">{label}</a>')
        else:
            parts.append(label)
    return ", ".join(parts)
