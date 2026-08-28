from __future__ import annotations

from PySide6.QtCore import QRect, QSettings

from pb_kitty_config_studio import app_settings

# Captured before any test's autouse app-settings isolation fixture
# (conftest.py) monkeypatches app_settings.settings — the only way to
# exercise the *real* implementation being tested below.
_real_settings = app_settings.settings


def _use_tmp_settings(monkeypatch, tmp_path) -> None:
    ini = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    monkeypatch.setattr(app_settings, "settings", lambda: ini)


def test_settings_file_lives_under_the_xdg_config_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(app_settings, "config_dir", lambda: tmp_path)
    assert _real_settings().fileName() == str(tmp_path / "settings.ini")


def test_get_log_level_defaults_to_info(monkeypatch, tmp_path):
    _use_tmp_settings(monkeypatch, tmp_path)
    assert app_settings.get_log_level() == "INFO"


def test_log_level_roundtrip(monkeypatch, tmp_path):
    _use_tmp_settings(monkeypatch, tmp_path)
    app_settings.set_log_level("DEBUG")
    assert app_settings.get_log_level() == "DEBUG"


def test_get_log_level_rejects_an_unknown_persisted_value(monkeypatch, tmp_path):
    _use_tmp_settings(monkeypatch, tmp_path)
    app_settings.settings().setValue("logging/level", "NOT_A_LEVEL")
    assert app_settings.get_log_level() == "INFO"


def test_load_window_geometry_returns_none_when_never_saved(monkeypatch, tmp_path):
    _use_tmp_settings(monkeypatch, tmp_path)
    assert app_settings.load_window_geometry("main") is None


def test_window_geometry_roundtrip(monkeypatch, tmp_path):
    _use_tmp_settings(monkeypatch, tmp_path)
    geometry = QRect(10, 20, 1024, 768)
    app_settings.save_window_geometry("main", geometry)
    assert app_settings.load_window_geometry("main") == geometry


def test_window_geometry_keys_do_not_collide(monkeypatch, tmp_path):
    _use_tmp_settings(monkeypatch, tmp_path)
    app_settings.save_window_geometry("main", QRect(1, 2, 3, 4))
    app_settings.save_window_geometry("help", QRect(5, 6, 7, 8))
    assert app_settings.load_window_geometry("main") == QRect(1, 2, 3, 4)
    assert app_settings.load_window_geometry("help") == QRect(5, 6, 7, 8)
