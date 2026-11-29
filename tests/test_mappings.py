from pathlib import Path

import pytest

from pb_kitty_config_studio.core import kitty_conf, mappings
from pb_kitty_config_studio.core.mappings import KeyMapping, MouseMapping

_FIXTURES_DIR = Path(__file__).parent / "fixtures"
_DEFAULT_CONFIG = (_FIXTURES_DIR / "kitty_default.conf").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def _clear_default_bindings_caches():
    """Both ``generate_default_config()`` and ``default_bindings_sections()``
    are process-wide cached — clear them around every test in this module
    so one test's monkeypatched fetch can never leak into another."""
    kitty_conf.generate_default_config.cache_clear()
    mappings.default_bindings_sections.cache_clear()
    yield
    kitty_conf.generate_default_config.cache_clear()
    mappings.default_bindings_sections.cache_clear()


def test_looks_like_key_spec_accepts_simple_combo():
    assert mappings.looks_like_key_spec("ctrl+shift+t")


def test_looks_like_key_spec_accepts_multi_key_sequence():
    assert mappings.looks_like_key_spec("ctrl+x>ctrl+s")


def test_looks_like_key_spec_accepts_leading_options():
    assert mappings.looks_like_key_spec("--new-mode=x kitty_mod+f2")


@pytest.mark.parametrize(
    "spec", ["ctrl+shift+)", "kitty_mod+/", "kitty_mod+]", "cmd+shift+`", "ctrl++"]
)
def test_looks_like_key_spec_accepts_punctuation_keys(spec):
    assert mappings.looks_like_key_spec(spec)


def test_looks_like_key_spec_accepts_punctuation_in_sequence():
    assert mappings.looks_like_key_spec("ctrl+x>ctrl+)")


@pytest.mark.parametrize("spec", ["kitty_mod+", "ctrl+shift+", "ctrl+x>"])
def test_looks_like_incomplete_key_spec_accepts_spec_being_typed(spec):
    assert not mappings.looks_like_key_spec(spec)
    assert mappings.looks_like_incomplete_key_spec(spec)


@pytest.mark.parametrize("spec", ["kitty_mod+t", "not a key+", "ctrl+x"])
def test_looks_like_incomplete_key_spec_rejects_others(spec):
    assert not mappings.looks_like_incomplete_key_spec(spec)


def test_looks_like_key_spec_rejects_garbage():
    assert not mappings.looks_like_key_spec("not a key!!")


def test_parse_key_mappings_reads_simple_line():
    result = mappings.parse_key_mappings("map ctrl+shift+t new_tab\n")
    assert result == [KeyMapping(key="ctrl+shift+t", action_line="new_tab")]


def test_parse_key_mappings_reads_action_with_arguments():
    result = mappings.parse_key_mappings("map kitty_mod+y new_window less @selection\n")
    assert result == [
        KeyMapping(key="kitty_mod+y", action_line="new_window less @selection")
    ]


def test_parse_key_mappings_splits_off_leading_options():
    result = mappings.parse_key_mappings("map --new-mode=x kitty_mod+f2 new_tab\n")
    assert result == [
        KeyMapping(key="--new-mode=x kitty_mod+f2", action_line="new_tab")
    ]


def test_parse_key_mappings_ignores_commented_lines():
    result = mappings.parse_key_mappings("# map ctrl+shift+t new_tab\n")
    assert result == []


def test_parse_key_mappings_preserves_file_order():
    text = "map ctrl+a first_action\nmap ctrl+b second_action\n"
    result = mappings.parse_key_mappings(text)
    assert [m.key for m in result] == ["ctrl+a", "ctrl+b"]


def test_parse_key_mappings_handles_unbind_with_no_action():
    result = mappings.parse_key_mappings("map ctrl+shift+t\n")
    assert result == [KeyMapping(key="ctrl+shift+t", action_line="")]


