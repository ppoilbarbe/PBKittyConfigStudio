import pytest

from pb_kitty_config_studio import config as config_module
from pb_kitty_config_studio.config import load_key_names
from pb_kitty_config_studio.core import key_names as key_names_module

_SAMPLE = {
    "modifiers": [
        {"name": "shift", "aliases": ["⇧"]},
        {"name": "super", "aliases": ["cmd", "command", "⌘"]},
        {"name": "kitty", "aliases": ["kitty_mod"]},
    ],
    "kitty_mod_default": "ctrl+shift",
    "functional_keys": [
        {"name": "escape", "aliases": ["esc"]},
        {"name": "f1", "aliases": []},
        {"name": "kp_add", "aliases": ["kp_plus"]},
        {"name": "media_play", "aliases": []},
        {"name": "raise_volume", "aliases": []},
        {"name": "left_super", "aliases": []},
        {"name": "iso_level3_shift", "aliases": []},
    ],
    "character_names": [
        {"character": " ", "names": ["space", "spc"]},
        {"character": "<", "names": ["less"]},
    ],
}


@pytest.fixture(autouse=True)
def _clear_key_names_cache():
    key_names_module.key_names_sections.cache_clear()
    yield
    key_names_module.key_names_sections.cache_clear()


def _sections(monkeypatch, data=_SAMPLE) -> dict[str, str]:
    monkeypatch.setattr(key_names_module, "load_key_names", lambda: data)
    return dict(key_names_module.key_names_sections())


def test_load_key_names_reads_the_real_bundled_file():
    data = load_key_names()
    names = [m["name"] for m in data["modifiers"]]
    assert {"shift", "control", "alt", "super", "kitty"} <= set(names)
    kitty = next(m for m in data["modifiers"] if m["name"] == "kitty")
    assert "kitty_mod" in kitty["aliases"]
    assert data["kitty_mod_default"]
    assert any(k["name"] == "left_super" for k in data["functional_keys"])
    assert data["character_names"]


def test_load_key_names_reads_from_the_key_names_path(monkeypatch, tmp_path):
    fake_path = tmp_path / "key_names.json"
    fake_path.write_text('{"modifiers": []}', encoding="utf-8")
    monkeypatch.setattr(config_module, "_KEY_NAMES_PATH", fake_path)
    assert load_key_names() == {"modifiers": []}


def test_sections_are_in_reading_order(monkeypatch):
    assert list(_sections(monkeypatch)) == [
        "Modifiers",
        "Navigation and editing keys",
        "Function keys",
        "Keypad keys",
        "Media and volume keys",
        "Modifier keys pressed alone",
        "Named characters",
        "Other key names",
    ]


def test_modifiers_list_aliases_and_explain_kitty_mod(monkeypatch):
    body = _sections(monkeypatch)["Modifiers"]
    assert "<code>kitty_mod</code>" in body
    assert "(default: <code>ctrl+shift</code>)" in body
    assert "<code>command</code>" in body
    assert "Windows key" in body


def test_functional_keys_are_sorted_into_their_family(monkeypatch):
    sections = _sections(monkeypatch)
    assert "<code>esc</code>" in sections["Navigation and editing keys"]
    assert "<code>f1</code>" in sections["Function keys"]
    assert "<code>kp_plus</code>" in sections["Keypad keys"]
    assert "<code>media_play</code>" in sections["Media and volume keys"]
    assert "<code>raise_volume</code>" in sections["Media and volume keys"]
    assert "<code>left_super</code>" in sections["Modifier keys pressed alone"]
    assert "<code>iso_level3_shift</code>" in sections["Modifier keys pressed alone"]
    assert "<code>f1</code>" not in sections["Navigation and editing keys"]


def test_an_empty_functional_family_gets_no_section(monkeypatch):
    data = dict(_SAMPLE, functional_keys=[{"name": "escape", "aliases": []}])
    sections = _sections(monkeypatch, data)
    assert "Navigation and editing keys" in sections
    assert "Function keys" not in sections


def test_named_characters_escape_and_show_space_readably(monkeypatch):
    body = _sections(monkeypatch)["Named characters"]
    assert "(space)" in body
    assert "<code>&lt;</code>" in body
    assert "<code>spc</code>" in body


def test_other_key_names_cover_xkb_native_codes_and_sequences(monkeypatch):
    body = _sections(monkeypatch)["Other key names"]
    assert "XKB_KEY_" in body
    assert "0x61" in body
    assert "&gt;" in body


def test_key_names_sections_is_cached(monkeypatch):
    calls = []

    def _fake_load():
        calls.append(1)
        return _SAMPLE

    monkeypatch.setattr(key_names_module, "load_key_names", _fake_load)
    key_names_module.key_names_sections()
    key_names_module.key_names_sections()
    assert len(calls) == 1


def test_tables_carry_only_classes_with_alternating_row_parity(monkeypatch):
    body = _sections(monkeypatch)["Named characters"]
    assert f"<table class='{key_names_module.TABLE_CLASS}'>" in body
    assert "style=" not in body and "bgcolor" not in body
    header, first, second = body.split("<tr")[1:]
    assert "<th>" in header
    assert first.startswith(" class='odd'")
    assert second.startswith(" class='even'")
