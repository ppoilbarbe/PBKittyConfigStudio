"""Reading and editing kitty's ``map``/``mouse_map`` directives.

These two directives are structurally different from every other setting
``core/kitty_conf.py`` handles: they are kitty ``Mapping``s, not
``Option``/``MultiOption`` (see ``schema_builder/extract_definition.py``),
so they never appear in ``config/schema.json`` and are outside
``config.iter_settings()``. This module is a small, self-contained sibling
of ``kitty_conf.py`` rather than an extension of it: it duplicates that
module's "locate a directive's lines with a regex, rewrite them in place"
idiom instead of sharing code with it, because the shapes differ enough (a
bare directive keyword instead of a setting key, no "equals the schema
default => write commented-out" rule — a mapping has no default value) that
sharing would add coupling for no real benefit.

Only *active* lines are ever read: unlike a regular setting, a commented-out
``# map ...``/``# mouse_map ...`` line in a real kitty.conf is not a
disabled override waiting to be re-enabled — it is kitty's own
documentation of one of its *compiled-in* default bindings (see
``kitty.conf.types.Mapping.as_conf``), which applies regardless of what's
in the user's file. So there is nothing to "restore to default" here: an
empty list simply means no user overrides, and saving one always writes
every line active.
"""

from __future__ import annotations

import functools
import html
import re
from dataclasses import dataclass

from pb_kitty_config_studio.core import kitty_conf

_MAP_LINE_RE = re.compile(r"^[ \t]*map[ \t]+(.*)$", re.MULTILINE)
_MOUSE_MAP_LINE_RE = re.compile(r"^[ \t]*mouse_map[ \t]+(.*)$", re.MULTILINE)

_LEADING_OPTS_RE = re.compile(r"^(?:--\S+[ \t]+)*")
_NEXT_TOKEN_RE = re.compile(r"^(\S+)[ \t]*")

# One key: optional ``mod+`` prefixes, then either a key name (``f2``,
# ``equal``...) or any single character -- kitty accepts punctuation keys
# as-is (``kitty_mod+/``, ``ctrl+shift+)``, ``ctrl++``...). Keys of a
# multi-key sequence are joined by ``>``.
_SINGLE_KEY = r"(?:\w+\+)*(?:\w+|[^\s>])"
_KEY_SPEC_RE = re.compile(rf"^(?:--\S+[ \t]+)*{_SINGLE_KEY}(?:>{_SINGLE_KEY})*$")


@dataclass
class KeyMapping:
    """One ``map`` line: ``map {key} {action_line}``.

    ``key`` carries the key combination (or multi-key sequence, e.g.
    ``"ctrl+x>ctrl+s"``) and, verbatim, any leading ``--option[=value]``
    tokens (e.g. ``"--new-mode=x kitty_mod+f2"``) — kitty's own map option
    grammar is rich enough (``--when-focus-on``, ``--new-mode``, ``--mode``,
    …) that modelling it as separate fields isn't worth it; it round-trips
    as free text instead.

    ``action_line`` is the rest of the line, unparsed — some actions (e.g.
    ``send_text``) take raw text to the end of the line, so it is never
    re-tokenized beyond the one ``split(maxsplit=1)`` the edit dialog does
    to separate the action name from its arguments for display.
    """

    key: str
    action_line: str


@dataclass
class MouseMapping:
    """One ``mouse_map`` line: ``mouse_map {button} {event} {modes} {action_line}``."""

    button: str
    event: str
    modes: str
    action_line: str


def looks_like_key_spec(text: str) -> bool:
    """Best-effort, non-authoritative check that *text* resembles a kitty
    key spec (optionally prefixed by ``--option`` tokens).

    kitty's real key-name grammar (special key names, macOS aliases,
    keyboard modes, …) is too rich to validate reliably client-side; this
    is used only to show a non-blocking hint in the UI, never to reject a
    value the user wants to save.
    """
    return bool(_KEY_SPEC_RE.match(text.strip()))


def looks_like_incomplete_key_spec(text: str) -> bool:
    """Whether *text* is a key spec still being typed: it ends right after a
    modifier's ``+`` or a sequence's ``>`` (``kitty_mod+``, ``ctrl+x>``)
    and would be valid once a key is added.

    Lets a live hint stay quiet while the user is mid-way through typing a
    combination, instead of flashing a warning at every ``+``.
    """
    stripped = text.strip()
    return stripped.endswith(("+", ">")) and looks_like_key_spec(stripped + "a")


def _split_key_and_action(content: str) -> tuple[str, str] | None:
    opts_match = _LEADING_OPTS_RE.match(content)
    rest = content[opts_match.end() :]
    key_match = _NEXT_TOKEN_RE.match(rest)
    if not key_match:
        return None
    key = (opts_match.group(0) + key_match.group(1)).rstrip()
    action_line = rest[key_match.end() :]
    return key, action_line