def test_parse_key_mappings_skips_a_line_with_no_key_at_all():
    # A bare "map " line (trailing whitespace, nothing after it) has no key
    # to bind — nothing sensible to show, so it's dropped rather than
    # crashing.
    assert mappings.parse_key_mappings("map \n") == []


def test_parse_mouse_mappings_skips_a_malformed_line():
    # Fewer than the 3 required fields (button, event, modes).
    assert mappings.parse_mouse_mappings("mouse_map left click\n") == []


def test_apply_key_mappings_appends_when_none_exist():
    updated = mappings.apply_key_mappings(
        "shell zsh\n", [KeyMapping(key="ctrl+shift+t", action_line="new_tab")]
    )
    assert "map ctrl+shift+t new_tab" in updated
    assert "shell zsh" in updated


def test_apply_key_mappings_replaces_existing_lines_in_place():
    original = "shell zsh\nmap ctrl+a old_action\nfont_size 11\n"
    updated = mappings.apply_key_mappings(
        original, [KeyMapping(key="ctrl+b", action_line="new_action")]
    )
    assert "map ctrl+a" not in updated
    assert "map ctrl+b new_action" in updated
    # Reinserted at the position of the removed line, not appended.
    assert updated.index("map ctrl+b") < updated.index("font_size")


def test_apply_key_mappings_removes_all_existing_map_lines_for_commented_too():
    original = "map ctrl+a one\n# map ctrl+b two\nshell zsh\n"
    updated = mappings.apply_key_mappings(original, [])
    assert "map ctrl+a" not in updated
    assert "map ctrl+b" not in updated
    assert "shell zsh" in updated


def test_apply_key_mappings_writes_multiple_entries_as_separate_lines():
    updated = mappings.apply_key_mappings(
        "",
        [
            KeyMapping(key="ctrl+a", action_line="one"),
            KeyMapping(key="ctrl+b", action_line="two"),
        ],
    )
    lines = [line for line in updated.splitlines() if line]
    assert lines == ["map ctrl+a one", "map ctrl+b two"]


def test_parse_mouse_mappings_reads_simple_line():
    result = mappings.parse_mouse_mappings(
        "mouse_map left click ungrabbed mouse_click_url\n"
    )
    assert result == [
        MouseMapping(
            button="left",
            event="click",
            modes="ungrabbed",
            action_line="mouse_click_url",
        )
    ]


def test_parse_mouse_mappings_reads_combined_modes():
    result = mappings.parse_mouse_mappings(
        "mouse_map shift+left press grabbed,ungrabbed mouse_selection normal\n"
    )
    assert result[0].modes == "grabbed,ungrabbed"
    assert result[0].action_line == "mouse_selection normal"


def test_parse_mouse_mappings_ignores_commented_lines():
    assert mappings.parse_mouse_mappings("# mouse_map left click ungrabbed foo\n") == []


def test_apply_mouse_mappings_replaces_existing_lines_in_place():
    original = "shell zsh\nmouse_map left click ungrabbed old_action\nfont_size 11\n"
    updated = mappings.apply_mouse_mappings(
        original,
        [
            MouseMapping(
                button="right", event="press", modes="grabbed", action_line="new_action"
            )
        ],
    )
    assert "old_action" not in updated
    assert "mouse_map right press grabbed new_action" in updated
    assert updated.index("mouse_map right") < updated.index("font_size")


def test_apply_mouse_mappings_removes_all_when_empty():
    original = "mouse_map left click ungrabbed foo\nshell zsh\n"
    updated = mappings.apply_mouse_mappings(original, [])
    assert "mouse_map" not in updated
    assert "shell zsh" in updated


# -- Default bindings reference (parsed from kitty's own example config) ----


def test_parse_default_entries_finds_every_default_map_line():
    entries = mappings._parse_default_entries(_DEFAULT_CONFIG, "map")
    assert sum(len(lines) for _, _, lines, _ in entries) == 123


