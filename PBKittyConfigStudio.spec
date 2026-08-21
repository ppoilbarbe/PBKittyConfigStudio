# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for PBKittyConfigStudio.

The output name embeds the version and the target platform so that builds
for different systems can coexist in the same directory:

  Linux   → dist/PBKittyConfigStudio-<version>-linux-x86_64
  Windows → dist/PBKittyConfigStudio-<version>-windows-x86_64.exe
  macOS   → dist/PBKittyConfigStudio-<version>-macos-arm64.app

Build with:  make dist
"""

import os
import platform
import sys
import tomllib
from pathlib import Path

# ---------------------------------------------------------------------------
# Version — from PB_KITTY_CONFIG_STUDIO_VERSION env var (set by `make dist`
# via tools/git_version.sh), falling back to pyproject.toml for direct
# `pyinstaller PBKittyConfigStudio.spec` invocations.
# ---------------------------------------------------------------------------

_version = os.environ.get("PB_KITTY_CONFIG_STUDIO_VERSION")
if not _version:
    with open("pyproject.toml", "rb") as _f:
        _version = tomllib.load(_f)["project"]["version"]

# ---------------------------------------------------------------------------
# Platform tag  (OS-arch, e.g. linux-x86_64, windows-x86_64, macos-arm64)
# ---------------------------------------------------------------------------

_machine = platform.machine().lower()
_arch = {
    "x86_64": "x86_64",
    "amd64":  "x86_64",   # Windows reports AMD64
    "arm64":  "arm64",    # macOS Apple Silicon
    "aarch64":"arm64",    # Linux ARM 64-bit
}.get(_machine, _machine)

if sys.platform == "linux":
    _os = "linux"
elif sys.platform == "win32":
    _os = "windows"
elif sys.platform == "darwin":
    _os = "macos"
else:
    _os = sys.platform

_artifact_name = f"PBKittyConfigStudio-{_version}-{_os}-{_arch}"

# ---------------------------------------------------------------------------
# Data files to bundle
# ---------------------------------------------------------------------------

# Compiled gettext catalogues (.mo). Source layout:
#   src/pb_kitty_config_studio/locale/<lang>/LC_MESSAGES/pb_kitty_config_studio.mo
_locale_root = Path("src/pb_kitty_config_studio/locale")
_datas = [
    (str(mo), f"pb_kitty_config_studio/locale/{mo.parts[-3]}/LC_MESSAGES")
    for mo in sorted(_locale_root.glob("*/LC_MESSAGES/pb_kitty_config_studio.mo"))
]

# The bundled app icon, plus the settings schema — a JSON data file
# (config/schema.json), not part of the package's code, so it needs an
# explicit data entry.
_datas += [
    ("src/pb_kitty_config_studio/resources", "pb_kitty_config_studio/resources"),
    (
        "src/pb_kitty_config_studio/config/schema.json",
        "pb_kitty_config_studio/config",
    ),
]

# The executable/app-bundle icon shown by the OS (Windows Explorer, macOS
# Finder/Dock) — distinct from the in-app icons above, which PyInstaller
# doesn't touch. Only passed to EXE/BUNDLE on the platform that uses it.
_windows_icon = "src/pb_kitty_config_studio/resources/pbkittyconfigstudio.ico"
_macos_icon = "src/pb_kitty_config_studio/resources/pbkittyconfigstudio.icns"

# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

a = Analysis(
    ["src/pb_kitty_config_studio/__main__.py"],
    # Needed so that `import pb_kitty_config_studio` resolves against the src
    # tree even without an editable install in the build environment.
    pathex=["src"],
    datas=_datas,
    hiddenimports=[],
    hookspath=[],
    excludes=["tkinter", "unittest"],
    noarchive=False,
)

pyz = PYZ(a.pure)

# ---------------------------------------------------------------------------
# Platform-specific packaging
# ---------------------------------------------------------------------------

if sys.platform == "darwin":
    # macOS: directory-based .app bundle (Apple convention).
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name=_artifact_name,
        console=False,
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        name=_artifact_name,
    )
    BUNDLE(
        coll,
        name=f"{_artifact_name}.app",
        icon=_macos_icon,
        bundle_identifier="net.cardolan.pbkittyconfigstudio",
        info_plist={
            "NSHighResolutionCapable": True,
            "CFBundleShortVersionString": _version,
            "CFBundleName": "PBKittyConfigStudio",
        },
    )

else:
    # Linux / Windows: single self-contained file.
    EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        name=_artifact_name,
        # No console window on Windows; harmless on Linux.
        console=False,
        # PyInstaller only knows how to embed a Windows .ico; there's no
        # equivalent convention for a bare Linux ELF binary.
        icon=_windows_icon if sys.platform == "win32" else None,
    )
