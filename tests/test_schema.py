import json

import pytest

import pb_kitty_config_studio.config as config_module
from pb_kitty_config_studio.config import (
    SchemaNotCuratedError,
    iter_settings,
    load_default_config_text,
    load_kitty_version,
    load_schema,
)

_VALID_APP_TYPES = {
    "font",
    "int",
    "float",
    "bool",
    "font_features",
    "modify_font",
    "text",
    "color",
    "select",
}


def test_schema_loads():
    schema = load_schema()
    assert schema["groups"]


def test_schema_reports_parameter_information():
    schema = load_schema()
    info = schema["information"]
    assert info["total_parameters_detected"] > 0
    assert isinstance(info["ignored_parameters"], list)
    assert "color16" in info["ignored_parameters"]
    # Every kept setting plus every ignored one should account for the total.
    n_kept = sum(1 for _ in iter_settings(schema))
    assert info["total_parameters_detected"] == n_kept + len(info["ignored_parameters"])


def test_no_unknown_fields_remain():
    """The real config/schema.json must be fully curated — this is exactly
    what load_schema() itself enforces at app startup (SchemaNotCuratedError),
    so a passing load_schema() call here already proves it, but assert on
    the loaded content too for a clearer failure message.
    """
    schema = load_schema()

    def walk(value):
        if isinstance(value, dict):
            for v in value.values():
                yield from walk(v)
        elif isinstance(value, list):
            for v in value:
                yield from walk(v)
        else:
            if value == "UNKNOWN":
                yield value

    assert list(walk(schema)) == []


def test_every_setting_has_a_valid_app_type_and_label():
    schema = load_schema()
    seen_keys = set()
    for _group_path, _group, key, setting in iter_settings(schema):
        assert key not in seen_keys, f"duplicate setting key: {key}"
        seen_keys.add(key)
        assert setting["app_type"] in _VALID_APP_TYPES
        assert setting["label"]
        if setting["app_type"] == "select":
            assert setting["choices"], f"{key}: select with no choices"
        if setting.get("multi"):
            assert "defaults" in setting
        else:
            assert "default" in setting
        if setting["app_type"] in ("int", "float"):
            min_ = setting.get("min")
            max_ = setting.get("max")
            if min_ is not None and max_ is not None:
                assert min_ <= max_


def test_groups_have_icons_and_titles():
    schema = load_schema()
    for group in schema["groups"]:
        assert group["icon"]
        assert group["title"]


def test_schema_not_curated_error_message_lists_every_unknown_path():
    err = SchemaNotCuratedError(["group > icon", "group > options[0] > label"])
    assert err.paths == ["group > icon", "group > options[0] > label"]
    message = str(err)
    assert "2 field(s)" in message
    assert "group > icon" in message
    assert "group > options[0] > label" in message


def test_load_schema_raises_for_unknown_fields_anywhere_in_the_tree(
    monkeypatch, tmp_path
):
    fake_schema = {
        "groups": [{"title": "G", "icon": "UNKNOWN", "options": [], "subgroups": []}]
    }
    fake_path = tmp_path / "schema.json"
    fake_path.write_text(json.dumps(fake_schema), encoding="utf-8")
    monkeypatch.setattr(config_module, "_SCHEMA_PATH", fake_path)

    with pytest.raises(SchemaNotCuratedError) as excinfo:
        load_schema()

    assert excinfo.value.paths == ["groups[0] > icon"]


def test_load_default_config_text_reads_from_the_default_config_path(
    monkeypatch, tmp_path
):
    fake_path = tmp_path / "kitty_default.conf"
    fake_path.write_text("# font_size 11.0\n", encoding="utf-8")
    monkeypatch.setattr(config_module, "_DEFAULT_CONFIG_PATH", fake_path)
    assert load_default_config_text() == "# font_size 11.0\n"


def test_load_kitty_version_reads_from_the_version_path(monkeypatch, tmp_path):
    fake_version = {"version": "0.48.2", "revision": "6d5d0c440"}
    fake_path = tmp_path / "kitty_version.json"
    fake_path.write_text(json.dumps(fake_version), encoding="utf-8")
    monkeypatch.setattr(config_module, "_VERSION_PATH", fake_path)
    assert load_kitty_version() == fake_version
