# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for PBKittyConfigStudio.

The output name embeds the version and the target platform so that builds
for different systems can coexist in the same directory:

  Linux   → dist/pbkittyconfigstudio-<version>-linux-x86_64
  Windows → dist/pbkittyconfigstudio-<version>-windows-x86_64.exe
  macOS   → dist/pbkittyconfigstudio-<version>-macos-arm64.app

Build with:  make dist
"""

import os
import platform
import sys
import tomllib
from pathlib import Path

import certifi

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

_artifact_name = f"pbkittyconfigstudio-{_version}-{_os}-{_arch}"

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

# The bundled app icon, plus the schema_builder-generated data files
# (config/schema.json, config/actions.json, config/key_names.json,
# config/kitty_default.conf, config/kitty_version.json), not part of the package's code, so they need
# explicit data entries.
_datas += [
    ("src/pb_kitty_config_studio/resources", "pb_kitty_config_studio/resources"),
    (
        "src/pb_kitty_config_studio/config/schema.json",
        "pb_kitty_config_studio/config",
    ),
    (
        "src/pb_kitty_config_studio/config/actions.json",
        "pb_kitty_config_studio/config",
    ),
    (
        "src/pb_kitty_config_studio/config/key_names.json",
        "pb_kitty_config_studio/config",
    ),
    (
        "src/pb_kitty_config_studio/config/kitty_default.conf",
        "pb_kitty_config_studio/config",
    ),
    (
        "src/pb_kitty_config_studio/config/kitty_version.json",
        "pb_kitty_config_studio/config",
    ),
]

# The executable/app-bundle icon shown by the OS (Windows Explorer, macOS
# Finder/Dock) — distinct from the in-app icons above, which PyInstaller
# doesn't touch. Only passed to EXE/BUNDLE on the platform that uses it.
_windows_icon = "src/pb_kitty_config_studio/resources/pbkittyconfigstudio.ico"
_macos_icon = "src/pb_kitty_config_studio/resources/pbkittyconfigstudio.icns"

# On Linux, PyInstaller's automatic shared-library resolution for the
# `_ssl`/`_hashlib` extensions has been observed to pick up the *system*
# libssl.so.3/libcrypto.so.3 (e.g. /usr/lib/x86_64-linux-gnu, registered in
# ldconfig's cache) instead of the pixi/conda environment's own copy that
# Python was actually built against (only reachable via `_ssl`'s RPATH, not
# ldconfig) — silently bundling an older OpenSSL that's missing symbol
# versions the extension needs, breaking every HTTPS request (urllib falls
# back to "unknown url type: https" once `import ssl` fails). Force the
# environment's own libraries in explicitly so they take precedence.
_binaries = []
if sys.platform == "linux":
    _conda_lib_dir = Path(sys.base_prefix) / "lib"
    _binaries = [
        (str(_conda_lib_dir / name), ".")
        for name in ("libssl.so.3", "libcrypto.so.3")
        if (_conda_lib_dir / name).is_file()
    ]

# Conda fonts: bundled to guarantee identical rendering across machines.
# On Linux, fontconfig resolves fonts via absolute paths written into fonts.conf
# at build time; those paths do not exist on the target machine.
# The runtime hook hooks/pyi_rth_fonts.py generates a portable fonts.conf at startup.
_conda_fonts = Path(sys.base_prefix) / "fonts"
if _conda_fonts.is_dir():
    _datas += [(str(_conda_fonts), "fonts")]

# CA bundle for --auto-update's HTTPS requests: ssl.get_default_verify_paths()
# resolves to a cafile path hardcoded into the conda environment's OpenSSL at
# compile time (e.g. .../envs/default/ssl/cert.pem), which only exists on the
# build machine — on any other machine, with no SSL_CERT_FILE/SSL_CERT_DIR set
# either, certificate verification has nothing to validate against and fails.
# certifi's cacert.pem is bundled and used explicitly instead (see
# platform/auto_update.py) so verification doesn't depend on the target
# machine's own CA store.
_datas += [(certifi.where(), ".")]

# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

a = Analysis(
    ["src/pb_kitty_config_studio/__main__.py"],
    # Needed so that `import pb_kitty_config_studio` resolves against the src
    # tree even without an editable install in the build environment.
    pathex=["src"],
    datas=_datas,
    binaries=_binaries,
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=["hooks/pyi_rth_fonts.py"],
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
