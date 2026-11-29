from __future__ import annotations

import json

import pytest

import pb_kitty_config_studio.config as config_module
from pb_kitty_config_studio.config import load_actions
from pb_kitty_config_studio.core import actions as actions_module

_SAMPLE_ACTIONS = {
    "groups": [
        {
            "code": "cp",
            "title": "Copy/paste",
            "actions": [
                {
                    "name": "copy_to_clipboard",
                    "short_help_html": "<p>Copy the selection</p>",
                    "long_help_html": "",
                },
                {
                    "name": "paste",
                    "short_help_html": "<p>Paste, with <kbd>ctrl+v</kbd></p>",
                    "long_help_html": "<p>ANSI C escapes are decoded.</p>",
                },
            ],
        },
        {
            "code": "win",
            "title": "Window management",
            "actions": [
                {
                    "name": "new_window",
                    "short_help_html": "<p>Open a new window</p>",
                    "long_help_html": "",
                }
            ],
        },
    ]
}


@pytest.fixture(autouse=True)
def _clear_actions_sections_cache():
    actions_module.actions_reference_sections.cache_clear()
    yield
    actions_module.actions_reference_sections.cache_clear()


def test_load_actions_reads_the_real_bundled_file():
    data = load_actions()
    assert "groups" in data
    assert data["groups"]
    for group in data["groups"]:
        assert group["code"] and group["title"]
        assert group["actions"]


def test_load_actions_reads_from_the_actions_path(monkeypatch, tmp_path):
    fake_path = tmp_path / "actions.json"
    fake_path.write_text(json.dumps(_SAMPLE_ACTIONS), encoding="utf-8")
    monkeypatch.setattr(config_module, "_ACTIONS_PATH", fake_path)
    assert load_actions() == _SAMPLE_ACTIONS


def _sections_by_title() -> dict[str, str]:
    return dict(actions_module.actions_reference_sections())


def test_actions_reference_sections_has_one_section_per_group_in_order(monkeypatch):
    monkeypatch.setattr(actions_module, "load_actions", lambda: _SAMPLE_ACTIONS)
    titles = [title for title, _body in actions_module.actions_reference_sections()]
    assert titles == ["Copy/paste", "Window management"]


def test_actions_reference_sections_has_a_heading_per_action(monkeypatch):
    monkeypatch.setattr(actions_module, "load_actions", lambda: _SAMPLE_ACTIONS)
    sections = _sections_by_title()
    assert "<h3><code>copy_to_clipboard</code></h3>" in sections["Copy/paste"]
    assert "<h3><code>paste</code></h3>" in sections["Copy/paste"]
    assert "<h3><code>new_window</code></h3>" in sections["Window management"]


def test_actions_reference_sections_inserts_pre_cleaned_html_verbatim(monkeypatch):
    monkeypatch.setattr(actions_module, "load_actions", lambda: _SAMPLE_ACTIONS)
    body = "".join(_sections_by_title().values())
    assert "<p>Paste, with <kbd>ctrl+v</kbd></p>" in body
    assert "<p>ANSI C escapes are decoded.</p>" in body


def test_actions_reference_sections_omits_empty_long_help(monkeypatch):
    monkeypatch.setattr(actions_module, "load_actions", lambda: _SAMPLE_ACTIONS)
    body = _sections_by_title()["Copy/paste"]
    # copy_to_clipboard's long_help_html is "" — nothing but its short_help
    # paragraph should follow its heading, up to the next action's heading.
    start = body.index("<h3><code>copy_to_clipboard</code></h3>")
    end = body.index("<h3><code>paste</code></h3>")
    assert body[start:end].count("<p>") == 1


def test_actions_reference_sections_is_cached(monkeypatch):
    calls = []

    def _fake_load():
        calls.append(1)
        return _SAMPLE_ACTIONS

    monkeypatch.setattr(actions_module, "load_actions", _fake_load)
    actions_module.actions_reference_sections()
    actions_module.actions_reference_sections()
    assert len(calls) == 1
