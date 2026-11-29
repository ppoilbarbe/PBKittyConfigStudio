from extract_key_names import build_key_names_skeleton


def _build(**overrides):
    args = {
        "modifier_bits": {"KITTY": 256, "SHIFT": 1, "CONTROL": 4},
        "modifier_aliases": {"CTRL": "CONTROL", "⌃": "CONTROL", "KITTY_MOD": "KITTY"},
        "kitty_mod_default": "ctrl+shift",
        "functional_key_names": ["escape", "page_up", "f1"],
        "functional_key_aliases": {"ESC": "ESCAPE", "PGUP": "PAGE_UP"},
        "character_key_aliases": {"PLUS": "+", "SPACE": " ", "SPC": " "},
    }
    args.update(overrides)
    return build_key_names_skeleton(**args)


def test_modifiers_come_in_bit_order_with_lowercase_aliases():
    assert _build()["modifiers"] == [
        {"name": "shift", "aliases": []},
        {"name": "control", "aliases": ["ctrl", "⌃"]},
        {"name": "kitty", "aliases": ["kitty_mod"]},
    ]


def test_kitty_mod_default_is_passed_through():
    assert _build()["kitty_mod_default"] == "ctrl+shift"


def test_functional_keys_keep_kitty_order_with_their_aliases():
    assert _build()["functional_keys"] == [
        {"name": "escape", "aliases": ["esc"]},
        {"name": "page_up", "aliases": ["pgup"]},
        {"name": "f1", "aliases": []},
    ]


def test_character_names_are_grouped_per_character():
    assert _build()["character_names"] == [
        {"character": "+", "names": ["plus"]},
        {"character": " ", "names": ["space", "spc"]},
    ]
