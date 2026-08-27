"""Unit tests for schema_builder/extract_actions.py.

Pure, dependency-free module (no kitty import — plain data passed in, see
its own docstring) — no kitty_source build needed. See CODING.md's "Testing
schema_builder" section for why this file lives under tests/ rather than
schema_builder/ (sys.path wiring in conftest.py).
"""

from __future__ import annotations

from extract_actions import build_actions_skeleton

_GROUP_TITLES = {
    "cp": "Copy/paste",
    "win": "Window management",
    "fs": "Font sizes",
}


def test_groups_follow_group_titles_declared_order_not_input_order():
    # win appears before cp in actions_by_group, but group_titles says
    # cp comes first.
    actions_by_group = {
        "win": [("new_window", "win", "Open a new window", "")],
        "cp": [("copy_to_clipboard", "cp", "Copy the selection", "")],
    }
    skeleton = build_actions_skeleton(actions_by_group, _GROUP_TITLES)
    assert [g["code"] for g in skeleton["groups"]] == ["cp", "win"]


def test_a_declared_group_with_no_actions_is_omitted():
    actions_by_group = {"cp": [("copy_to_clipboard", "cp", "Copy", "")]}
    skeleton = build_actions_skeleton(actions_by_group, _GROUP_TITLES)
    # "fs" and "win" are declared in _GROUP_TITLES but have no actions here.
    assert [g["code"] for g in skeleton["groups"]] == ["cp"]


def test_group_carries_its_human_readable_title():
    actions_by_group = {"cp": [("copy_to_clipboard", "cp", "Copy", "")]}
    skeleton = build_actions_skeleton(actions_by_group, _GROUP_TITLES)
    assert skeleton["groups"][0]["title"] == "Copy/paste"


def test_action_fields_are_extracted_and_short_help_is_cleaned():
    actions_by_group = {"cp": [("copy_to_clipboard", "cp", "Copy the selection", "")]}
    skeleton = build_actions_skeleton(actions_by_group, _GROUP_TITLES)
    action = skeleton["groups"][0]["actions"][0]
    assert action["name"] == "copy_to_clipboard"
    assert action["short_help_html"] == "<p>Copy the selection</p>"
    assert action["long_help_html"] == ""


def test_short_help_rst_roles_are_rendered():
    actions_by_group = {
        "cp": [
            (
                "copy_or_interrupt",
                "cp",
                "Copy the selection, else send :kbd:`ctrl+c`",
                "",
            )
        ]
    }
    skeleton = build_actions_skeleton(actions_by_group, _GROUP_TITLES)
    assert "<kbd>ctrl+c</kbd>" in skeleton["groups"][0]["actions"][0]["short_help_html"]


def test_long_help_with_an_indented_example_becomes_pre_code():
    long_help = (
        "Use the :ac:`combine` action to chain multiple actions. For"
        " example::\n\n    map f1 combine : new_tab : new_window"
    )
    actions_by_group = {"cp": [("send_key", "cp", "Send keys", long_help)]}
    skeleton = build_actions_skeleton(actions_by_group, _GROUP_TITLES)
    long_help_html = skeleton["groups"][0]["actions"][0]["long_help_html"]
    assert "<code>combine</code>" in long_help_html
    assert "<pre><code>map f1 combine : new_tab : new_window</code></pre>" in (
        long_help_html
    )


def test_actions_keep_get_all_actions_own_order_within_a_group():
    actions_by_group = {
        "cp": [
            ("paste", "cp", "Paste", ""),
            ("copy_to_clipboard", "cp", "Copy", ""),
        ]
    }
    skeleton = build_actions_skeleton(actions_by_group, _GROUP_TITLES)
    names = [a["name"] for a in skeleton["groups"][0]["actions"]]
    assert names == ["paste", "copy_to_clipboard"]
