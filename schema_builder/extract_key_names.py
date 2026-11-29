"""Turn kitty's own key-name tables into a JSON-friendly skeleton for
``config/key_names.json`` — see ``build_key_names.py``.

Pure by design (no kitty import): takes plain data already extracted from
kitty's modules as parameters, so it's testable without a built
``kitty_source`` the same way ``extract_actions.py`` is (see ``CODING.md``'s
"Testing schema_builder" section).
"""

from __future__ import annotations

from typing import Any


def _aliases_of(target: str, aliases: dict[str, str]) -> list[str]:
    """Every alias (lower-cased, sorted) kitty maps to *target*."""
    return sorted(alias.lower() for alias, value in aliases.items() if value == target)


def build_key_names_skeleton(
    modifier_bits: dict[str, int],
    modifier_aliases: dict[str, str],
    kitty_mod_default: str,
    functional_key_names: list[str],
    functional_key_aliases: dict[str, str],
    character_key_aliases: dict[str, str],
) -> dict[str, Any]:
    """Return ``{"modifiers", "kitty_mod_default", "functional_keys",
    "character_names"}``.

    *modifier_bits* maps kitty's modifier names, upper-case and without
    their ``GLFW_MOD_`` prefix (``"SHIFT"``, ``"KITTY"``…), to their bit
    value — modifiers are emitted in bit order, i.e. kitty's own order.
    *modifier_aliases* is kitty's ``kitty.options.utils.mod_map`` (alias →
    canonical upper-case name, e.g. ``"CTRL": "CONTROL"``).

    *kitty_mod_default* is the ``kitty_mod`` option's default value
    (``"ctrl+shift"``): the ``kitty`` modifier (alias ``kitty_mod``) stands
    for whatever that option is set to.

    *functional_key_names* is ``gen.key_constants.functional_key_names``
    (lower-case, kitty's own order); *functional_key_aliases* is
    ``kitty.key_names.functional_key_name_aliases`` (upper-case alias →
    upper-case name, e.g. ``"ESC": "ESCAPE"``).

    *character_key_aliases* is ``kitty.key_names.character_key_name_aliases``
    (upper-case name → the character it stands for, e.g. ``"PLUS": "+"``);
    names are grouped per character, characters kept in kitty's own order.
    """
    modifiers = [
        {"name": name.lower(), "aliases": _aliases_of(name, modifier_aliases)}
        for name, _bit in sorted(modifier_bits.items(), key=lambda item: item[1])
    ]
    functional_keys = [
        {"name": name, "aliases": _aliases_of(name.upper(), functional_key_aliases)}
        for name in functional_key_names
    ]
    names_by_character: dict[str, list[str]] = {}
    for name, character in character_key_aliases.items():
        names_by_character.setdefault(character, []).append(name.lower())
    character_names = [
        {"character": character, "names": sorted(names)}
        for character, names in names_by_character.items()
    ]
    return {
        "modifiers": modifiers,
        "kitty_mod_default": kitty_mod_default,
        "functional_keys": functional_keys,
        "character_names": character_names,
    }
