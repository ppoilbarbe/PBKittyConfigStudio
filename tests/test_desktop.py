from __future__ import annotations

import sys
from pathlib import Path

import pb_kitty_config_studio.platform.desktop as desktop_module


def test_install_desktop_entry_rejects_non_linux(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    ok, message = desktop_module.install_desktop_entry()
    assert ok is False
    assert "Linux" in message


def test_uninstall_desktop_entry_rejects_non_linux(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    ok, message = desktop_module.uninstall_desktop_entry()
    assert ok is False
    assert "Linux" in message


def test_install_desktop_entry_fails_when_executable_not_found(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(desktop_module, "_resolve_executable", lambda: None)
    ok, message = desktop_module.install_desktop_entry()
    assert ok is False
    assert "could not locate" in message


def test_install_desktop_entry_fails_when_icon_missing(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(
        desktop_module, "_resolve_executable", lambda: "/usr/bin/PBKittyConfigStudio"
    )
    monkeypatch.setattr(desktop_module, "icon_path", lambda: None)
    ok, message = desktop_module.install_desktop_entry()
    assert ok is False
    assert "icon" in message


def test_install_desktop_entry_writes_desktop_file_and_icon(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(
        desktop_module, "_resolve_executable", lambda: "/usr/bin/PBKittyConfigStudio"
    )
    monkeypatch.setattr(desktop_module, "_xdg_data_home", lambda: tmp_path)
    monkeypatch.setattr(desktop_module, "_refresh_caches", lambda data_home: None)

    ok, message = desktop_module.install_desktop_entry()

    assert ok is True
    desktop_path, icon_dest = desktop_module._paths(tmp_path)
    assert desktop_path.is_file()
    assert icon_dest.is_file()
    content = desktop_path.read_text(encoding="utf-8")
    assert "Exec=/usr/bin/PBKittyConfigStudio %f" in content
    assert "Name=PBKittyConfigStudio" in content
    assert "Icon=pbkittyconfigstudio" in content
    assert str(desktop_path) in message


def test_uninstall_desktop_entry_removes_installed_files(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(
        desktop_module, "_resolve_executable", lambda: "/usr/bin/PBKittyConfigStudio"
    )
    monkeypatch.setattr(desktop_module, "_xdg_data_home", lambda: tmp_path)
    monkeypatch.setattr(desktop_module, "_refresh_caches", lambda data_home: None)
    desktop_module.install_desktop_entry()

    ok, message = desktop_module.uninstall_desktop_entry()

    assert ok is True
    assert "removed" in message
    desktop_path, icon_dest = desktop_module._paths(tmp_path)
    assert not desktop_path.exists()
    assert not icon_dest.exists()


def test_uninstall_desktop_entry_reports_nothing_to_remove(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(desktop_module, "_xdg_data_home", lambda: tmp_path)
    monkeypatch.setattr(desktop_module, "_refresh_caches", lambda data_home: None)

    ok, message = desktop_module.uninstall_desktop_entry()

    assert ok is True
    assert "No desktop entry found" in message


def test_resolve_executable_prefers_a_non_python_argv0(monkeypatch, tmp_path):
    fake_exe = tmp_path / "PBKittyConfigStudio"
    fake_exe.write_bytes(b"")
    monkeypatch.setattr(sys, "argv", [str(fake_exe)])
    assert desktop_module._resolve_executable() == str(fake_exe.resolve())


def test_resolve_executable_falls_back_to_path_lookup_for_module_invocation(
    monkeypatch,
):
    monkeypatch.setattr(sys, "argv", ["/some/path/__main__.py"])
    monkeypatch.setattr(
        desktop_module.shutil,
        "which",
        lambda name: (
            "/usr/bin/PBKittyConfigStudio" if name == "PBKittyConfigStudio" else None
        ),
    )
    assert desktop_module._resolve_executable() == "/usr/bin/PBKittyConfigStudio"


def test_xdg_data_home_honours_env_var(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert desktop_module._xdg_data_home() == tmp_path


def test_xdg_data_home_falls_back_to_local_share(monkeypatch):
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    assert desktop_module._xdg_data_home() == Path.home() / ".local" / "share"


def test_localized_comments_includes_translated_languages_only():
    comments = desktop_module._localized_comments()
    assert any(c.startswith("Comment[fr]=") for c in comments)
    # English has no msgstr for this msgid (it *is* the source string).
    assert not any(c.startswith("Comment[en]=") for c in comments)


def test_localized_comments_skips_a_catalogue_that_disappears_mid_scan(monkeypatch):
    real_translation = desktop_module.gettext.translation

    def _flaky(domain, localedir, languages):
        if languages == ["fr"]:
            raise FileNotFoundError
        return real_translation(domain, localedir=localedir, languages=languages)

    monkeypatch.setattr(desktop_module.gettext, "translation", _flaky)
    comments = desktop_module._localized_comments()
    assert not any(c.startswith("Comment[fr]=") for c in comments)


def test_refresh_caches_runs_found_tools_and_skips_missing_ones(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(
        desktop_module.shutil,
        "which",
        lambda cmd: (
            "/usr/bin/update-desktop-database"
            if cmd == "update-desktop-database"
            else None
        ),
    )
    monkeypatch.setattr(
        desktop_module.subprocess,
        "run",
        lambda cmd, **kwargs: calls.append(cmd),
    )

    desktop_module._refresh_caches(tmp_path)

    assert calls == [
        ["/usr/bin/update-desktop-database", str(tmp_path / "applications")]
    ]
