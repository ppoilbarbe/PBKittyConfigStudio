from __future__ import annotations

import argparse

import pytest

from pb_kitty_config_studio.argparse_qt import add_qt_arguments


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    add_qt_arguments(parser)
    return parser


def test_qt_args_default_to_empty_list():
    ns = _parser().parse_args([])
    assert ns.qt_args == []


def test_value_taking_qt_option_becomes_a_single_dash_pair():
    ns = _parser().parse_args(["--style", "fusion"])
    assert ns.qt_args == ["-style", "fusion"]


def test_flag_only_qt_option_becomes_a_single_dash_token():
    ns = _parser().parse_args(["--reverse"])
    assert ns.qt_args == ["-reverse"]


def test_multiple_qt_options_accumulate_in_order():
    ns = _parser().parse_args(["--style", "fusion", "--reverse", "--platform", "xcb"])
    assert ns.qt_args == ["-style", "fusion", "-reverse", "-platform", "xcb"]


def test_unknown_option_is_rejected_rather_than_silently_forwarded():
    with pytest.raises(SystemExit):
        _parser().parse_args(["--not-a-real-option"])


def test_qt_options_are_hidden_from_the_usage_line(capsys):
    _parser().print_usage()
    assert "--style" not in capsys.readouterr().out


def test_qt_options_group_appears_in_full_help(capsys):
    _parser().print_help()
    help_text = capsys.readouterr().out
    assert "Qt options" in help_text
    assert "--style" in help_text
