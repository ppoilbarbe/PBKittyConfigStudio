"""Unit tests for schema_builder/kitty_python.py.

Pure, dependency-free module (no real kitty_source build needed — the
filesystem layout it inspects is faked via tmp_path) — see CODING.md's
"Testing schema_builder" section for why this file lives under tests/
rather than schema_builder/ (sys.path wiring in conftest.py).
"""

from __future__ import annotations

import kitty_python
import pytest


def test_bundled_python_returns_none_without_a_dependencies_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(kitty_python, "_KITTY_SRC", tmp_path / "kitty_source")
    assert kitty_python.bundled_python() is None


def test_bundled_python_returns_none_when_dependencies_dir_is_empty(
    monkeypatch, tmp_path
):
    kitty_src = tmp_path / "kitty_source"
    (kitty_src / "dependencies").mkdir(parents=True)
    monkeypatch.setattr(kitty_python, "_KITTY_SRC", kitty_src)
    assert kitty_python.bundled_python() is None


def test_bundled_python_finds_the_platform_directory_interpreter(monkeypatch, tmp_path):
    kitty_src = tmp_path / "kitty_source"
    py = kitty_src / "dependencies" / "linux-amd64" / "bin" / "python3"
    py.parent.mkdir(parents=True)
    py.touch()
    monkeypatch.setattr(kitty_python, "_KITTY_SRC", kitty_src)
    assert kitty_python.bundled_python() == py


def test_reexec_under_bundled_python_exits_when_kitty_source_not_built(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(kitty_python, "_KITTY_SRC", tmp_path / "kitty_source")
    with pytest.raises(SystemExit, match="kitty_source is not built yet"):
        kitty_python.reexec_under_bundled_python(str(tmp_path / "build_actions.py"))


def test_reexec_under_bundled_python_is_a_noop_when_already_under_it(
    monkeypatch, tmp_path
):
    kitty_src = tmp_path / "kitty_source"
    py = kitty_src / "dependencies" / "linux-amd64" / "bin" / "python3"
    py.parent.mkdir(parents=True)
    py.touch()
    monkeypatch.setattr(kitty_python, "_KITTY_SRC", kitty_src)
    monkeypatch.setattr(kitty_python.sys, "executable", str(py))

    def _boom(*a, **k):
        raise AssertionError("execve should not be called")

    monkeypatch.setattr(kitty_python.os, "execve", _boom)
    kitty_python.reexec_under_bundled_python(str(tmp_path / "build_actions.py"))


def test_reexec_under_bundled_python_execves_into_the_bundled_interpreter(
    monkeypatch, tmp_path
):
    kitty_src = tmp_path / "kitty_source"
    py = kitty_src / "dependencies" / "linux-amd64" / "bin" / "python3"
    py.parent.mkdir(parents=True)
    py.touch()
    monkeypatch.setattr(kitty_python, "_KITTY_SRC", kitty_src)
    monkeypatch.setattr(kitty_python.sys, "executable", "/usr/bin/python3")
    monkeypatch.setattr(kitty_python.sys, "argv", ["build_actions.py", "out.json"])

    calls = []
    monkeypatch.setattr(kitty_python.os, "execve", lambda *a, **k: calls.append((a, k)))

    script = str(tmp_path / "build_actions.py")
    kitty_python.reexec_under_bundled_python(script)

    assert len(calls) == 1
    (exe, argv, env), _kwargs = calls[0]
    assert exe == str(py)
    assert argv == [str(py), script, "out.json"]
    assert str(py.parent.parent / "lib") in env["LD_LIBRARY_PATH"]
