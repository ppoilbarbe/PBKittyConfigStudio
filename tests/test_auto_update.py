from __future__ import annotations

import sys
import urllib.error
import zipfile
from pathlib import Path

import pytest

import pb_kitty_config_studio.platform.auto_update as auto_update_module
from pb_kitty_config_studio.platform.auto_update import (
    _arch_tag,
    _LinuxUpdater,
    _MacUpdater,
    _release_asset_url,
    _updater_for_platform,
    _WindowsUpdater,
    perform_auto_update,
)


class _FakeResponse:
    """A urlopen()-shaped context manager, EOF after one read()."""

    def __init__(self, data: bytes = b"", url: str = "") -> None:
        self._data = data
        self._sent = False
        self._url = url

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, *_a):
        if self._sent:
            return b""
        self._sent = True
        return self._data

    def geturl(self):
        return self._url


# -- _arch_tag / _updater_for_platform ---------------------------------------


def test_arch_tag_normalises_known_machine_names(monkeypatch):
    monkeypatch.setattr(auto_update_module.platform, "machine", lambda: "AMD64")
    assert _arch_tag() == "x86_64"


def test_arch_tag_passes_through_unknown_machine_names(monkeypatch):
    monkeypatch.setattr(auto_update_module.platform, "machine", lambda: "riscv64")
    assert _arch_tag() == "riscv64"


