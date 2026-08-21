import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from pb_kitty_config_studio.config import load_schema
from pb_kitty_config_studio.core import kitty_conf

_FIXTURES_DIR = Path(__file__).parent / "fixtures"

_SCHEMA = {
    "groups": [
        {
            "name": "test",
            "title": "Test",
            "icon": "x",
            "description_html": "",
            "subgroups": [],
            "options": [
                {
                    "name": "font_size",
                    "app_type": "float",
                    "label": "Font Size",
                    "default": "11.0",
                    "multi": False,
                },
                {
                    "name": "background",
                    "app_type": "color",
                    "label": "Background",
                    "default": "#101010",
                    "multi": False,
                },
                {
                    "name": "shell",
                    "app_type": "text",
                    "label": "Shell",
                    "default": ".",
                    "multi": False,
                },
                {
                    "name": "env",
                    "app_type": "text",
                    "label": "Environment Variable",
                    "multi": True,
                    "defaults": [],
                },
            ],
        }
    ]
}


def test_is_default_value_compares_numerically():
    # A spin box may format "1.5" as "1.50" — still the default.
    setting = {"default": "1.5"}
    assert kitty_conf.is_default_value("1.50", setting)
    assert not kitty_conf.is_default_value("1.60", setting)


def test_is_default_value_handles_a_whole_list_for_multi_settings():
    setting = {
        "multi": True,
        "defaults": [{"value": "A=1", "add_to_default": True}],
    }
    assert kitty_conf.is_default_value(["A=1"], setting)
    assert not kitty_conf.is_default_value(["A=1", "B=2"], setting)
    assert not kitty_conf.is_default_value([], setting)


def test_values_equal_compares_scalars_numerically():
    assert kitty_conf.values_equal("1.50", "1.5")
    assert not kitty_conf.values_equal("1.50", "1.6")
    assert kitty_conf.values_equal("auto", "auto")


def test_values_equal_compares_lists_as_lists():
    assert kitty_conf.values_equal(["A=1", "B=2"], ["A=1", "B=2"])
    assert not kitty_conf.values_equal(["A=1"], ["A=1", "B=2"])
    assert not kitty_conf.values_equal(["A=1", "B=2"], ["B=2", "A=1"])


def test_parse_config_falls_back_to_defaults_for_missing_keys():
    values = kitty_conf.parse_config("", _SCHEMA)
    assert values["font_size"] == "11.0"
    assert values["shell"] == "."


def test_parse_config_reads_existing_value():
    text = "font_size 14.5\n# a comment\nbackground #202020\n"
    values = kitty_conf.parse_config(text, _SCHEMA)
    assert values["font_size"] == "14.5"
    assert values["background"] == "#202020"


def test_parse_config_ignores_commented_out_line():
    text = "#font_size 20\n"
    values = kitty_conf.parse_config(text, _SCHEMA)
    assert values["font_size"] == "11.0"


def test_parse_config_reads_all_lines_for_a_multi_value_setting():
    text = "env A=1\nenv B=2\n"
    values = kitty_conf.parse_config(text, _SCHEMA)
    assert values["env"] == ["A=1", "B=2"]


def test_parse_config_multi_value_falls_back_to_empty_list():
    values = kitty_conf.parse_config("", _SCHEMA)
    assert values["env"] == []


def test_apply_settings_replaces_existing_line_in_place():
    original = "font_size 11.0\nshell .\n"
    updated = kitty_conf.apply_settings(
        original, {"font_size": "13.0", "shell": "."}, _SCHEMA
    )
    assert "font_size 13.0" in updated
    assert updated.count("font_size") == 1


def test_apply_settings_appends_when_key_absent():
    updated = kitty_conf.apply_settings(
        "shell zsh\n", {"shell": "zsh", "font_size": "13.0"}, _SCHEMA
    )
    assert "shell zsh" in updated
    assert "font_size 13.0" in updated


def test_apply_settings_uncomments_a_changed_value():
    updated = kitty_conf.apply_settings(
        "# font_size 11.0\n", {"font_size": "16.0"}, _SCHEMA
    )
    assert updated.strip() == "font_size 16.0"


