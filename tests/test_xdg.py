from __future__ import annotations

from pathlib import Path

from pb_kitty_config_studio.platform import xdg


def _fake_home(monkeypatch, home: Path) -> None:
    # config_dir() always creates the directory it returns — every test
    # here redirects Path.home() into tmp_path first, so that mkdir() never
    # touches the real developer machine's home directory.
    monkeypatch.setattr(xdg.Path, "home", staticmethod(lambda: home))


def test_linux_honours_xdg_config_home(monkeypatch, tmp_path):
    monkeypatch.setattr(xdg.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    assert xdg.config_dir() == tmp_path / "xdg-config" / "pbkittyconfigstudio"


def test_linux_ignores_a_relative_xdg_config_home(monkeypatch, tmp_path):
    monkeypatch.setattr(xdg.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", "relative/path")
    _fake_home(monkeypatch, tmp_path)
    assert xdg.config_dir() == tmp_path / ".config" / "pbkittyconfigstudio"


def test_linux_falls_back_to_dot_config(monkeypatch, tmp_path):
    monkeypatch.setattr(xdg.sys, "platform", "linux")
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    _fake_home(monkeypatch, tmp_path)
    assert xdg.config_dir() == tmp_path / ".config" / "pbkittyconfigstudio"


def test_macos_uses_application_support(monkeypatch, tmp_path):
    monkeypatch.setattr(xdg.sys, "platform", "darwin")
    _fake_home(monkeypatch, tmp_path)
    assert (
        xdg.config_dir()
        == tmp_path / "Library" / "Application Support" / "PBKittyConfigStudio"
    )


def test_windows_honours_appdata(monkeypatch, tmp_path):
    monkeypatch.setattr(xdg.sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    assert xdg.config_dir() == tmp_path / "roaming" / "PBKittyConfigStudio"


def test_windows_falls_back_when_appdata_unset(monkeypatch, tmp_path):
    monkeypatch.setattr(xdg.sys, "platform", "win32")
    monkeypatch.delenv("APPDATA", raising=False)
    _fake_home(monkeypatch, tmp_path)
    assert xdg.config_dir() == tmp_path / "AppData" / "Roaming" / "PBKittyConfigStudio"


def test_config_dir_is_created(monkeypatch, tmp_path):
    monkeypatch.setattr(xdg.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg-config"))
    result = xdg.config_dir()
    assert isinstance(result, Path)
    assert result.is_dir()
