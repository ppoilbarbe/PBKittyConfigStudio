"""Unit tests for schema_builder/rst_clean.py.

Pure, dependency-free module (stdlib only) — no kitty_source build needed.
See CODING.md's "Testing schema_builder" section for why this file lives
under tests/ rather than schema_builder/ (sys.path wiring in conftest.py).
"""

from __future__ import annotations

from rst_clean import clean_long_text


def test_empty_text_returns_empty_string():
    assert clean_long_text("") == ""
    assert clean_long_text("   \n  \n") == ""


def test_single_paragraph_is_wrapped_in_p():
    assert clean_long_text("Hello world.") == "<p>Hello world.</p>"


def test_multiple_lines_of_one_paragraph_are_joined_with_spaces():
    assert clean_long_text("Hello\nworld.") == "<p>Hello world.</p>"


def test_blank_line_separates_paragraphs():
    result = clean_long_text("First paragraph.\n\nSecond paragraph.")
    assert result == "<p>First paragraph.</p>\n<p>Second paragraph.</p>"


def test_common_leading_whitespace_is_dedented():
    raw = "    Indented text.\n    Second line."
    assert clean_long_text(raw) == "<p>Indented text. Second line.</p>"


def test_html_special_characters_are_escaped():
    assert clean_long_text("a < b & c > d") == "<p>a &lt; b &amp; c &gt; d</p>"


def test_inline_literal_becomes_code():
    assert (
        clean_long_text("Use ``kitty.conf``.") == "<p>Use <code>kitty.conf</code>.</p>"
    )


def test_bold_becomes_strong():
    assert clean_long_text("**Warning**: careful.") == (
        "<p><strong>Warning</strong>: careful.</p>"
    )


def test_emphasis_becomes_em():
    assert clean_long_text("This is *important*.") == (
        "<p>This is <em>important</em>.</p>"
    )


def test_code_role_becomes_code():
    assert clean_long_text(":opt:`font_size`") == "<p><code>font_size</code></p>"
    assert clean_long_text(":file:`kitty.conf`") == "<p><code>kitty.conf</code></p>"
    assert clean_long_text(":command:`ls`") == "<p><code>ls</code></p>"


def test_kbd_role_becomes_kbd():
    assert clean_long_text(":kbd:`ctrl+c`") == "<p><kbd>ctrl+c</kbd></p>"


def test_strip_roles_keep_only_the_label():
    assert clean_long_text(":ref:`some-section`") == "<p>some-section</p>"
    assert clean_long_text(":doc:`the guide`") == "<p>the guide</p>"


def test_unknown_role_falls_back_to_plain_label():
    assert clean_long_text(":madeuprole:`text`") == "<p>text</p>"


def test_link_role_with_explicit_label_and_target():
    result = clean_long_text(":link:`kitty docs <https://sw.kovidgoyal.net/kitty>`")
    assert result == (
        '<p><a href="https://sw.kovidgoyal.net/kitty" target="_blank"'
        ' rel="noopener">kitty docs</a></p>'
    )


def test_link_role_without_a_separate_label_uses_the_url_as_label():
    result = clean_long_text(":link:`https://sw.kovidgoyal.net/kitty`")
    assert result == (
        '<p><a href="https://sw.kovidgoyal.net/kitty" target="_blank"'
        ' rel="noopener">https://sw.kovidgoyal.net/kitty</a></p>'
    )


def test_disc_role_becomes_a_github_discussion_link():
    result = clean_long_text(":disc:`123`")
    assert result == (
        '<p><a href="https://github.com/kovidgoyal/kitty/discussions/123"'
        ' target="_blank" rel="noopener">123</a></p>'
    )


def test_literal_block_after_double_colon_becomes_pre_code():
    raw = "Example::\n\n    some code\n    more code\n"
    result = clean_long_text(raw)
    assert result == ("<p>Example:</p>\n<pre><code>some code\nmore code</code></pre>")


def test_lone_double_colon_line_produces_no_empty_paragraph():
    raw = "::\n\n    literal only\n"
    result = clean_long_text(raw)
    assert result == "<pre><code>literal only</code></pre>"


def test_literal_block_content_is_html_escaped():
    raw = "See::\n\n    if a < b:\n        pass\n"
    result = clean_long_text(raw)
    assert "if a &lt; b:" in result
    assert "<pre><code>" in result