def parse_key_mappings(config_text: str) -> list[KeyMapping]:
    """Return every active ``map`` line, in file order."""
    result: list[KeyMapping] = []
    for m in _MAP_LINE_RE.finditer(config_text):
        split = _split_key_and_action(m.group(1))
        if split is None:
            continue
        key, action_line = split
        result.append(KeyMapping(key=key, action_line=action_line))
    return result


def parse_mouse_mappings(config_text: str) -> list[MouseMapping]:
    """Return every active ``mouse_map`` line, in file order."""
    result: list[MouseMapping] = []
    for m in _MOUSE_MAP_LINE_RE.finditer(config_text):
        parts = m.group(1).split(maxsplit=3)
        if len(parts) < 3:
            continue
        button, event, modes = parts[0], parts[1], parts[2]
        action_line = parts[3] if len(parts) > 3 else ""
        result.append(
            MouseMapping(
                button=button, event=event, modes=modes, action_line=action_line
            )
        )
    return result


def _rewrite_directive_lines(config_text: str, directive: str, lines: list[str]) -> str:
    """Remove every active-or-commented *directive* line and reinsert
    *lines* (already-formatted, one per line) at the position of the first
    line removed — or append them if there was none. Mirrors the
    multi-value strategy in ``kitty_conf.apply_settings``.
    """
    all_regex = re.compile(rf"^[ \t]*#?[ \t]*{directive}(?:[ \t]+.*)?\n?", re.MULTILINE)
    first_match = all_regex.search(config_text)
    replacement = "\n".join(lines)

    if first_match:
        rest = all_regex.sub("", config_text[first_match.end() :], count=0)
        if lines:
            return config_text[: first_match.start()] + replacement + "\n" + rest
        return config_text[: first_match.start()] + rest

    if lines:
        return config_text + f"\n{replacement}"
    return config_text


def apply_key_mappings(config_text: str, mappings: list[KeyMapping]) -> str:
    """Return *config_text* with every ``map`` line replaced by *mappings*."""
    lines = [f"map {m.key} {m.action_line}".rstrip() for m in mappings]
    return _rewrite_directive_lines(config_text, "map", lines)


def apply_mouse_mappings(config_text: str, mappings: list[MouseMapping]) -> str:
    """Return *config_text* with every ``mouse_map`` line replaced by *mappings*."""
    lines = [
        f"mouse_map {m.button} {m.event} {m.modes} {m.action_line}".rstrip()
        for m in mappings
    ]
    return _rewrite_directive_lines(config_text, "mouse_map", lines)


# -- Default bindings reference (Mappings tab's "Default Bindings…" window) --
#
# kitty documents every one of its compiled-in map/mouse_map bindings as
# commented-out lines in the example config it generates
# (kitty_conf.generate_default_config(), see kitty.conf.types.Mapping.as_conf
# on the kitty side) — grouped under "#: Title {{{" / "#: }}}" sections, each
# entry preceded by a one-line "#: <short text>" title and optionally
# followed (after a blank line) by a "#::  <long text>" description. This is
# read-only reference data, purely for display/copy-paste: it is never fed
# back into parse_key_mappings()/apply_key_mappings().

_GROUP_OPEN_RE = re.compile(r"^#: (.+) \{\{\{$")
_GROUP_CLOSE_RE = re.compile(r"^#: \}\}\}$")
_SHORT_TEXT_RE = re.compile(r"^#: (.+)$")

_DEFAULT_DIRECTIVE_RE = {
    "map": re.compile(r"^# map (.+)$"),
    "mouse_map": re.compile(r"^# mouse_map (.+)$"),
}

# A default entry: (group title, short title, raw "map .../mouse_map ..."
# lines, raw "#::"-stripped description lines yet to be split into blocks).
_DefaultEntry = tuple[str, str, list[str], list[str]]


def _group_breadcrumbs(lines: list[str]) -> list[str]:
    """Return, for each line index, the title of the innermost ``{{{``
    group still open at that line (``""`` outside any group)."""
    stack: list[str] = []
    breadcrumbs: list[str] = []
    for line in lines:
        open_match = _GROUP_OPEN_RE.match(line)
        close_match = _GROUP_CLOSE_RE.match(line)
        if open_match:
            stack.append(open_match.group(1))
            breadcrumbs.append(stack[-1])
        elif close_match:
            breadcrumbs.append(stack[-1] if stack else "")
            if stack:
                stack.pop()
        else:
            breadcrumbs.append(stack[-1] if stack else "")
    return breadcrumbs


