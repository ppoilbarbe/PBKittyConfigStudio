import logging
import sys

import pytest

import pb_kitty_config_studio.__main__ as main_module
import pb_kitty_config_studio.platform.auto_update as auto_update_module
import pb_kitty_config_studio.platform.desktop as desktop_module
from pb_kitty_config_studio.__main__ import _build_parser


def test_parser_defaults():
    args = _build_parser().parse_args([])
    assert args.kitty_conf is None
    assert args.log_level is None


def test_parser_parses_kitty_conf_path():
    args = _build_parser().parse_args(["--kitty-conf", "/tmp/kitty.conf"])
    assert args.kitty_conf == "/tmp/kitty.conf"


def test_parser_debug_sets_log_level():
    args = _build_parser().parse_args(["--debug"])
    assert args.log_level == "DEBUG"


def test_parser_verbose_sets_log_level():
    args = _build_parser().parse_args(["--verbose"])
    assert args.log_level == "INFO"


def test_parser_debug_and_verbose_are_mutually_exclusive():
    with pytest.raises(SystemExit):
        _build_parser().parse_args(["--debug", "--verbose"])


def test_parser_version_flag_prints_version_and_exits(capsys):
    with pytest.raises(SystemExit) as excinfo:
        _build_parser().parse_args(["--version"])
    assert excinfo.value.code == 0
    assert "PBKittyConfigStudio" in capsys.readouterr().out


def test_parser_desktop_and_update_flags_default_to_false():
    args = _build_parser().parse_args([])
    assert args.install_desktop_entry is False
    assert args.uninstall_desktop_entry is False
    assert args.auto_update is False
    assert args.qt_args == []


def test_parser_install_and_uninstall_desktop_entry_are_mutually_exclusive():
    with pytest.raises(SystemExit):
        _build_parser().parse_args(
            ["--install-desktop-entry", "--uninstall-desktop-entry"]
        )


def test_parser_forwards_qt_style_option():
    args = _build_parser().parse_args(["--style", "fusion"])
    assert args.qt_args == ["-style", "fusion"]


# -- main(): one-shot actions that exit before any QApplication is created ----


def test_main_applies_requested_log_level(monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "argv", ["PBKittyConfigStudio", "--debug", "--auto-update"]
    )
    monkeypatch.setattr(
        auto_update_module, "perform_auto_update", lambda: (True, "up to date")
    )

    with pytest.raises(SystemExit):
        main_module.main()

    assert logging.getLogger().level == logging.DEBUG


def test_main_runs_auto_update_and_exits(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["PBKittyConfigStudio", "--auto-update"])
    monkeypatch.setattr(
        auto_update_module, "perform_auto_update", lambda: (True, "up to date")
    )

    with pytest.raises(SystemExit) as excinfo:
        main_module.main()

    assert excinfo.value.code == 0
    assert "up to date" in capsys.readouterr().out


def test_main_reports_auto_update_failure(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["PBKittyConfigStudio", "--auto-update"])
    monkeypatch.setattr(
        auto_update_module, "perform_auto_update", lambda: (False, "boom")
    )

    with pytest.raises(SystemExit) as excinfo:
        main_module.main()

    assert excinfo.value.code == 1
    assert "boom" in capsys.readouterr().err


def test_main_runs_install_desktop_entry_and_exits(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["PBKittyConfigStudio", "--install-desktop-entry"])
    monkeypatch.setattr(
        desktop_module, "install_desktop_entry", lambda: (True, "installed")
    )

    with pytest.raises(SystemExit) as excinfo:
        main_module.main()

    assert excinfo.value.code == 0
    assert "installed" in capsys.readouterr().out


def test_main_runs_uninstall_desktop_entry_and_exits(monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "argv", ["PBKittyConfigStudio", "--uninstall-desktop-entry"]
    )
    monkeypatch.setattr(
        desktop_module, "uninstall_desktop_entry", lambda: (True, "removed")
    )

    with pytest.raises(SystemExit) as excinfo:
        main_module.main()

    assert excinfo.value.code == 0
    assert "removed" in capsys.readouterr().out


def test_main_reports_desktop_entry_failure(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["PBKittyConfigStudio", "--install-desktop-entry"])
    monkeypatch.setattr(
        desktop_module, "install_desktop_entry", lambda: (False, "nope")
    )

    with pytest.raises(SystemExit) as excinfo:
        main_module.main()

    assert excinfo.value.code == 1
    assert "nope" in capsys.readouterr().err
