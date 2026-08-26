"""Reading, editing and reloading kitty's own ``kitty.conf``.

kitty.conf is a flat ``key value`` text format (one setting per line, ``#``
starts a comment). We never attempt a full parse/re-serialize of the file:
like the original Node.js prototype this project is based on, each setting
is located and rewritten with a targeted regex so that the rest of the file
— comments, unrelated directives, ``include`` lines — is left untouched.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any

_log = logging.getLogger(__name__)


def default_config_path() -> Path:
    """Return the path kitty itself would use for ``kitty.conf``.

    Mirrors kitty's own search order (see kitty's ``config.py``):
    ``KITTY_CONFIG_DIRECTORY`` first, then the platform's XDG-style config
    directory, i.e. ``$XDG_CONFIG_HOME/kitty`` (or ``~/.config/kitty`` on
    Linux/macOS) and ``%APPDATA%\\kitty`` on Windows.
    """
    override = os.environ.get("KITTY_CONFIG_DIRECTORY")
    if override:
        return Path(override) / "kitty.conf"

    if os.name == "nt":
        base = os.environ.get("APPDATA")
        config_dir = Path(base) if base else Path.home() / "AppData" / "Roaming"
    else:
        base = os.environ.get("XDG_CONFIG_HOME")
        config_dir = Path(base) if base else Path.home() / ".config"

    return config_dir / "kitty" / "kitty.conf"


def _line_regex_for(key: str) -> re.Pattern[str]:
    """Match a single active *or* commented-out line for *key* — used to
    locate the (first) line to rewrite in place when saving.

    The value part is optional: kitty's own generated example config marks
    an unset setting with a bare ``# key`` line and nothing after it — e.g.
    ``# symbol_map`` for a repeatable setting with no configured value (the
    actual example/syntax lives in separate ``#:`` documentation lines,
    which this pattern deliberately does not match — see
    ``_all_lines_regex_for``). Requiring whitespace-or-end-of-line right
    after the key (not just "zero or more whitespace") keeps a short key
    from matching as a prefix of a longer one, e.g. ``font`` vs.
    ``font_size``.
    """
    return re.compile(rf"^[ \t]*#?[ \t]*{re.escape(key)}(?:[ \t]+.*)?$", re.MULTILINE)


def _all_lines_regex_for(key: str) -> re.Pattern[str]:
    """Match *every* active-or-commented line for *key*, each including its
    trailing newline — used to remove all occurrences of a multi-value
    setting before rewriting the full set. Same optional bare-``# key``
    allowance as ``_line_regex_for`` (see there for why).
    """
    return re.compile(rf"^[ \t]*#?[ \t]*{re.escape(key)}(?:[ \t]+.*)?\n?", re.MULTILINE)


def _active_regex_for(key: str) -> re.Pattern[str]:
    """Match only an active (non-commented) line — used when reading the
    current value, so a commented-out setting counts as unset.
    """
    return re.compile(rf"^[ \t]*{re.escape(key)}[ \t]+(.*)$", re.MULTILINE)


def read_raw(path: Path) -> str:
    """Return the file's contents, or "" if it does not exist yet."""
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def parse_config(
    config_text: str, schema: dict[str, Any]
) -> dict[str, str | list[str]]:
    """Extract the current value of every schema setting from *config_text*.

    A single-value setting absent from the file (or only present
    commented-out) falls back to its schema default (a string). A
    multi-value setting (``setting["multi"]`` is true, e.g. ``font_features``,
    ``modify_font``) returns the list of every active line's value, in file
    order — or the schema's declared default values if none are active.
    """
    from pb_kitty_config_studio.config import iter_settings

    result: dict[str, str | list[str]] = {}
    for _group_path, _group, key, setting in iter_settings(schema):
        if setting.get("multi"):
            matches = [
                m.group(1).strip() for m in _active_regex_for(key).finditer(config_text)
            ]
            result[key] = matches or [
                d["value"]
                for d in setting.get("defaults", [])
                if d.get("add_to_default")
            ]
        else:
            match = _active_regex_for(key).search(config_text)
            result[key] = match.group(1).strip() if match else str(setting["default"])
    return result


