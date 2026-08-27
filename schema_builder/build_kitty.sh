#!/usr/bin/env bash
# Clone/update kitty's own source tree into ./kitty_source, build the
# kitty.fast_data_types C extension it needs (only if not already built),
# then extract the configuration-option skeleton via build_schema.py.
#
# Why a build is needed at all: kitty.options.definition (which declares
# every kitty.conf setting) imports kitty.options.utils, which imports
# kitty.fast_data_types — a single compiled extension bundling kitty's
# whole low-level engine (terminal parsing, font rasterizing, rendering...).
# There is no way to import kitty's option definitions without it.
#
# Building it means running kitty's own build tool
# (`go run bypy/devenv.go build`, i.e. `./dev.sh build`), which needs a C
# compiler, Go >= the version pinned in kitty_source/go.mod (usually newer
# than distro package managers ship), and, on Linux, X11 + DBus + a few
# other development libraries.
#
# This script gets Go and those libraries from conda-forge, via the
# dedicated pixi environment declared in pixi.toml next to this script —
# no sudo / system-wide install needed. It reuses the *system* C compiler
# for linking: kitty downloads its own recent-glibc-linked Python as part
# of its build, and conda-forge's own gcc/ld target an older glibc that
# can't link against it.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KITTY_SRC="$HERE/kitty_source"
REPO_URL="https://github.com/kovidgoyal/kitty.git"

if [ ! -d "$KITTY_SRC/.git" ]; then
    echo "Cloning kitty into $KITTY_SRC ..."
    git clone --depth 1 "$REPO_URL" "$KITTY_SRC"
else
    echo "Updating $KITTY_SRC ..."
    git -C "$KITTY_SRC" pull --ff-only
fi

ALREADY_BUILT=$(find "$KITTY_SRC/kitty" -maxdepth 1 -name "fast_data_types*.so" 2>/dev/null | head -1)
if [ -n "$ALREADY_BUILT" ] && [ "${FORCE_REBUILD:-0}" != "1" ]; then
    echo "kitty.fast_data_types already built ($ALREADY_BUILT) — skipping build."
    echo "(Set FORCE_REBUILD=1 to rebuild anyway, e.g. after the pull above changed something.)"
else
    echo "Building kitty from source (downloads prebuilt dependencies + Go modules on first run, a few minutes)..."

    PIXI="$(command -v pixi || echo "$HOME/.pixi/bin/pixi")"
    if [ ! -x "$PIXI" ]; then
        echo "pixi not found — installing..." >&2
        curl -fsSL https://pixi.sh/install.sh | sh
        PIXI="$HOME/.pixi/bin/pixi"
    fi

    (cd "$HERE" && "$PIXI" install)

    (
        cd "$HERE"
        "$PIXI" run -- bash -c '
            set -euo pipefail
            PREFIX="$(dirname "$(dirname "$(command -v go)")")"
            export PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig:$PREFIX/share/pkgconfig"
            export LIBRARY_PATH="$PREFIX/lib"
            export LD_LIBRARY_PATH="$PREFIX/lib"
            export CPATH="$PREFIX/include"
            export CC=gcc
            export CXX=g++
            cd "'"$KITTY_SRC"'"
            go run bypy/devenv.go build
        '
    )
fi

echo
echo "Extracting the configuration option skeleton..."
python3 "$HERE/build_schema.py" "$@"

echo
echo "Extracting the action registry..."
python3 "$HERE/build_actions.py"

echo
echo "Extracting the default configuration and kitty version..."
python3 "$HERE/build_default_config.py"
