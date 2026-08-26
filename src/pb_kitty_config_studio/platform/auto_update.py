"""Self-update: replace the running executable with the latest GitHub release.

Only meaningful for a PyInstaller-built executable — a source checkout or a
pip/PyPI install has no single running binary to overwrite and is updated
through its own channel (git pull / pip install -U) instead.

Dispatches to the right implementation based on ``sys.platform``:
- Windows  : rename the running .exe aside, move the new build into place
- macOS    : swap the .app bundle directory for the extracted release zip
- Linux    : atomic ``os.replace`` of the single-file executable
"""

from __future__ import annotations

import os
import platform
import shutil
import ssl
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from pb_kitty_config_studio import __version__

_REPO = "ppoilbarbe/PBKittyConfigStudio"
_RELEASES_LATEST_URL = f"https://github.com/{_REPO}/releases/latest"
_TIMEOUT = 30

# Mirrors the arch mapping in PBKittyConfigStudio.spec.
_ARCH_MAP = {
    "x86_64": "x86_64",
    "amd64": "x86_64",  # Windows reports AMD64
    "arm64": "arm64",  # macOS Apple Silicon
    "aarch64": "arm64",  # Linux ARM 64-bit
}


def _arch_tag() -> str:
    machine = platform.machine().lower()
    return _ARCH_MAP.get(machine, machine)


# ---------------------------------------------------------------------------
# Base interface
# ---------------------------------------------------------------------------


class _BaseUpdater:
    os_tag: str

    def asset_suffix(self, arch: str) -> str:
        """Return the release-asset filename suffix for this platform."""
        return f"-{self.os_tag}-{arch}"

    def resolve_target(self, executable: Path) -> tuple[Path, Path]:
        """Return (target, dest_dir): the entry to replace, and the
        directory to download the update into (must be on *target*'s
        filesystem, so the final swap can be an atomic rename)."""
        return executable, executable.parent

    def replace(self, target: Path, downloaded_file: Path) -> None:
        """Replace *target* with *downloaded_file* (consuming it)."""
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Linux — single-file executable
# ---------------------------------------------------------------------------


class _LinuxUpdater(_BaseUpdater):
    os_tag = "linux"

    def replace(self, target: Path, downloaded_file: Path) -> None:
        """Atomic same-filesystem rename — safe even while *target* is the
        running process's own image (POSIX keeps it mapped by inode)."""
        os.chmod(downloaded_file, target.stat().st_mode)
        os.replace(downloaded_file, target)


# ---------------------------------------------------------------------------
# Windows — single-file executable
# ---------------------------------------------------------------------------


class _WindowsUpdater(_BaseUpdater):
    os_tag = "windows"

    def asset_suffix(self, arch: str) -> str:
        return f"-{self.os_tag}-{arch}.exe"

    def replace(self, target: Path, downloaded_file: Path) -> None:
        """Windows refuses to overwrite the bytes of a running .exe, but
        renaming it aside is permitted (the loader keeps its handle to the
        renamed file). Move the new build into place, then best-effort
        delete the old one."""
        old = Path(str(target) + ".old")
        old.unlink(missing_ok=True)
        os.replace(target, old)
        try:
            os.replace(downloaded_file, target)
        except OSError:
            os.replace(old, target)  # restore on failure
            raise
        try:
            old.unlink()
        except OSError:
            pass  # leftover .old file — harmless, cleaned up on a later update


# ---------------------------------------------------------------------------
# macOS — .app bundle
# ---------------------------------------------------------------------------


class _MacUpdater(_BaseUpdater):
    os_tag = "macos"

    def asset_suffix(self, arch: str) -> str:
        # The .app bundle is a directory; the release job zips it for upload.
        return f"-{self.os_tag}-{arch}.zip"

    def resolve_target(self, executable: Path) -> tuple[Path, Path]:
        app_root = self._app_root(executable)
        if app_root is None:
            raise LookupError("could not locate the enclosing .app bundle")
        return app_root, app_root.parent

    def _app_root(self, executable: Path) -> Path | None:
        """Walk up from the running executable to find the enclosing .app
        bundle."""
        for parent in executable.parents:
            if parent.suffix == ".app":
                return parent
        return None

    def replace(self, target: Path, downloaded_file: Path) -> None:
        """Extract the downloaded .zip (a zipped .app bundle) and swap it in
        for *target*."""
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp_dir:
            with zipfile.ZipFile(downloaded_file) as zf:
                zf.extractall(tmp_dir)
            candidates = list(Path(tmp_dir).glob("*.app"))
            if len(candidates) != 1:
                raise RuntimeError(
                    "expected exactly one .app bundle in the release archive, "
                    f"found {len(candidates)}"
                )
            new_app = candidates[0]
            old = Path(str(target) + ".old")
            if old.exists():
                shutil.rmtree(old)
            os.replace(target, old)
            try:
                shutil.move(str(new_app), str(target))
            except OSError:
                os.replace(old, target)  # restore on failure
                raise
            shutil.rmtree(old, ignore_errors=True)
        downloaded_file.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def _updater_for_platform() -> _BaseUpdater:
    if sys.platform == "win32":
        return _WindowsUpdater()
    if sys.platform == "darwin":
        return _MacUpdater()
    return _LinuxUpdater()