def _parse_default_entries(raw: str, directive: str) -> list[_DefaultEntry]:
    """Extract every default *directive* (``"map"``/``"mouse_map"``) entry
    from *raw* (``kitty_conf.generate_default_config()``'s output).

    Groups also contain regular ``Option`` documentation in the same
    ``#:``/``#::`` shape, so entries are found by locating each block of
    consecutive ``# {directive} ...`` lines and looking only at its
    immediate surroundings (nearest preceding ``#:`` title, immediately
    following ``#::`` lines) rather than assuming a whole group is made of
    mappings.
    """
    lines = raw.splitlines()
    breadcrumbs = _group_breadcrumbs(lines)
    directive_re = _DEFAULT_DIRECTIVE_RE[directive]
    n = len(lines)

    entries: list[_DefaultEntry] = []
    i = 0
    while i < n:
        if not directive_re.match(lines[i]):
            i += 1
            continue

        start = i
        mapping_lines: list[str] = []
        while i < n and directive_re.match(lines[i]):
            mapping_lines.append(lines[i][2:])  # strip the leading "# "
            i += 1
        end = i

        j = start - 1
        while j >= 0 and lines[j].strip() == "":
            j -= 1
        short_text = ""
        if j >= 0:
            short_match = _SHORT_TEXT_RE.match(lines[j])
            if (
                short_match
                and not _GROUP_OPEN_RE.match(lines[j])
                and not _GROUP_CLOSE_RE.match(lines[j])
            ):
                short_text = short_match.group(1)

        # The description itself can contain blank lines (paragraph breaks,
        # or around an indented ``::`` example) that are *not* themselves
        # "#::"-prefixed — only a line that is neither blank nor "#::"
        # ends the block (the next entry's own "#:" title, a group close,
        # or unrelated Option content).
        k = end
        long_lines: list[str] = []
        while k < n:
            line = lines[k]
            if line.strip() == "":
                long_lines.append("")
            elif line.startswith("#::"):
                long_lines.append(line[3:])
            else:
                break
            k += 1

        entries.append((breadcrumbs[start], short_text, mapping_lines, long_lines))
    return entries


def _split_long_text_blocks(raw_lines: list[str]) -> list[tuple[str, str]]:
    """Split a mapping's ``#::``-stripped description lines into
    ``("text", paragraph)`` / ``("pre", verbatim example)`` blocks.

    kitty's writer prefixes every description line with exactly 2 spaces;
    a literal/example line (from an RST ``::`` block) carries its own
    original indentation on top of that, so 3+ leading spaces here means
    "verbatim example", not prose. A bare ``#::`` line (empty after
    stripping) is a paragraph break.
    """
    blocks: list[tuple[str, str]] = []
    prose: list[str] = []
    pre: list[str] = []

    def flush_prose() -> None:
        if prose:
            blocks.append(("text", " ".join(prose)))
            prose.clear()

    def flush_pre() -> None:
        if pre:
            blocks.append(("pre", "\n".join(pre)))
            pre.clear()

    for raw_line in raw_lines:
        if raw_line == "":
            flush_prose()
            flush_pre()
        elif raw_line.startswith("   "):
            flush_prose()
            pre.append(raw_line[2:])
        else:
            # kitty's writer always prefixes every description line with
            # exactly 2 spaces (verified against the real fixture) — a
            # shorter prefix never occurs.
            flush_pre()
            prose.append(raw_line[2:].strip())
    flush_prose()
    flush_pre()
    return blocks


def _render_default_bindings_sections(
    entries: list[_DefaultEntry],
) -> tuple[tuple[str, str], ...]:
    sections: list[tuple[str, list[str]]] = []
    for group, short_text, mapping_lines, long_lines in entries:
        if not sections or sections[-1][0] != group:
            sections.append((group, []))
        parts = sections[-1][1]
        if short_text:
            parts.append(f"<h3>{html.escape(short_text)}</h3>")
        code = "\n".join(html.escape(line) for line in mapping_lines)
        parts.append(f"<pre>{code}</pre>")
        for kind, content in _split_long_text_blocks(long_lines):
            tag = "pre" if kind == "pre" else "p"
            parts.append(f"<{tag}>{html.escape(content)}</{tag}>")
    return tuple((title, "\n".join(parts)) for title, parts in sections)


@functools.lru_cache(maxsize=2)
def default_bindings_sections(directive: str) -> tuple[tuple[str, str], ...]:
    """Reference of kitty's compiled-in default ``map``/``mouse_map``
    bindings (*directive* is ``"map"`` or ``"mouse_map"``) — real,
    copy-pasteable examples, as ``(section title, section body HTML)``
    pairs grouped the same way kitty's own example config is (the title is
    plain text, the body ready-to-display HTML). Built from
    ``kitty_conf.generate_default_config()`` (itself cached: asking for
    both directives in one session still triggers only one subprocess
    call) and cached again here per directive, so repeated clicks on the
    Mappings tab's "Default Bindings…" button never re-parse.
    """
    raw = kitty_conf.generate_default_config()
    entries = _parse_default_entries(raw, directive)
    return _render_default_bindings_sections(entries)