def test_parse_default_entries_finds_every_default_mouse_map_line():
    entries = mappings._parse_default_entries(_DEFAULT_CONFIG, "mouse_map")
    assert sum(len(lines) for _, _, lines, _ in entries) == 20


def test_parse_default_entries_groups_map_entries_under_clipboard():
    entries = mappings._parse_default_entries(_DEFAULT_CONFIG, "map")
    clipboard = [e for e in entries if e[0] == "Clipboard"]
    assert any(short == "Copy to clipboard" for _, short, _, _ in clipboard)


def test_parse_default_entries_groups_mouse_map_entries_under_mouse_actions():
    entries = mappings._parse_default_entries(_DEFAULT_CONFIG, "mouse_map")
    assert entries  # sanity: the fixture does have mouse_map entries
    assert all(group == "Mouse actions" for group, _, _, _ in entries)


def test_parse_default_entries_every_entry_has_a_short_title():
    for directive in ("map", "mouse_map"):
        entries = mappings._parse_default_entries(_DEFAULT_CONFIG, directive)
        assert all(short_text for _, short_text, _, _ in entries)


def test_split_long_text_blocks_separates_prose_from_indented_example():
    # Real excerpt (pass_selection_to_program's description): a paragraph,
    # a blank line, an indented code example, blank, more prose, blank,
    # another example — none of the blank lines are "#::"-prefixed.
    raw_lines = [
        "  You can also pass the contents of the current selection. For",
        "  example::",
        "",
        "      map kitty_mod+o pass_selection_to_program firefox",
        "",
        "  You can pass the current selection to a new window::",
        "",
        "      map kitty_mod+y new_window less @selection",
    ]
    assert mappings._split_long_text_blocks(raw_lines) == [
        (
            "text",
            "You can also pass the contents of the current selection. For example::",
        ),
        ("pre", "    map kitty_mod+o pass_selection_to_program firefox"),
        ("text", "You can pass the current selection to a new window::"),
        ("pre", "    map kitty_mod+y new_window less @selection"),
    ]


def test_split_long_text_blocks_returns_nothing_for_no_description():
    assert mappings._split_long_text_blocks([]) == []
    assert mappings._split_long_text_blocks([""]) == []


def test_default_bindings_sections_separates_map_from_mouse_map(monkeypatch):
    monkeypatch.setattr(kitty_conf, "load_default_config_text", lambda: _DEFAULT_CONFIG)

    sections_map = mappings.default_bindings_sections("map")
    sections_mouse = mappings.default_bindings_sections("mouse_map")
    body_map = "".join(body for _title, body in sections_map)
    body_mouse = "".join(body for _title, body in sections_mouse)

    assert "copy_to_clipboard" in body_map
    assert "copy_to_clipboard" not in body_mouse
    assert "mouse_handle_click" in body_mouse
    assert "mouse_handle_click" not in body_map
    assert "Clipboard" in [title for title, _body in sections_map]
    assert "Mouse actions" in [title for title, _body in sections_mouse]


def test_default_bindings_sections_has_one_section_per_group(monkeypatch):
    monkeypatch.setattr(kitty_conf, "load_default_config_text", lambda: _DEFAULT_CONFIG)
    titles = [title for title, _body in mappings.default_bindings_sections("map")]
    assert len(titles) == len(set(titles))
    # The section title is the section's own heading, not repeated in its body.
    for title, body in mappings.default_bindings_sections("map"):
        assert "<h2>" not in body


def test_default_bindings_sections_shares_a_single_fetch_across_directives(monkeypatch):
    calls = []

    def _fake_load():
        calls.append(1)
        return _DEFAULT_CONFIG

    monkeypatch.setattr(kitty_conf, "load_default_config_text", _fake_load)

    mappings.default_bindings_sections("map")
    mappings.default_bindings_sections("mouse_map")
    mappings.default_bindings_sections("map")

    assert len(calls) == 1
