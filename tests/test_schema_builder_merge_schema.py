"""Unit tests for schema_builder/merge_schema.py.

Pure, dependency-free module (no kitty imports, no filesystem access) — no
kitty_source build needed. See CODING.md's "Testing schema_builder" section
for why this file lives under tests/ rather than schema_builder/ (sys.path
wiring in conftest.py).
"""

from __future__ import annotations

from merge_schema import merge_schema


def _skeleton_group(
    name: str = "fonts",
    title: str = "Fonts",
    options: list | None = None,
    subgroups: list | None = None,
) -> dict:
    return {
        "name": name,
        "title": title,
        "description_html": "",
        "options": options or [],
        "subgroups": subgroups or [],
    }


def _skeleton_option(name: str, choices: list | None = None) -> dict:
    return {
        "name": name,
        "ctype": "str",
        "has_secret": False,
        "description_html": "",
        "default": "",
        "choices": choices or [],
        "documented": True,
        "is_color_table_color": False,
    }


# -- "information" section ----------------------------------------------------


def test_information_is_passed_through_unchanged():
    skeleton = {
        "information": {
            "total_parameters_detected": 42,
            "ignored_parameters": ["color16", "color17"],
        },
        "groups": [_skeleton_group(options=[_skeleton_option("font_size")])],
    }
    merged = merge_schema(skeleton, None)
    assert merged["information"] == skeleton["information"]


def test_information_defaults_to_empty_when_skeleton_predates_the_field():
    skeleton = {"groups": [_skeleton_group(options=[_skeleton_option("font_size")])]}
    merged = merge_schema(skeleton, None)
    assert merged["information"] == {
        "total_parameters_detected": 0,
        "ignored_parameters": [],
    }


# -- first run (no existing schema) --------------------------------------------


def test_first_run_sets_mandatory_fields_to_unknown():
    skeleton = {"groups": [_skeleton_group(options=[_skeleton_option("font_size")])]}
    merged = merge_schema(skeleton, None)

    group = merged["groups"][0]
    option = group["options"][0]
    assert group["icon"] == "UNKNOWN"
    assert option["app_type"] == "UNKNOWN"
    assert option["label"] == "UNKNOWN"


def test_first_run_does_not_invent_optional_fields():
    skeleton = {"groups": [_skeleton_group(options=[_skeleton_option("font_size")])]}
    merged = merge_schema(skeleton, None)
    option = merged["groups"][0]["options"][0]
    assert "allow_auto" not in option
    assert "min" not in option
    assert "max" not in option
    assert "step" not in option


# -- carrying curated fields forward --------------------------------------------


def test_carries_over_icon_app_type_and_label_by_matching_name():
    skeleton = {"groups": [_skeleton_group(options=[_skeleton_option("font_size")])]}
    existing = {
        "groups": [
            {
                "name": "fonts",
                "icon": "🔤",
                "options": [
                    {"name": "font_size", "app_type": "float", "label": "Font Size"}
                ],
                "subgroups": [],
            }
        ]
    }
    merged = merge_schema(skeleton, existing)

    group = merged["groups"][0]
    option = group["options"][0]
    assert group["icon"] == "🔤"
    assert option["app_type"] == "float"
    assert option["label"] == "Font Size"


def test_unmatched_group_or_option_falls_back_to_unknown():
    skeleton = {"groups": [_skeleton_group(options=[_skeleton_option("new_setting")])]}
    existing = {
        "groups": [
            {
                "name": "fonts",
                "icon": "🔤",
                "options": [
                    {"name": "font_size", "app_type": "float", "label": "Font Size"}
                ],
                "subgroups": [],
            }
        ]
    }
    merged = merge_schema(skeleton, existing)
    option = merged["groups"][0]["options"][0]
    assert option["app_type"] == "UNKNOWN"
    assert option["label"] == "UNKNOWN"
    # The group itself still matches by name, so its icon is carried over.
    assert merged["groups"][0]["icon"] == "🔤"


def test_existing_unknown_value_is_not_treated_as_curated():
    skeleton = {"groups": [_skeleton_group(options=[_skeleton_option("font_size")])]}
    existing = {
        "groups": [
            {
                "name": "fonts",
                "icon": "UNKNOWN",
                "options": [
                    {"name": "font_size", "app_type": "UNKNOWN", "label": "UNKNOWN"}
                ],
                "subgroups": [],
            }
        ]
    }
    merged = merge_schema(skeleton, existing)
    assert merged["groups"][0]["icon"] == "UNKNOWN"
    assert merged["groups"][0]["options"][0]["app_type"] == "UNKNOWN"


def test_option_curation_survives_moving_to_a_different_group():
    # font_size used to live under "fonts", kitty now reports it under "text".
    skeleton = {
        "groups": [
            _skeleton_group(name="text", options=[_skeleton_option("font_size")])
        ]
    }
    existing = {
        "groups": [
            {
                "name": "fonts",
                "icon": "🔤",
                "options": [
                    {"name": "font_size", "app_type": "float", "label": "Font Size"}
                ],
                "subgroups": [],
            }
        ]
    }
    merged = merge_schema(skeleton, existing)
    option = merged["groups"][0]["options"][0]
    assert option["app_type"] == "float"
    assert option["label"] == "Font Size"
    # The *group* is new (no "text" group existed before) — its icon is unknown.
    assert merged["groups"][0]["icon"] == "UNKNOWN"


