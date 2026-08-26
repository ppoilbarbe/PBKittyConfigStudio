"""PyInstaller runtime hook — portable fontconfig on Linux.

On Linux, Qt uses fontconfig to locate fonts. The fonts.conf bundled by
PyInstaller contains absolute paths to the conda environment of the build
machine (e.g. /home/runner/…) that do not exist on the target machine.

This hook runs at frozen-app startup, before Qt initialises. It:
  1. Writes a minimal fonts.conf into sys._MEIPASS pointing to the bundled
     fonts (fonts/) and the system fonts (/usr/share/fonts).
  2. Sets FONTCONFIG_FILE so that fontconfig picks up this file.
  3. Points its cache at a writable, per-user directory instead of leaving
     it to fontconfig's own defaults — see the comment below.
  4. Silences stderr around the forced FcInit() re-scan — see the comment
     below for why this is necessary and safe.
"""

import os
import sys

if sys.platform != "linux" or not getattr(sys, "frozen", False):
    pass
else:
    _meipass = sys._MEIPASS
    _fonts_dir = os.path.join(_meipass, "fonts")
    if os.path.isdir(_fonts_dir):
        _conf_path = os.path.join(_meipass, "fonts.conf")
        _xdg_cache = os.environ.get("XDG_CACHE_HOME") or os.path.join(
            os.path.expanduser("~"), ".cache"
        )
        _cache_dir = os.path.join(_xdg_cache, "fontconfig")
        # Include the system fonts.conf so that all rendering settings
        # (anti-aliasing, hinting, subpixel, …) and system fonts are inherited.
        # Only the bundled fonts directory and cache location need to be added
        # explicitly. Without an explicit <cachedir>, fontconfig falls back to
        # its own defaults (typically the root-owned /var/cache/fontconfig,
        # unwritable here) and re-scans every font directory — including
        # read-only, root-owned ones like distro-packaged msttcorefonts — on
        # every single launch instead of reusing a persisted cache, which is
        # what surfaces fontconfig's harmless but noisy "Unable to revert
        # mtime" warning on every run rather than just the first.
        _conf = f"""<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<fontconfig>
  <dir>{_fonts_dir}</dir>
  <cachedir>{_cache_dir}</cachedir>
  <include ignore_missing="yes">/etc/fonts/fonts.conf</include>
</fontconfig>
"""
        with open(_conf_path, "w", encoding="utf-8") as _f:
            _f.write(_conf)
        os.environ["FONTCONFIG_FILE"] = _conf_path

        # Force fontconfig to (re-)initialize with the new FONTCONFIG_FILE.
        # libfontconfig may have already been dlopen'd and self-initialized with
        # its compile-time defaults (hardcoded to the build machine's conda path)
        # before this hook ran.  FcFini() + FcInit() resets it so it re-reads
        # FONTCONFIG_FILE before Qt's QFontDatabase is populated.
        #
        # FcInit() eagerly scans every configured <dir>, including
        # /usr/share/fonts. Read-only, root-owned subdirectories there (e.g.
        # distro-packaged msttcorefonts) can't have their per-directory .uuid
        # cache marker (re)written by fontconfig running as a regular user —
        # a mismatch between our bundled fontconfig's cache format (conda-forge,
        # newer) and the one that originally created that marker (the distro's
        # system fontconfig) makes fontconfig think it needs to. The write
        # fails, and so does fontconfig's attempt to revert the directory's
        # mtime afterwards, which is what prints "Unable to revert mtime" —
        # harmless (fonts in that directory still load correctly; only the
        # cosmetic warning and a per-directory cache write are skipped) but
        # printed on every single launch, since the write can never succeed
        # without ownership of that directory.
        # <cachedir> above avoids needless *full* rescans; it can't avoid this,
        # because the marker lives inside the scanned directory itself, not in
        # <cachedir>. Silencing stderr for this one call is the pragmatic fix.
        try:
            import ctypes

            _fc = ctypes.CDLL("libfontconfig.so.1")
            _fc.FcFini()
            _devnull_fd = os.open(os.devnull, os.O_WRONLY)
            _saved_stderr_fd = os.dup(2)
            try:
                os.dup2(_devnull_fd, 2)
                _fc.FcInit()
            finally:
                os.dup2(_saved_stderr_fd, 2)
                os.close(_saved_stderr_fd)
                os.close(_devnull_fd)
        except OSError:
            pass