def test_apply_settings_replaces_a_bare_commented_marker_line_in_place():
    # kitty's own generated example config marks a setting with no
    # meaningful default value as a bare "# key" line, nothing after it
    # (the actual example lives in separate "#:" documentation lines,
    # which must NOT be mistaken for the setting's own line).
    original = "# shell\n#: E.g. shell /bin/bash\nfont_size 11.0\n"
    updated = kitty_conf.apply_settings(original, {"shell": "zsh"}, _SCHEMA)
    assert "shell zsh" in updated
    assert updated.count("shell") == 2  # the new line + the "#:" doc line
    assert "#: E.g. shell /bin/bash" in updated
    # The new line replaced the bare marker in place, not appended at the end.
    assert updated.index("shell zsh") < updated.index("font_size")


def test_apply_settings_replaces_a_bare_commented_marker_line_for_multi_value():
    original = "# env\n#: E.g. env MY_VAR=1\nfont_size 11.0\n"
    updated = kitty_conf.apply_settings(original, {"env": ["A=1"]}, _SCHEMA)
    assert "env A=1" in updated
    assert "#: E.g. env MY_VAR=1" in updated
    assert updated.index("env A=1") < updated.index("font_size")


def test_apply_settings_comments_out_a_default_value():
    updated = kitty_conf.apply_settings(
        "font_size 16.0\n", {"font_size": "11.0"}, _SCHEMA
    )
    assert updated.strip() == "# font_size 11.0"


def test_apply_settings_appends_default_as_commented_line():
    updated = kitty_conf.apply_settings("", {"font_size": "11.0"}, _SCHEMA)
    assert updated.strip() == "# font_size 11.0"


def test_apply_settings_writes_multi_value_setting_as_several_lines():
    updated = kitty_conf.apply_settings("", {"env": ["A=1", "B=2"]}, _SCHEMA)
    lines = [line for line in updated.splitlines() if line]
    assert lines == ["env A=1", "env B=2"]


def test_apply_settings_replaces_all_existing_lines_of_a_multi_value_setting():
    original = "env A=1\nshell zsh\nenv B=2\n"
    updated = kitty_conf.apply_settings(
        original, {"env": ["C=3"], "shell": "zsh"}, _SCHEMA
    )
    assert updated.count("env ") == 1
    assert "env C=3" in updated
    assert "shell zsh" in updated


def test_apply_settings_respects_schema_order_for_new_keys():
    updated = kitty_conf.apply_settings(
        "", {"shell": "zsh", "font_size": "13.0"}, _SCHEMA
    )
    assert updated.index("font_size") < updated.index("shell")


# -- against a real kitty-generated config (tests/fixtures/README.md) --------


@pytest.fixture(scope="module")
def real_default_config() -> str:
    return (_FIXTURES_DIR / "kitty_default.conf").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def real_schema():
    return load_schema()


def test_parse_config_handles_every_real_bare_marker_line(
    real_default_config, real_schema
):
    # Every setting kitty marks with a bare "# key" line (no value at all —
    # see the fixture's README) must still resolve to its schema default,
    # not crash or pick up a neighbouring "#:" documentation line as if it
    # were the value.
    values = kitty_conf.parse_config(real_default_config, real_schema)
    assert values["symbol_map"] == []
    assert values["env"] == []


def test_apply_settings_rewrites_a_real_bare_marker_line_in_place(
    real_default_config, real_schema
):
    updated = kitty_conf.apply_settings(
        real_default_config,
        {"symbol_map": ["U+E0A0-U+E0A3,U+E0C0-U+E0C7 PowerlineSymbols"]},
        real_schema,
    )
    assert "symbol_map U+E0A0-U+E0A3,U+E0C0-U+E0C7 PowerlineSymbols" in updated
    # Replaced the marker where it stood, not appended at the end of the
    # (much longer) file.
    new_line_pos = updated.index("symbol_map U+E0A0")
    assert new_line_pos < len(updated) * 0.1


def test_apply_settings_round_trips_every_real_default_value(
    real_default_config, real_schema
):
    # A no-op save (every setting fed back its own current value) must
    # leave the file's active/commented state unchanged.
    values = kitty_conf.parse_config(real_default_config, real_schema)
    updated = kitty_conf.apply_settings(real_default_config, values, real_schema)
    assert kitty_conf.parse_config(updated, real_schema) == values


def test_backup_returns_none_when_file_missing(tmp_path):
    assert kitty_conf.backup(tmp_path / "kitty.conf") is None


def test_backup_creates_timestamped_copy(tmp_path):
    conf = tmp_path / "kitty.conf"
    conf.write_text("font_size 11.0\n", encoding="utf-8")
    backup_path = kitty_conf.backup(conf)
    assert backup_path is not None
    assert backup_path.read_text(encoding="utf-8") == conf.read_text(encoding="utf-8")
    assert backup_path.name.startswith("kitty.conf.bak_")