# ---------------------------------------------------------------------------
# GitHub release fetching
# ---------------------------------------------------------------------------


def _ssl_context() -> ssl.SSLContext | None:
    """Pin certificate verification to the bundled CA bundle when frozen.

    A frozen executable's default CA bundle path
    (``ssl.get_default_verify_paths().cafile``) is hardcoded at OpenSSL
    compile time into the build machine's conda environment (e.g.
    ``.../envs/default/ssl/cert.pem``); that path doesn't exist on any other
    machine, and without ``SSL_CERT_FILE``/``SSL_CERT_DIR`` set there either,
    certificate verification has nothing to validate against and fails.
    certifi's ``cacert.pem`` is bundled as a data file (see
    ``PBKittyConfigStudio.spec``) so verification works regardless of the
    target machine's own CA store. Returns None outside a frozen build (or if
    the bundle is missing), letting ``urlopen`` fall back to its own default.
    """
    if not getattr(sys, "frozen", False):
        return None
    cafile = Path(getattr(sys, "_MEIPASS", "")) / "cacert.pem"
    if not cafile.is_file():
        return None
    return ssl.create_default_context(cafile=str(cafile))


def _fetch_latest_tag() -> str:
    """Resolve the latest release's tag without calling the GitHub API.

    ``api.github.com`` caps anonymous requests at 60/hour, shared across
    everyone behind the same source IP (a NAT'd office network, a shared
    CI runner, ...) — trivial to exhaust with occasional --auto-update
    checks from several installs, and there's no per-user token to raise
    it for a consumer desktop app. ``github.com/<repo>/releases/latest``
    isn't subject to that limit: it 302-redirects to
    ``github.com/<repo>/releases/tag/<tag>``, and a HEAD request is enough
    to read the resolved tag off the final URL without downloading the
    release page itself.
    """
    req = urllib.request.Request(_RELEASES_LATEST_URL, method="HEAD")
    with urllib.request.urlopen(  # noqa: S310
        req, timeout=_TIMEOUT, context=_ssl_context()
    ) as resp:
        final_url = resp.geturl()
    return final_url.rstrip("/").rsplit("/", 1)[-1]


# Tried in order against release asset names. A list (rather than a single
# prefix) so a future rename can add its new prefix ahead of this one without
# breaking updates for installs still running the older name — see
# PBKittyConfigStudio.spec for how the current prefix is derived.
_ASSET_PREFIXES = ("pbkittyconfigstudio-",)


def _release_asset_url(tag: str, suffix: str) -> str | None:
    """Return the direct download URL for this platform's asset in *tag*'s
    release, or None if no configured prefix has a matching file.

    Release assets are downloadable at a predictable
    ``github.com/<repo>/releases/download/<tag>/<name>`` URL, so — like
    ``_fetch_latest_tag`` — this probes github.com directly (HEAD, to avoid
    downloading the asset itself just to check it exists) instead of
    listing assets via the api.github.com JSON endpoint.
    """
    version = tag.lstrip("v")
    for prefix in _ASSET_PREFIXES:
        name = f"{prefix}{version}{suffix}"
        url = f"https://github.com/{_REPO}/releases/download/{tag}/{name}"
        req = urllib.request.Request(url, method="HEAD")
        try:
            with urllib.request.urlopen(  # noqa: S310
                req, timeout=_TIMEOUT, context=_ssl_context()
            ):
                return url
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
    return None


def _download(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"Accept": "application/octet-stream"})
    with (
        urllib.request.urlopen(  # noqa: S310
            req, timeout=_TIMEOUT, context=_ssl_context()
        ) as resp,
        open(dest, "wb") as f,
    ):
        shutil.copyfileobj(resp, f)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def perform_auto_update() -> tuple[bool, str]:
    """Replace the running executable with the latest GitHub release build.

    Returns (ok, message).
    """
    if not getattr(sys, "frozen", False):
        return False, (
            "error: --auto-update is only available in PyInstaller-built "
            "executables (not source or pip/PyPI installs)"
        )

    updater = _updater_for_platform()
    arch = _arch_tag()
    suffix = updater.asset_suffix(arch)

    try:
        tag = _fetch_latest_tag()
        asset_url = _release_asset_url(tag, suffix)
    except (OSError, urllib.error.URLError) as exc:
        return False, f"error: could not reach GitHub: {exc}"

    if asset_url is None:
        return False, (
            f"error: no release asset found for this platform ({updater.os_tag}-{arch})"
        )

    version = tag.lstrip("v")
    if version and version == __version__:
        return True, f"Already running the latest version ({__version__})."

    executable = Path(sys.executable).resolve()
    try:
        target, dest_dir = updater.resolve_target(executable)
    except LookupError as exc:
        return False, f"error: {exc}"

    tmp_path: Path | None = None
    try:
        fd, tmp_name = tempfile.mkstemp(
            dir=dest_dir, prefix=".pbkittyconfigstudio-update-"
        )
        os.close(fd)
        tmp_path = Path(tmp_name)
        _download(asset_url, tmp_path)
        updater.replace(target, tmp_path)
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        return False, f"error: update failed: {exc}"

    new_version = version or "latest"
    return True, (
        f"Updated to version {new_version}. Restart PBKittyConfigStudio to use it."
    )