def test_option_curation_survives_moving_into_a_subgroup():
    skeleton = {
        "groups": [
            _skeleton_group(
                subgroups=[
                    _skeleton_group(
                        name="fonts.sub", options=[_skeleton_option("font_size")]
                    )
                ]
            )
        ]
    }
    existing = {
        "groups": [
            {
                "name": "fonts",
                "icon": "🔤",
                "options": [
                    {"name": "font_size", "app_type": "float", "label": "Font Size"}
                ],
                "subgroups": [],
            }
        ]
    }
    merged = merge_schema(skeleton, existing)
    sub_option = merged["groups"][0]["subgroups"][0]["options"][0]
    assert sub_option["app_type"] == "float"
    assert sub_option["label"] == "Font Size"


# -- choices ---------------------------------------------------------------


def test_fresh_nonempty_choices_from_kitty_always_win():
    skeleton = {
        "groups": [
            _skeleton_group(
                options=[_skeleton_option("cursor_shape", choices=["a", "b"])]
            )
        ]
    }
    existing = {
        "groups": [
            {
                "name": "fonts",
                "icon": "x",
                "options": [
                    {
                        "name": "cursor_shape",
                        "app_type": "select",
                        "label": "Cursor",
                        "choices": ["stale"],
                    }
                ],
                "subgroups": [],
            }
        ]
    }
    merged = merge_schema(skeleton, existing)
    assert merged["groups"][0]["options"][0]["choices"] == ["a", "b"]


def test_curated_choices_are_preserved_when_kitty_declares_none():
    skeleton = {
        "groups": [
            _skeleton_group(
                options=[_skeleton_option("macos_option_as_alt", choices=[])]
            )
        ]
    }
    existing = {
        "groups": [
            {
                "name": "fonts",
                "icon": "x",
                "options": [
                    {
                        "name": "macos_option_as_alt",
                        "app_type": "select",
                        "label": "Option as Alt",
                        "choices": ["no", "left", "right", "both"],
                    }
                ],
                "subgroups": [],
            }
        ]
    }
    merged = merge_schema(skeleton, existing)
    assert merged["groups"][0]["options"][0]["choices"] == [
        "no",
        "left",
        "right",
        "both",
    ]


def test_choices_stay_empty_when_neither_side_has_any():
    skeleton = {"groups": [_skeleton_group(options=[_skeleton_option("font_size")])]}
    merged = merge_schema(skeleton, None)
    assert merged["groups"][0]["options"][0]["choices"] == []


# -- optional fields (allow_auto / min / max / step) ----------------------------


def test_optional_fields_are_carried_over_verbatim_when_present():
    skeleton = {"groups": [_skeleton_group(options=[_skeleton_option("font_size")])]}
    existing = {
        "groups": [
            {
                "name": "fonts",
                "icon": "x",
                "options": [
                    {
                        "name": "font_size",
                        "app_type": "float",
                        "label": "Font Size",
                        "min": 6,
                        "max": 96,
                        "step": 0.5,
                    }
                ],
                "subgroups": [],
            }
        ]
    }
    merged = merge_schema(skeleton, existing)
    option = merged["groups"][0]["options"][0]
    assert option["min"] == 6
    assert option["max"] == 96
    assert option["step"] == 0.5


def test_optional_fields_absent_from_existing_are_not_invented():
    skeleton = {"groups": [_skeleton_group(options=[_skeleton_option("font_size")])]}
    existing = {
        "groups": [
            {
                "name": "fonts",
                "icon": "x",
                "options": [
                    {"name": "font_size", "app_type": "float", "label": "Font Size"}
                ],
                "subgroups": [],
            }
        ]
    }
    merged = merge_schema(skeleton, existing)
    option = merged["groups"][0]["options"][0]
    assert "min" not in option
    assert "max" not in option
    assert "step" not in option


# -- subgroups ---------------------------------------------------------------


def test_only_top_level_groups_get_an_icon_field():
    skeleton = {
        "groups": [
            _skeleton_group(subgroups=[_skeleton_group(name="fonts.sub", options=[])])
        ]
    }
    merged = merge_schema(skeleton, None)
    assert "icon" in merged["groups"][0]
    assert "icon" not in merged["groups"][0]["subgroups"][0]


def test_nested_subgroups_are_merged_recursively():
    skeleton = {
        "groups": [
            _skeleton_group(
                subgroups=[
                    _skeleton_group(
                        name="a",
                        subgroups=[
                            _skeleton_group(
                                name="a.b", options=[_skeleton_option("deep_setting")]
                            )
                        ],
                    )
                ]
            )
        ]
    }
    existing = {
        "groups": [
            {
                "name": "fonts",
                "icon": "x",
                "options": [
                    {
                        "name": "deep_setting",
                        "app_type": "text",
                        "label": "Deep Setting",
                    }
                ],
                "subgroups": [],
            }
        ]
    }
    merged = merge_schema(skeleton, existing)
    deep_option = merged["groups"][0]["subgroups"][0]["subgroups"][0]["options"][0]
    assert deep_option["app_type"] == "text"
    assert deep_option["label"] == "Deep Setting"