def test_write_config_creates_parent_directories(tmp_path):
    conf = tmp_path / "nested" / "kitty.conf"
    kitty_conf.write_config(conf, "shell .\n")
    assert conf.read_text(encoding="utf-8") == "shell .\n"


def test_default_config_path_honours_kitty_config_directory(monkeypatch, tmp_path):
    monkeypatch.setenv("KITTY_CONFIG_DIRECTORY", str(tmp_path))
    assert kitty_conf.default_config_path() == tmp_path / "kitty.conf"


def test_default_config_path_uses_xdg_config_home_on_posix(monkeypatch, tmp_path):
    # A fake `os` module-level object, rather than monkeypatching the real
    # `os.name` — `kitty_conf.os` *is* the process-wide `os` module, so
    # mutating its `.name` briefly turns every `pathlib.Path()` call in the
    # process into a `WindowsPath`, which then fails to instantiate on a
    # non-Windows runner.
    fake_os = SimpleNamespace(name="posix", environ={"XDG_CONFIG_HOME": str(tmp_path)})
    monkeypatch.setattr(kitty_conf, "os", fake_os)
    assert kitty_conf.default_config_path() == tmp_path / "kitty" / "kitty.conf"


def test_default_config_path_falls_back_to_home_config_on_posix(monkeypatch):
    fake_os = SimpleNamespace(name="posix", environ={})
    monkeypatch.setattr(kitty_conf, "os", fake_os)
    expected = Path.home() / ".config" / "kitty" / "kitty.conf"
    assert kitty_conf.default_config_path() == expected


def test_default_config_path_uses_appdata_on_windows(monkeypatch, tmp_path):
    fake_os = SimpleNamespace(name="nt", environ={"APPDATA": str(tmp_path)})
    monkeypatch.setattr(kitty_conf, "os", fake_os)
    assert kitty_conf.default_config_path() == tmp_path / "kitty" / "kitty.conf"


def test_default_config_path_falls_back_without_appdata_on_windows(monkeypatch):
    fake_os = SimpleNamespace(name="nt", environ={})
    monkeypatch.setattr(kitty_conf, "os", fake_os)
    expected = Path.home() / "AppData" / "Roaming" / "kitty" / "kitty.conf"
    assert kitty_conf.default_config_path() == expected


def test_read_raw_returns_empty_string_when_file_missing(tmp_path):
    assert kitty_conf.read_raw(tmp_path / "missing.conf") == ""


def test_read_raw_returns_file_contents(tmp_path):
    conf = tmp_path / "kitty.conf"
    conf.write_text("shell zsh\n", encoding="utf-8")
    assert kitty_conf.read_raw(conf) == "shell zsh\n"


def test_default_value_returns_string_for_single_value_setting():
    setting = {"multi": False, "default": "11.0"}
    assert kitty_conf.default_value(setting) == "11.0"


def test_default_value_returns_only_add_to_default_entries_for_multi_setting():
    setting = {
        "multi": True,
        "defaults": [
            {"value": "A=1", "add_to_default": True},
            {"value": "B=2", "add_to_default": False},
        ],
    }
    assert kitty_conf.default_value(setting) == ["A=1"]


def test_reload_kitty_returns_false_on_windows(monkeypatch):
    monkeypatch.setattr(kitty_conf.os, "name", "nt")
    assert kitty_conf.reload_kitty() is False


def test_reload_kitty_returns_true_when_pkill_succeeds(monkeypatch):
    monkeypatch.setattr(kitty_conf.os, "name", "posix")
    monkeypatch.setattr(kitty_conf.subprocess, "run", lambda *a, **k: None)
    assert kitty_conf.reload_kitty() is True


def test_reload_kitty_returns_false_when_pkill_is_unavailable(monkeypatch):
    monkeypatch.setattr(kitty_conf.os, "name", "posix")

    def _raise(*a, **k):
        raise FileNotFoundError("pkill")

    monkeypatch.setattr(kitty_conf.subprocess, "run", _raise)
    assert kitty_conf.reload_kitty() is False


def test_kitty_available_true_when_which_finds_it(monkeypatch):
    monkeypatch.setattr(
        kitty_conf.shutil,
        "which",
        lambda name: "/usr/bin/kitty" if name == "kitty" else None,
    )
    assert kitty_conf.kitty_available() is True


