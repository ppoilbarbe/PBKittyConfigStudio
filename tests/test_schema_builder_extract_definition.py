"""Unit tests for schema_builder/extract_definition.py.

extract_definition.py does ``from kitty.conf.types import Group, MultiOption,
Option`` at module scope — a real kitty module only importable once
schema_builder/kitty_source is cloned and built (see CODING.md's "Testing
schema_builder" section). Rather than touch extract_definition.py itself
just to serve tests, this file installs a fake ``kitty.conf.types`` module
into ``sys.modules`` *before* importing it, exposing small duck-typed fake
classes (carrying just the attributes ``build_skeleton()`` actually reads)
under the real names — the module's own ``from kitty.conf.types import
...`` then picks those up transparently, and the real walking logic runs
against them unmodified.

This has a real, accepted tradeoff: the fakes' shape is only as accurate as
this file keeps it, and kitty could change ``kitty.conf.types`` without
these tests noticing. `make kitty-schema-skeleton` against a real,
freshly-built kitty_source is what actually validates the production import
path end to end — see CODING.md.
"""

from __future__ import annotations

import sys
import types
from dataclasses import dataclass, field
from types import SimpleNamespace


@dataclass
class FakeGroup:
    name: str
    title: str = ""
    start_text: str = ""
    items: list = field(default_factory=list)


@dataclass
class FakeOption:
    name: str
    ctype: str = "str"
    has_secret: bool = False
    long_text: str = ""
    defval_as_string: str = ""
    choices: tuple = ()
    documented: bool = True
    is_color_table_color: bool = False


@dataclass
class FakeMultiOptionItem:
    defval_as_str: str
    add_to_default: bool = True
    documented: bool = True


@dataclass
class FakeMultiOption:
    name: str
    ctype: str = "str"
    has_secret: bool = False
    long_text: str = ""
    items: list = field(default_factory=list)


class _Unrelated:
    """Stands in for a kitty item kind we don't recognise at all (e.g. a
    key/mouse Mapping) — neither Group, Option nor MultiOption."""


def _install_fake_kitty_conf_types() -> None:
    if "kitty.conf.types" in sys.modules:
        return
    kitty_conf_types = types.ModuleType("kitty.conf.types")
    kitty_conf_types.Group = FakeGroup
    kitty_conf_types.Option = FakeOption
    kitty_conf_types.MultiOption = FakeMultiOption
    sys.modules.setdefault("kitty", types.ModuleType("kitty"))
    sys.modules.setdefault("kitty.conf", types.ModuleType("kitty.conf"))
    sys.modules["kitty.conf.types"] = kitty_conf_types


_install_fake_kitty_conf_types()

import extract_definition as ed  # noqa: E402  (must follow the sys.modules shim above)


def _definition(*groups: FakeGroup) -> SimpleNamespace:
    return SimpleNamespace(root_group=SimpleNamespace(items=list(groups)))


# -- single options ----------------------------------------------------------


def test_documented_option_is_kept_with_all_fields():
    group = FakeGroup(
        name="fonts",
        title="Fonts",
        items=[
            FakeOption(
                name="font_size",
                ctype="float",
                long_text="The **font** size.",
                defval_as_string="11.0",
                choices=("a", "b"),
                documented=True,
                is_color_table_color=False,
            )
        ],
    )
    skeleton = ed.build_skeleton(_definition(group))
    option = skeleton["groups"][0]["options"][0]

    assert option == {
        "name": "font_size",
        "multi": False,
        "ctype": "float",
        "has_secret": False,
        "description_html": "<p>The <strong>font</strong> size.</p>",
        "default": "11.0",
        "choices": ["a", "b"],
        "documented": True,
        "is_color_table_color": False,
    }


def test_undocumented_option_is_skipped_but_counted():
    group = FakeGroup(
        name="colors",
        items=[FakeOption(name="color16", documented=False)],
    )
    skeleton = ed.build_skeleton(_definition(group))
    result = skeleton["groups"][0]
    assert result["options"] == []
    assert result["skipped_non_option_items"] == 1


def test_unrelated_item_kind_is_skipped_but_counted():
    group = FakeGroup(name="shortcuts", items=[_Unrelated()])
    skeleton = ed.build_skeleton(_definition(group))
    result = skeleton["groups"][0]
    assert result["options"] == []
    assert result["subgroups"] == []
    assert result["skipped_non_option_items"] == 1


