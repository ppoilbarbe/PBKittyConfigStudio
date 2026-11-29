"""Reference HTML for kitty's key names (``config/key_names.json``).

The data is pre-generated at build time by ``schema_builder/build_key_names.py``
directly from kitty's own key-name tables (modifiers and their aliases,
functional keys, named characters). This module only assembles it into the
"Default Bindings…" window's "Key Names" tab, adding a few explanatory notes
taken from kitty's own documentation (``docs/mapping.rst``, "Syntax for
specifying keys").

English only, deliberately: like the rest of that window's content (kitty's
own descriptions), it's kitty's vocabulary — the names themselves are what
has to be typed in ``kitty.conf``, whatever the UI language.
"""

from __future__ import annotations

import functools
import html
import re
from typing import Any

from pb_kitty_config_studio.config import load_key_names

_FUNCTION_KEY_RE = re.compile(r"^f\d+$")

_NAVIGATION = "Navigation and editing keys"
_FUNCTION = "Function keys"
_KEYPAD = "Keypad keys"
_MEDIA = "Media and volume keys"
_MODIFIER_KEYS = "Modifier keys pressed alone"
# Display order of the functional key sections.
_FUNCTIONAL_SECTIONS = (_NAVIGATION, _FUNCTION, _KEYPAD, _MEDIA, _MODIFIER_KEYS)

_FUNCTIONAL_INTROS = {
    _MODIFIER_KEYS: (
        "A modifier key used as the key itself, not as a modifier, e.g."
        " <code>map ctrl+left_super …</code>. Note that the desktop environment"
        " often keeps a lone Super (Windows) key press for itself."
    ),
}

_MODIFIER_NOTES = {
    "kitty": (
        "Stands for the modifiers set by the <code>kitty_mod</code> option"
        " (default: <code>{default}</code>). kitty's own default shortcuts are"
        " defined with it, so changing that option changes them all."
    ),
    "super": "The Windows key on PC keyboards, Command (⌘) on macOS.",
    "alt": "Option (⌥) on macOS.",
}

_MODIFIERS_INTRO = (
    "Combine modifiers and a key with <code>+</code>, e.g."
    " <code>ctrl+shift+t</code>. Modifier names are case-insensitive and do"
    " not distinguish the left and right keys (see “Modifier keys pressed"
    " alone” for that)."
)

_CHARACTERS_INTRO = (
    "A key producing a character is simply named by that character, in lower"
    " case (<code>a</code>, <code>[</code>, <code>)</code>…). These names can"
    " be used instead, for characters that are awkward to type in a mapping."
)

_OTHER_KEYS_HTML = """\
<p><b>Characters</b>: any other key is named by the lowercase Unicode
character it produces, e.g. <code>a</code> for the A key, <code>[</code> for
the left square bracket key. A trailing <code>+</code> is the plus key:
<code>ctrl++</code> is the same as <code>ctrl+plus</code>.</p>
<p><b>XKB key names</b> (Linux only): keys that have no kitty name can be
named by their XKB name, the part after the <code>XKB_KEY_</code> prefix in
<a href="https://github.com/xkbcommon/libxkbcommon/blob/master/include/xkbcommon/xkbcommon-keysyms.h">xkbcommon-keysyms.h</a>,
e.g. <code>XF86AudioPlay</code>. Only for keys not already known to kitty.</p>
<p><b>Raw system key codes</b>: <code>0x</code> followed by the key's native
code in hexadecimal, e.g. <code>map ctrl+0x61 …</code>. Codes depend on the
platform; start kitty with <code>kitty --debug-input</code> and look for
<code>native_code</code> to find one. Such mappings are tried only when no
ordinary mapping matches.</p>
<p><b>Multi-key sequences</b>: separate the key presses with
<code>&gt;</code>, e.g. <code>map ctrl+x&gt;ctrl+s …</code>.</p>"""


def _functional_section(name: str) -> str:
    if _FUNCTION_KEY_RE.match(name):
        return _FUNCTION
    if name.startswith("kp_"):
        return _KEYPAD
    if name.startswith("media_") or name.endswith("_volume"):
        return _MEDIA
    if name.startswith(("left_", "right_", "iso_level")):
        return _MODIFIER_KEYS
    return _NAVIGATION


def _codes(names: list[str]) -> str:
    return ", ".join(f"<code>{html.escape(name)}</code>" for name in names)


# Tables carry only semantic classes — class "grid" on the <table>, "odd"
# / "even" on each data row (numbered from 1) — styled by the browser's
# style sheet (ui/main_window.py's _CollapsibleSectionsBrowser). The parity
# has to be computed here: Qt's rich-text CSS has no :nth-child().
TABLE_CLASS = "grid"


def _table(headers: tuple[str, ...], rows: list[tuple[str, ...]]) -> str:
    """An HTML table; *rows* cells are already HTML."""
    head = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    body = "".join(
        f"<tr class='{'odd' if n % 2 else 'even'}'>"
        + "".join(f"<td>{cell}</td>" for cell in row)
        + "</tr>"
        for n, row in enumerate(rows, start=1)
    )
    return f"<table class='{TABLE_CLASS}'><tr>{head}</tr>{body}</table>"


def _modifiers_section(data: dict[str, Any]) -> str:
    rows = []
    for modifier in data["modifiers"]:
        note = _MODIFIER_NOTES.get(modifier["name"], "")
        note = note.format(default=html.escape(data["kitty_mod_default"]))
        rows.append((_codes([modifier["name"]]), _codes(modifier["aliases"]), note))
    return f"<p>{_MODIFIERS_INTRO}</p>" + _table(("Name", "Aliases", "Notes"), rows)


def _functional_sections(data: dict[str, Any]) -> list[tuple[str, str]]:
    rows_by_section: dict[str, list[tuple[str, ...]]] = {
        title: [] for title in _FUNCTIONAL_SECTIONS
    }
    for key in data["functional_keys"]:
        rows_by_section[_functional_section(key["name"])].append(
            (_codes([key["name"]]), _codes(key["aliases"]))
        )
    sections = []
    for title in _FUNCTIONAL_SECTIONS:
        rows = rows_by_section[title]
        if not rows:
            continue
        intro = _FUNCTIONAL_INTROS.get(title)
        body = f"<p>{intro}</p>" if intro else ""
        sections.append((title, body + _table(("Name", "Aliases"), rows)))
    return sections


def _characters_section(data: dict[str, Any]) -> str:
    rows = []
    for entry in data["character_names"]:
        character = entry["character"]
        shown = (
            "(space)" if character == " " else f"<code>{html.escape(character)}</code>"
        )
        rows.append((_codes(entry["names"]), shown))
    return f"<p>{_CHARACTERS_INTRO}</p>" + _table(("Names", "Character"), rows)


@functools.lru_cache(maxsize=1)
def key_names_sections() -> tuple[tuple[str, str], ...]:
    """Reference of every key name kitty accepts in a mapping, as
    ``(section title, section body HTML)`` pairs: modifiers (including
    ``kitty_mod``), functional keys split into a few families, named
    characters, then the other ways of naming a key. Cached: the data is
    static for the lifetime of the process.
    """
    data = load_key_names()
    return (
        ("Modifiers", _modifiers_section(data)),
        *_functional_sections(data),
        ("Named characters", _characters_section(data)),
        ("Other key names", _OTHER_KEYS_HTML),
    )