def test_kitty_available_false_when_which_finds_nothing(monkeypatch):
    monkeypatch.setattr(kitty_conf.shutil, "which", lambda name: None)
    assert kitty_conf.kitty_available() is False


def test_generate_default_config_raises_when_kitty_missing(monkeypatch):
    monkeypatch.setattr(kitty_conf, "kitty_available", lambda: False)
    with pytest.raises(FileNotFoundError):
        kitty_conf.generate_default_config()


def test_generate_default_config_reads_back_kittys_output(monkeypatch):
    monkeypatch.setattr(kitty_conf, "kitty_available", lambda: True)
    monkeypatch.setattr(
        kitty_conf.shutil, "which", lambda name: "/bin/true" if name == "true" else None
    )
    written: dict[str, Path] = {}

    class _FakePopen:
        def __init__(self, cmd, env=None):
            written["conf_dir"] = Path(env["KITTY_CONFIG_DIRECTORY"])
            socket_arg = next(a for a in cmd if a.startswith("unix:"))
            Path(socket_arg.removeprefix("unix:")).touch()

        def terminate(self):
            pass

        def wait(self, timeout=None):
            pass

    def _fake_run(cmd, **kwargs):
        (written["conf_dir"] / "kitty.conf").write_text(
            "# some comment\nfont_size 11.0\n", encoding="utf-8"
        )
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(kitty_conf.subprocess, "Popen", _FakePopen)
    monkeypatch.setattr(kitty_conf.subprocess, "run", _fake_run)

    result = kitty_conf.generate_default_config(timeout=1.0)
    assert "font_size 11.0" in result


def test_generate_default_config_kills_kitty_if_it_ignores_terminate(monkeypatch):
    monkeypatch.setattr(kitty_conf, "kitty_available", lambda: True)
    monkeypatch.setattr(
        kitty_conf.shutil, "which", lambda name: "/bin/true" if name == "true" else None
    )
    written: dict[str, Path] = {}

    class _FakePopen:
        def __init__(self, cmd, env=None):
            written["conf_dir"] = Path(env["KITTY_CONFIG_DIRECTORY"])
            socket_arg = next(a for a in cmd if a.startswith("unix:"))
            Path(socket_arg.removeprefix("unix:")).touch()
            self._waited = False

        def terminate(self):
            pass

        def wait(self, timeout=None):
            if not self._waited:
                self._waited = True
                raise subprocess.TimeoutExpired(cmd="kitty", timeout=timeout)

        def kill(self):
            pass

    def _fake_run(cmd, **kwargs):
        (written["conf_dir"] / "kitty.conf").write_text(
            "font_size 11.0\n", encoding="utf-8"
        )
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(kitty_conf.subprocess, "Popen", _FakePopen)
    monkeypatch.setattr(kitty_conf.subprocess, "run", _fake_run)

    result = kitty_conf.generate_default_config(timeout=1.0)
    assert "font_size 11.0" in result


def test_generate_default_config_raises_if_socket_never_appears(monkeypatch):
    monkeypatch.setattr(kitty_conf, "kitty_available", lambda: True)
    monkeypatch.setattr(kitty_conf.shutil, "which", lambda name: None)

    class _FakePopen:
        def __init__(self, cmd, env=None):
            pass

        def terminate(self):
            pass

        def wait(self, timeout=None):
            pass

    monkeypatch.setattr(kitty_conf.subprocess, "Popen", _FakePopen)

    with pytest.raises(RuntimeError):
        kitty_conf.generate_default_config(timeout=0.1)


def test_generate_default_config_raises_if_kitty_writes_nothing(monkeypatch):
    monkeypatch.setattr(kitty_conf, "kitty_available", lambda: True)
    monkeypatch.setattr(kitty_conf.shutil, "which", lambda name: None)

    class _FakePopen:
        def __init__(self, cmd, env=None):
            socket_arg = next(a for a in cmd if a.startswith("unix:"))
            Path(socket_arg.removeprefix("unix:")).touch()

        def terminate(self):
            pass

        def wait(self, timeout=None):
            pass

    monkeypatch.setattr(kitty_conf.subprocess, "Popen", _FakePopen)
    monkeypatch.setattr(kitty_conf.subprocess, "run", lambda cmd, **kwargs: None)

    with pytest.raises(RuntimeError):
        kitty_conf.generate_default_config(timeout=1.0)