def is_default_value(value: str | list[str], setting: dict[str, Any]) -> bool:
    """True if *value* equals the setting's schema default.

    For a multi-value setting, *value* is either a single line's worth of
    text (checked against the set of declared default values — used by
    ``apply_settings``, deciding one line at a time) or the *whole* current
    list of values (checked against the whole default set — used by the UI,
    badging a row as "unchanged" from ``widget.value()``).
    """
    if setting.get("multi"):
        default_values = {
            d["value"] for d in setting.get("defaults", []) if d.get("add_to_default")
        }
        if isinstance(value, list):
            return set(value) == default_values
        return value in default_values
    return _scalars_equal(value, setting["default"])


def values_equal(a: str | list[str], b: str | list[str]) -> bool:
    """True if *a* and *b* — both in ``widget.value()`` shape for the same
    setting — represent the same value. Used to detect an in-memory edit
    against the value last read from (or written to) disk, independently
    of the setting's schema default.
    """
    if isinstance(a, list) or isinstance(b, list):
        return list(a) == list(b)
    return _scalars_equal(a, b)


def default_value(setting: dict[str, Any]) -> str | list[str]:
    """Return *setting*'s schema default, in the same shape ``widget.value()``
    returns (a list for a multi-value setting, a string otherwise) — used to
    reset a row's widget to its default.
    """
    if setting.get("multi"):
        return [
            d["value"] for d in setting.get("defaults", []) if d.get("add_to_default")
        ]
    return str(setting["default"])


def _scalars_equal(value: Any, default: Any) -> bool:
    """Compare as numbers when both sides parse as one (a spin box may
    format "1.5" as "1.50", which is still the default), else as stripped
    strings.
    """
    try:
        return float(value) == float(default)
    except (TypeError, ValueError):
        return str(value).strip() == str(default).strip()


def apply_settings(
    config_text: str, settings: dict[str, str | list[str]], schema: dict[str, Any]
) -> str:
    """Return *config_text* with every setting in *settings* applied.

    Lines for a key are rewritten in place at their first existing
    occurrence (multi-value settings: all existing occurrences are removed
    and the full current set re-inserted there); a key with no existing
    line is appended at the end, in schema order. A value equal to the
    setting's schema default is written as a commented-out line (documents
    it without forcing it), any other value as an active line.
    """
    from pb_kitty_config_studio.config import iter_settings

    ordered_settings = [
        (key, setting)
        for _gp, _g, key, setting in iter_settings(schema)
        if key in settings
    ]

    for key, setting in ordered_settings:
        value = settings[key]
        values = value if isinstance(value, list) else [value]
        lines = [
            f"{'# ' if is_default_value(v, setting) else ''}{key} {v}" for v in values
        ] or [f"# {key}"]
        replacement = "\n".join(lines)

        if setting.get("multi"):
            all_regex = _all_lines_regex_for(key)
            first_match = all_regex.search(config_text)
            if first_match:
                config_text = (
                    config_text[: first_match.start()]
                    + replacement
                    + "\n"
                    + all_regex.sub("", config_text[first_match.end() :], count=0)
                )
            else:
                config_text += f"\n{replacement}"
        else:
            regex = _line_regex_for(key)
            if regex.search(config_text):
                config_text = regex.sub(replacement, config_text, count=1)
            else:
                config_text += f"\n{replacement}"
    return config_text.strip() + "\n"


def backup(path: Path) -> Path | None:
    """Copy *path* to a timestamped sibling before it gets overwritten.

    Returns the backup path, or None if *path* did not exist yet (nothing
    to back up).
    """
    if not path.is_file():
        return None
    stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    backup_path = path.with_name(f"{path.name}.bak_{stamp}")
    shutil.copyfile(path, backup_path)
    _log.info("Backup created: %s", backup_path)
    return backup_path


