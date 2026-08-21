"""Convert kitty's RST ``long_text`` option descriptions into clean HTML.

Handles exactly the RST vocabulary used by ``kitty/options/definition.py``
(see kitty's own ``docs/conf.py`` for the custom Sphinx roles it registers):
inline roles, inline literals, emphasis/strong, and indented literal blocks
introduced by ``::``. Cross-reference roles (``:opt:``, ``:ref:``, ``:doc:``,
...) are reduced to their plain visible label since we have no document to
resolve their target against; ``:link:`` and ``:disc:`` become real ``<a>``
tags since both carry (or can derive) a real URL.
"""

from __future__ import annotations

import html
import re
import textwrap

# Roles naming a technical identifier (an option, file, command, env var,
# CLI flag, action or shortcut name, program): rendered as <code>.
_CODE_ROLES = frozenset(
    {"code", "command", "file", "envvar", "option", "opt", "program", "ac", "sc"}
)
_KBD_ROLES = frozenset({"kbd"})
_EM_ROLES = frozenset({"italic", "term"})
# Cross-references to other doc sections we can't resolve: keep the label,
# drop the reference itself.
_STRIP_ROLES = frozenset({"ref", "doc"})

# `:disc:`N`` links to a GitHub discussion (see docs/conf.py `extlinks`).
_DISC_URL = "https://github.com/kovidgoyal/kitty/discussions/{}"

_TOKEN_RE = re.compile(
    r"(?P<role>:(?P<role_name>[a-z]+):`(?P<role_content>[^`]*)`)"
    r"|(?P<literal>``(?P<literal_content>[^`]+)``)"
    r"|(?P<bold>\*\*(?P<bold_content>[^*]+)\*\*)"
    r"|(?P<emphasis>(?<!\*)\*(?P<em_content>[^\s*][^*]*?)\*(?!\*))"
)
_LINK_TARGET_RE = re.compile(r"^(?P<label>.*?)\s*<(?P<target>[^<>]+)>$")


def _split_label_target(content: str) -> tuple[str, str | None]:
    m = _LINK_TARGET_RE.match(content)
    if m:
        return m.group("label"), m.group("target")
    return content, None


def _render_role(role: str, content: str) -> str:
    label, target = _split_label_target(content)
    label_html = html.escape(label, quote=False)
    if role == "link":
        url = html.escape(target or label, quote=True)
        return f'<a href="{url}" target="_blank" rel="noopener">{label_html}</a>'
    if role == "disc":
        url = html.escape(_DISC_URL.format(target or label), quote=True)
        return f'<a href="{url}" target="_blank" rel="noopener">{label_html}</a>'
    if role in _CODE_ROLES:
        return f"<code>{label_html}</code>"
    if role in _KBD_ROLES:
        return f"<kbd>{label_html}</kbd>"
    if role in _EM_ROLES:
        return f"<em>{label_html}</em>"
    if role in _STRIP_ROLES:
        return label_html
    # Unknown role: fall back to the plain label rather than fail.
    return label_html


def _inline(text: str) -> str:
    out: list[str] = []
    pos = 0
    for m in _TOKEN_RE.finditer(text):
        out.append(html.escape(text[pos : m.start()], quote=False))
        if m.group("role"):
            out.append(_render_role(m.group("role_name"), m.group("role_content")))
        elif m.group("literal"):
            out.append(
                f"<code>{html.escape(m.group('literal_content'), quote=False)}</code>"
            )
        elif m.group("bold"):
            out.append(
                f"<strong>{html.escape(m.group('bold_content'), quote=False)}</strong>"
            )
        elif m.group("emphasis"):
            out.append(f"<em>{html.escape(m.group('em_content'), quote=False)}</em>")
        pos = m.end()
    out.append(html.escape(text[pos:], quote=False))
    return "".join(out)


def clean_long_text(raw: str) -> str:
    """Return *raw* kitty RST prose as a small string of HTML block elements.

    Plain paragraphs become ``<p>``; an indented block introduced by a
    trailing ``::`` becomes ``<pre><code>``. Inline roles/markup are
    resolved via :func:`_inline`.
    """
    text = textwrap.dedent(raw).strip("\n")
    if not text:
        return ""
    lines = text.split("\n")
    n = len(lines)
    blocks: list[str] = []
    paragraph: list[str] = []

    def flush_paragraph(drop_trailing_colon_colon: bool = False) -> None:
        if not paragraph:
            return
        joined = " ".join(line.strip() for line in paragraph)
        if drop_trailing_colon_colon:
            joined = joined[:-2].rstrip()
            if joined and not joined.endswith(":"):
                joined += ":"
        if joined:
            blocks.append(f"<p>{_inline(joined)}</p>")
        paragraph.clear()

    i = 0
    while i < n:
        line = lines[i]
        if not line.strip():
            flush_paragraph()
            i += 1
            continue
        paragraph.append(line)
        starts_literal_block = line.rstrip().endswith("::") and (
            i + 1 >= n
            or not lines[i + 1].strip()
            or lines[i + 1].startswith((" ", "\t"))
        )
        if starts_literal_block:
            flush_paragraph(drop_trailing_colon_colon=True)
            i += 1
            while i < n and not lines[i].strip():
                i += 1
            literal_lines: list[str] = []
            while i < n and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                literal_lines.append(lines[i])
                i += 1
            literal = textwrap.dedent("\n".join(literal_lines)).strip("\n")
            if literal:
                blocks.append(
                    f"<pre><code>{html.escape(literal, quote=False)}</code></pre>"
                )
            continue
        i += 1
    flush_paragraph()
    return "\n".join(blocks)
