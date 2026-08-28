"""Entry point — run as `python -m pb_kitty_config_studio` or `PBKittyConfigStudio`."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from pb_kitty_config_studio.argparse_qt import add_qt_arguments

_log = logging.getLogger(__name__)


def _build_parser() -> argparse.ArgumentParser:
    from pb_kitty_config_studio import __version__

    parser = argparse.ArgumentParser(
        prog="PBKittyConfigStudio",
        description=(
            "PBKittyConfigStudio — a desktop GUI for configuring the kitty terminal."
        ),
        epilog=("Qt platform options (--style, --platform, …) are forwarded to Qt."),
    )
    parser.add_argument(
        "-V", "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument(
        "--kitty-conf",
        metavar="PATH",
        default=None,
        help="Path to kitty.conf to edit (default: kitty's own config location)",
    )

    # ── Desktop integration (Linux) ──────────────────────────────────────────
    desktop_group = parser.add_argument_group(
        "desktop integration",
        "Install a .desktop menu entry + icon for the current user and exit "
        "(Linux only — pip installs have no post-install hook to do this "
        "automatically).",
    )
    desktop_target = desktop_group.add_mutually_exclusive_group()
    desktop_target.add_argument(
        "--install-desktop-entry",
        action="store_true",
        default=False,
        help="Install a desktop menu entry + icon for the current user",
    )
    desktop_target.add_argument(
        "--uninstall-desktop-entry",
        action="store_true",
        default=False,
        help="Remove the desktop menu entry + icon installed by "
        "--install-desktop-entry",
    )

    # ── Self-update (PyInstaller executables only) ───────────────────────────
    update_group = parser.add_argument_group(
        "self-update",
        "Available only in PyInstaller-built executables — a source or "
        "pip/PyPI install has no single running binary to replace.",
    )
    update_group.add_argument(
        "--auto-update",
        action="store_true",
        default=False,
        help=(
            "Download the latest release from GitHub and replace the "
            "running executable, then exit"
        ),
    )

    level_group = parser.add_mutually_exclusive_group()
    level_group.add_argument(
        "-d", "--debug", action="store_const", const="DEBUG", dest="log_level"
    )
    level_group.add_argument(
        "-v", "--verbose", action="store_const", const="INFO", dest="log_level"
    )

    add_qt_arguments(parser)

    return parser


def main() -> None:
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        level=logging.INFO,
    )

    parser = _build_parser()
    ns = parser.parse_args()
    if ns.log_level:
        logging.getLogger().setLevel(ns.log_level)

    if ns.auto_update:
        from pb_kitty_config_studio.platform.auto_update import perform_auto_update

        ok, message = perform_auto_update()
        _log.info(message)
        sys.exit(0 if ok else 1)

    if ns.install_desktop_entry or ns.uninstall_desktop_entry:
        if ns.install_desktop_entry:
            from pb_kitty_config_studio.platform.desktop import (
                install_desktop_entry as _action,
            )
        else:
            from pb_kitty_config_studio.platform.desktop import (
                uninstall_desktop_entry as _action,
            )

        ok, message = _action()
        _log.info(message)
        sys.exit(0 if ok else 1)

    _run_gui(ns)  # pragma: no cover — see _run_gui's docstring/comment


def _load_bundled_fonts(app: object) -> None:  # pragma: no cover
    """Register bundled fonts into Qt's font database (frozen builds only).

    In a PyInstaller onefile build, fontconfig uses paths hardcoded at build
    time that don't exist on the target machine.  QFontDatabase.addApplicationFont
    bypasses fontconfig entirely and guarantees that the bundled fonts (Ubuntu,
    DejaVu, …) are available regardless of the host fontconfig configuration.
    """
    if not getattr(sys, "frozen", False):
        return

    from PySide6.QtGui import QFont, QFontDatabase

    fonts_dir = Path(sys._MEIPASS) / "fonts"  # type: ignore[attr-defined]
    if not fonts_dir.is_dir():
        return

    loaded: set[str] = set()
    for ttf in sorted(fonts_dir.glob("*.ttf")):
        fid = QFontDatabase.addApplicationFont(str(ttf))
        if fid >= 0:
            loaded.update(QFontDatabase.applicationFontFamilies(fid))

    # Set Ubuntu as the default application font so the bundle renders
    # consistently on any machine, regardless of whether fontconfig finds
    # the system config.  The bundled libfontconfig.so has its default config
    # path hardcoded to the build machine's conda prefix, which does not exist
    # on target machines, so font selection cannot rely on fontconfig.
    if "Ubuntu" in loaded:
        current = app.font()  # type: ignore[union-attr]
        app.setFont(  # type: ignore[union-attr]
            QFont("Ubuntu", current.pointSize() if current.pointSize() > 0 else 10)
        )


def _run_gui(ns: argparse.Namespace) -> None:  # pragma: no cover
    # Real Qt bootstrap: creates the process's one-and-only QApplication and
    # runs its event loop. Not unit-testable — PySide6 raises ("libshiboken:
    # Please destroy the QApplication singleton before creating a new
    # QApplication instance") if a second QApplication is instantiated in the
    # same process, which pytest-qt's session-wide `qapp` fixture already
    # is; this path is instead exercised by manually running the built app.
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from pb_kitty_config_studio import __version__, app_settings, i18n
    from pb_kitty_config_studio.resources import icon_path

    # An explicit -d/-v CLI flag (applied above) always wins over the
    # persisted preference for this run; otherwise the preference — set via
    # the Preferences dialog, defaulting to INFO — takes over from the
    # logging.basicConfig() default set at the top of main().
    if not ns.log_level:
        logging.getLogger().setLevel(app_settings.get_log_level())

    # Only argv[0] plus the explicitly-declared, argparse-validated Qt
    # options (ns.qt_args) are forwarded to Qt — never the raw sys.argv,
    # which would let Qt's own permissive C++ parser silently absorb or
    # ignore anything argparse didn't already recognize above.
    app = QApplication([sys.argv[0]] + ns.qt_args)
    _load_bundled_fonts(app)
    app.setApplicationName("PBKittyConfigStudio")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("cardolan")
    icon = icon_path()
    if icon is not None:
        app.setWindowIcon(QIcon(str(icon)))

    # i18n must be set up before the window is created.
    i18n.setup(app)

    from pb_kitty_config_studio.ui.main_window import try_load_main_window

    config_path = Path(ns.kitty_conf).expanduser() if ns.kitty_conf else None
    window = try_load_main_window(config_path=config_path)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":  # pragma: no cover — thin script entry point
    main()