# -- multi-value options -------------------------------------------------------


def test_multi_option_is_always_kept_regardless_of_documented_flag():
    group = FakeGroup(
        name="env",
        items=[
            FakeMultiOption(
                name="env",
                long_text="Environment variables.",
                items=[
                    FakeMultiOptionItem(
                        defval_as_str="A=1", add_to_default=True, documented=True
                    ),
                    FakeMultiOptionItem(
                        defval_as_str="B=2 # example",
                        add_to_default=False,
                        documented=False,
                    ),
                ],
            )
        ],
    )
    skeleton = ed.build_skeleton(_definition(group))
    option = skeleton["groups"][0]["options"][0]

    assert option["name"] == "env"
    assert option["multi"] is True
    assert "default" not in option
    assert "choices" not in option
    assert option["defaults"] == [
        {"value": "A=1", "add_to_default": True, "documented": True},
        {"value": "B=2 # example", "add_to_default": False, "documented": False},
    ]


# -- groups and subgroups -------------------------------------------------------


def test_group_metadata_and_empty_start_text():
    group = FakeGroup(name="fonts", title="Fonts", start_text="", items=[])
    skeleton = ed.build_skeleton(_definition(group))
    result = skeleton["groups"][0]
    assert result["name"] == "fonts"
    assert result["title"] == "Fonts"
    assert result["description_html"] == ""


def test_group_start_text_is_cleaned_to_html():
    group = FakeGroup(name="fonts", title="Fonts", start_text="Some *intro* text.")
    skeleton = ed.build_skeleton(_definition(group))
    assert (
        skeleton["groups"][0]["description_html"] == "<p>Some <em>intro</em> text.</p>"
    )


def test_nested_group_becomes_a_subgroup_not_an_option():
    inner = FakeGroup(name="fonts.table", title="Color Table", items=[])
    outer = FakeGroup(name="fonts", title="Fonts", items=[inner])
    skeleton = ed.build_skeleton(_definition(outer))
    result = skeleton["groups"][0]
    assert result["options"] == []
    assert len(result["subgroups"]) == 1
    assert result["subgroups"][0]["name"] == "fonts.table"
    assert result["skipped_non_option_items"] == 0


# -- top-level "information" section -----------------------------------------


def test_information_counts_kept_and_ignored_parameters():
    inner = FakeGroup(
        name="colors.table",
        items=[FakeOption(name="color16", documented=False)],
    )
    outer = FakeGroup(
        name="fonts",
        items=[
            FakeOption(name="font_size", documented=True),
            FakeOption(name="color17", documented=False),
            FakeMultiOption(name="env", items=[]),
            _Unrelated(),
            inner,
        ],
    )
    skeleton = ed.build_skeleton(_definition(outer))

    assert skeleton["information"] == {
        "total_parameters_detected": 4,
        "ignored_parameters": ["color16", "color17"],
    }


def test_information_ignored_parameters_are_sorted():
    group = FakeGroup(
        name="colors",
        items=[
            FakeOption(name="color99", documented=False),
            FakeOption(name="color02", documented=False),
        ],
    )
    skeleton = ed.build_skeleton(_definition(group))
    assert skeleton["information"]["ignored_parameters"] == ["color02", "color99"]


def test_information_ignores_key_bindings_and_undocumented_multi_option_items():
    group = FakeGroup(
        name="shortcuts",
        items=[
            _Unrelated(),
            FakeMultiOption(
                name="env",
                items=[
                    FakeMultiOptionItem(defval_as_str="A=1", documented=False),
                ],
            ),
        ],
    )
    skeleton = ed.build_skeleton(_definition(group))
    assert skeleton["information"] == {
        "total_parameters_detected": 1,
        "ignored_parameters": [],
    }


def test_only_group_items_at_the_root_become_top_level_groups():
    kept = FakeGroup(name="fonts", items=[])
    definition = _definition(kept)
    definition.root_group.items.append(_Unrelated())
    skeleton = ed.build_skeleton(definition)
    assert [g["name"] for g in skeleton["groups"]] == ["fonts"]