def test_updater_for_platform_dispatches_by_sys_platform(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    assert isinstance(_updater_for_platform(), _WindowsUpdater)
    monkeypatch.setattr(sys, "platform", "darwin")
    assert isinstance(_updater_for_platform(), _MacUpdater)
    monkeypatch.setattr(sys, "platform", "linux")
    assert isinstance(_updater_for_platform(), _LinuxUpdater)


def test_asset_suffixes_per_platform():
    assert _LinuxUpdater().asset_suffix("x86_64") == "-linux-x86_64"
    assert _WindowsUpdater().asset_suffix("x86_64") == "-windows-x86_64.exe"
    assert _MacUpdater().asset_suffix("arm64") == "-macos-arm64.zip"


def test_base_resolve_target_defaults_to_the_executable_itself(tmp_path):
    exe = tmp_path / "app"
    exe.write_bytes(b"")
    target, dest_dir = _LinuxUpdater().resolve_target(exe)
    assert target == exe
    assert dest_dir == tmp_path


def test_base_updater_replace_is_not_implemented(tmp_path):
    from pb_kitty_config_studio.platform.auto_update import _BaseUpdater

    with pytest.raises(NotImplementedError):
        _BaseUpdater().replace(tmp_path / "target", tmp_path / "downloaded")


# -- _fetch_latest_tag ----------------------------------------------------------


def test_fetch_latest_tag_reads_tag_off_the_redirected_url(monkeypatch):
    monkeypatch.setattr(
        auto_update_module.urllib.request,
        "urlopen",
        lambda req, timeout=None, context=None: _FakeResponse(
            url="https://github.com/ppoilbarbe/PBKittyConfigStudio/releases/tag/v1.2.3"
        ),
    )
    assert auto_update_module._fetch_latest_tag() == "v1.2.3"


def test_fetch_latest_tag_sends_a_head_request(monkeypatch):
    captured = {}

    def _fake_urlopen(req, timeout=None, context=None):
        captured["method"] = req.get_method()
        return _FakeResponse(url="https://github.com/x/y/releases/tag/v1.0.0")

    monkeypatch.setattr(auto_update_module.urllib.request, "urlopen", _fake_urlopen)
    auto_update_module._fetch_latest_tag()
    assert captured["method"] == "HEAD"


# -- _release_asset_url ----------------------------------------------------------


def test_release_asset_url_returns_url_when_head_succeeds(monkeypatch):
    monkeypatch.setattr(
        auto_update_module.urllib.request,
        "urlopen",
        lambda req, timeout=None, context=None: _FakeResponse(),
    )
    url = _release_asset_url("v1.2.3", "-linux-x86_64")
    assert url == (
        "https://github.com/ppoilbarbe/PBKittyConfigStudio/releases/download/"
        "v1.2.3/pbkittyconfigstudio-1.2.3-linux-x86_64"
    )


def test_release_asset_url_returns_none_when_all_prefixes_404(monkeypatch):
    def _raise_404(req, timeout=None, context=None):
        raise urllib.error.HTTPError(req.full_url, 404, "not found", {}, None)

    monkeypatch.setattr(auto_update_module.urllib.request, "urlopen", _raise_404)
    assert _release_asset_url("v1.2.3", "-linux-x86_64") is None


def test_release_asset_url_tries_prefixes_in_order(monkeypatch):
    # _ASSET_PREFIXES is tried in order so a future rename can list its new
    # prefix ahead of the current one without breaking pre-rename installs.
    monkeypatch.setattr(
        auto_update_module, "_ASSET_PREFIXES", ("new-name-", "pbkittyconfigstudio-")
    )

    def _fake_urlopen(req, timeout=None, context=None):
        if "new-name-" in req.full_url:
            raise urllib.error.HTTPError(req.full_url, 404, "not found", {}, None)
        return _FakeResponse()

    monkeypatch.setattr(auto_update_module.urllib.request, "urlopen", _fake_urlopen)
    url = _release_asset_url("v1.2.3", "-linux-x86_64")
    assert url.endswith("pbkittyconfigstudio-1.2.3-linux-x86_64")


def test_release_asset_url_propagates_non_404_errors(monkeypatch):
    def _raise_500(req, timeout=None, context=None):
        raise urllib.error.HTTPError(req.full_url, 500, "server error", {}, None)

    monkeypatch.setattr(auto_update_module.urllib.request, "urlopen", _raise_500)
    with pytest.raises(urllib.error.HTTPError):
        _release_asset_url("v1.2.3", "-linux-x86_64")


# -- _download --------------------------------------------------------------------


def test_download_writes_response_body_to_dest(monkeypatch, tmp_path):
    monkeypatch.setattr(
        auto_update_module.urllib.request,
        "urlopen",
        lambda req, timeout=None, context=None: _FakeResponse(b"binary-content"),
    )
    dest = tmp_path / "out.bin"
    auto_update_module._download("https://example.invalid/asset", dest)
    assert dest.read_bytes() == b"binary-content"


# -- _ssl_context ---------------------------------------------------------------


def test_ssl_context_returns_none_when_not_frozen(monkeypatch):
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert auto_update_module._ssl_context() is None


def test_ssl_context_returns_none_when_bundle_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert auto_update_module._ssl_context() is None


def test_ssl_context_uses_bundled_cacert_when_frozen(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    cacert = tmp_path / "cacert.pem"
    cacert.write_text("fake cert", encoding="utf-8")
    captured = {}

    def _fake_create_default_context(cafile=None):
        captured["cafile"] = cafile
        return "sentinel-ctx"

    monkeypatch.setattr(
        auto_update_module.ssl, "create_default_context", _fake_create_default_context
    )
    assert auto_update_module._ssl_context() == "sentinel-ctx"
    assert captured["cafile"] == str(cacert)


# -- perform_auto_update --------------------------------------------------------


def test_perform_auto_update_refuses_when_not_frozen(monkeypatch):
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    ok, message = perform_auto_update()
    assert ok is False
    assert "PyInstaller" in message


def test_perform_auto_update_reports_network_failure(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)

    def _raise():
        raise OSError("network down")

    monkeypatch.setattr(auto_update_module, "_fetch_latest_tag", _raise)
    ok, message = perform_auto_update()
    assert ok is False
    assert "could not reach GitHub" in message


def test_perform_auto_update_reports_missing_asset(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(auto_update_module, "_fetch_latest_tag", lambda: "v1.0.0")
    monkeypatch.setattr(
        auto_update_module, "_release_asset_url", lambda tag, suffix: None
    )
    ok, message = perform_auto_update()
    assert ok is False
    assert "no release asset found" in message


def test_perform_auto_update_reports_already_up_to_date(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(auto_update_module, "__version__", "1.0.0")
    monkeypatch.setattr(auto_update_module, "_fetch_latest_tag", lambda: "v1.0.0")
    monkeypatch.setattr(
        auto_update_module, "_release_asset_url", lambda tag, suffix: "u"
    )
    ok, message = perform_auto_update()
    assert ok is True
    assert "Already running the latest version" in message


def test_perform_auto_update_downloads_and_replaces_executable(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(auto_update_module, "__version__", "1.0.0")

    fake_exe = tmp_path / "pbkittyconfigstudio-1.0.0-linux-x86_64"
    fake_exe.write_bytes(b"old")
    monkeypatch.setattr(sys, "executable", str(fake_exe))

    monkeypatch.setattr(auto_update_module, "_fetch_latest_tag", lambda: "v2.0.0")
    monkeypatch.setattr(
        auto_update_module,
        "_release_asset_url",
        lambda tag, suffix: "https://example.invalid/asset",
    )
    monkeypatch.setattr(
        auto_update_module,
        "_download",
        lambda url, dest: dest.write_bytes(b"new"),
    )

    ok, message = perform_auto_update()

    assert ok is True
    assert "Updated to version 2.0.0" in message
    assert fake_exe.read_bytes() == b"new"


def test_perform_auto_update_reports_download_failure(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(auto_update_module, "__version__", "1.0.0")

    monkeypatch.setattr(auto_update_module, "_fetch_latest_tag", lambda: "v2.0.0")
    monkeypatch.setattr(
        auto_update_module, "_release_asset_url", lambda tag, suffix: "u"
    )

    def _raise(url, dest):
        raise OSError("disk full")

    monkeypatch.setattr(auto_update_module, "_download", _raise)

    ok, message = perform_auto_update()
    assert ok is False
    assert "update failed" in message


def test_perform_auto_update_reports_when_app_bundle_not_found(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(auto_update_module, "__version__", "1.0.0")

    fake_exe = tmp_path / "somewhere" / "pbkittyconfigstudio"
    fake_exe.parent.mkdir(parents=True)
    fake_exe.write_bytes(b"")
    monkeypatch.setattr(sys, "executable", str(fake_exe))

    monkeypatch.setattr(auto_update_module, "_fetch_latest_tag", lambda: "v2.0.0")
    monkeypatch.setattr(
        auto_update_module, "_release_asset_url", lambda tag, suffix: "u"
    )

    ok, message = perform_auto_update()
    assert ok is False
    assert "could not locate the enclosing .app bundle" in message


# -- per-platform Updater.replace() ---------------------------------------------


def test_windows_updater_replace_swaps_executable_and_cleans_up(tmp_path):
    target = tmp_path / "app.exe"
    target.write_bytes(b"old")
    downloaded = tmp_path / "new.exe"
    downloaded.write_bytes(b"new")

    _WindowsUpdater().replace(target, downloaded)

    assert target.read_bytes() == b"new"
    assert not (tmp_path / "app.exe.old").exists()


def test_windows_updater_replace_restores_original_on_failure(monkeypatch, tmp_path):
    target = tmp_path / "app.exe"
    target.write_bytes(b"old")
    downloaded = tmp_path / "new.exe"
    downloaded.write_bytes(b"new")

    real_replace = auto_update_module.os.replace

    def _flaky_replace(src, dst):
        if Path(src) == downloaded:
            raise OSError("locked")
        return real_replace(src, dst)

    monkeypatch.setattr(auto_update_module.os, "replace", _flaky_replace)

    with pytest.raises(OSError):
        _WindowsUpdater().replace(target, downloaded)

    assert target.read_bytes() == b"old"


def test_windows_updater_replace_ignores_failure_to_delete_old_file(
    monkeypatch, tmp_path
):
    target = tmp_path / "app.exe"
    target.write_bytes(b"old")
    downloaded = tmp_path / "new.exe"
    downloaded.write_bytes(b"new")

    real_unlink = Path.unlink

    def _flaky_unlink(self, missing_ok=False):
        if self.name.endswith(".exe.old") and not missing_ok:
            raise OSError("still in use")
        return real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", _flaky_unlink)

    _WindowsUpdater().replace(target, downloaded)

    assert target.read_bytes() == b"new"
    assert (tmp_path / "app.exe.old").exists()


def test_mac_updater_resolve_target_finds_the_enclosing_app_bundle(tmp_path):
    app_root = tmp_path / "pbkittyconfigstudio-1.0.0-macos-arm64.app"
    executable = app_root / "Contents" / "MacOS" / "pbkittyconfigstudio"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"")

    target, dest_dir = _MacUpdater().resolve_target(executable)

    assert target == app_root
    assert dest_dir == app_root.parent


def test_mac_updater_resolve_target_raises_without_an_app_bundle(tmp_path):
    executable = tmp_path / "somewhere" / "pbkittyconfigstudio"
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b"")

    with pytest.raises(LookupError):
        _MacUpdater().resolve_target(executable)


def test_mac_updater_replace_extracts_zip_and_swaps_app_bundle(tmp_path):
    target = tmp_path / "pbkittyconfigstudio-1.0.0-macos-arm64.app"
    target.mkdir()
    (target / "marker-old").write_text("old")

    new_app = tmp_path / "staging" / "pbkittyconfigstudio-2.0.0-macos-arm64.app"
    (new_app / "Contents").mkdir(parents=True)
    (new_app / "Contents" / "marker-new").write_text("new")

    zip_path = tmp_path / "release.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for path in new_app.rglob("*"):
            zf.write(path, path.relative_to(new_app.parent))

    _MacUpdater().replace(target, zip_path)

    assert (target / "Contents" / "marker-new").is_file()
    assert not (target / "marker-old").exists()
    assert not zip_path.exists()


def test_mac_updater_replace_removes_a_leftover_old_bundle_first(tmp_path):
    target = tmp_path / "pbkittyconfigstudio-1.0.0-macos-arm64.app"
    target.mkdir()
    (target / "marker-old").write_text("old")

    leftover_old = tmp_path / "pbkittyconfigstudio-1.0.0-macos-arm64.app.old"
    leftover_old.mkdir()
    (leftover_old / "stale-marker").write_text("stale")

    new_app = tmp_path / "staging" / "pbkittyconfigstudio-2.0.0-macos-arm64.app"
    (new_app / "Contents").mkdir(parents=True)
    (new_app / "Contents" / "marker-new").write_text("new")

    zip_path = tmp_path / "release.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for path in new_app.rglob("*"):
            zf.write(path, path.relative_to(new_app.parent))

    _MacUpdater().replace(target, zip_path)

    assert (target / "Contents" / "marker-new").is_file()
    assert not leftover_old.exists()


def test_mac_updater_replace_restores_original_on_failure(monkeypatch, tmp_path):
    target = tmp_path / "pbkittyconfigstudio-1.0.0-macos-arm64.app"
    target.mkdir()
    (target / "marker-old").write_text("old")

    new_app = tmp_path / "staging" / "pbkittyconfigstudio-2.0.0-macos-arm64.app"
    (new_app / "Contents").mkdir(parents=True)
    (new_app / "Contents" / "marker-new").write_text("new")

    zip_path = tmp_path / "release.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        for path in new_app.rglob("*"):
            zf.write(path, path.relative_to(new_app.parent))

    monkeypatch.setattr(
        auto_update_module.shutil,
        "move",
        lambda *a, **k: (_ for _ in ()).throw(OSError("locked")),
    )

    with pytest.raises(OSError):
        _MacUpdater().replace(target, zip_path)

    assert (target / "marker-old").is_file()


def test_mac_updater_replace_rejects_a_zip_without_exactly_one_app_bundle(tmp_path):
    target = tmp_path / "pbkittyconfigstudio-1.0.0-macos-arm64.app"
    target.mkdir()

    zip_path = tmp_path / "release.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("not-an-app-bundle/readme.txt", "hello")

    with pytest.raises(RuntimeError):
        _MacUpdater().replace(target, zip_path)