def write_config(path: Path, config_text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(config_text, encoding="utf-8")


def reload_kitty() -> bool:
    """Best-effort hot-reload: send SIGUSR1 to every running kitty process.

    Returns True if the signal command ran without error. Failure (e.g. no
    kitty running, or ``pkill`` missing on this platform) is not fatal —
    the config file has already been saved either way.

    ``-x`` requires an *exact* match of the process name: without it,
    ``pkill``'s default substring match against ``kitty`` also matches our
    own process — a PyInstaller build's process name is its executable name
    truncated to 15 characters, and ``pbkittyconfigstudio`` truncates to
    ``pbkittyconfigst``, which itself contains ``kitty``. SIGUSR1's default
    disposition is to terminate the process, so without ``-x`` this call
    kills PBKittyConfigStudio itself instead of (or as well as) reloading
    kitty.
    """
    if os.name == "nt":
        return False
    try:
        subprocess.run(
            ["pkill", "-USR1", "-x", "kitty"],
            check=True,
            capture_output=True,
            timeout=5,
        )
        return True
    except (subprocess.SubprocessError, FileNotFoundError, OSError) as exc:
        _log.debug("Could not signal kitty for reload: %s", exc)
        return False


def kitty_available() -> bool:
    """True if a ``kitty`` executable can be found on ``PATH``."""
    return shutil.which("kitty") is not None


def generate_default_config(timeout: float = 10.0) -> str:
    """Return kitty's own pristine, fully-commented example ``kitty.conf``.

    kitty writes this template itself the first time it needs to edit a
    config file that doesn't exist yet — the same thing that happens when
    the user presses Ctrl+Shift+F2 inside kitty. There is no library call
    or CLI flag that produces it directly, so this launches a throwaway
    kitty instance pointed at an empty, temporary config directory,
    triggers that same ``edit_config_file`` action over kitty's
    remote-control protocol, and reads back what it wrote. ``EDITOR`` is
    pointed at a no-op so the editor kitty opens exits immediately without
    touching the freshly-written file.

    Raises FileNotFoundError if kitty isn't installed, and RuntimeError if
    it doesn't play along within *timeout* seconds.
    """
    if not kitty_available():
        raise FileNotFoundError("kitty executable not found on PATH")
    noop_editor = shutil.which("true") or "/bin/true"

    with tempfile.TemporaryDirectory(prefix="pbkittyconfigstudio-") as tmp:
        conf_dir = Path(tmp) / "config"
        conf_dir.mkdir()
        socket_path = Path(tmp) / "kitty.sock"
        env = os.environ | {
            "KITTY_CONFIG_DIRECTORY": str(conf_dir),
            "EDITOR": noop_editor,
        }

        kitty = subprocess.Popen(
            [
                "kitty",
                "--start-as",
                "minimized",
                "--listen-on",
                f"unix:{socket_path}",
                "-o",
                "allow_remote_control=yes",
            ],
            env=env,
        )
        try:
            deadline = time.monotonic() + timeout
            while not socket_path.exists():
                if time.monotonic() > deadline:
                    raise RuntimeError(
                        "kitty did not create its control socket in time"
                    )
                time.sleep(0.05)

            subprocess.run(
                [
                    "kitty",
                    "@",
                    "--to",
                    f"unix:{socket_path}",
                    "action",
                    "edit_config_file",
                ],
                check=True,
                capture_output=True,
                timeout=timeout,
            )
        finally:
            kitty.terminate()
            try:
                kitty.wait(timeout=5)
            except subprocess.TimeoutExpired:
                kitty.kill()
                kitty.wait(timeout=5)

        generated = conf_dir / "kitty.conf"
        if not generated.is_file():
            raise RuntimeError("kitty did not write a kitty.conf")
        return generated.read_text(encoding="utf-8")
