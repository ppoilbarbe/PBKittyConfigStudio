"""Turn kitty's own action registry into a JSON-friendly skeleton for
``config/actions.json`` — see ``build_actions.py``.

Pure by design (no kitty import): takes plain data already extracted from
``kitty.actions`` as parameters, so it's testable without a built
``kitty_source`` the same way ``merge_schema.py``/``rst_clean.py`` are (see
``CODING.md``'s "Testing schema_builder" section).
"""

from __future__ import annotations

from typing import Any

from rst_clean import clean_long_text


def build_actions_skeleton(
    actions_by_group: dict[str, list[Any]], group_titles: dict[str, str]
) -> dict[str, Any]:
    """Return ``{"groups": [{"code", "title", "actions": [...]}]}``.

    *actions_by_group* is kitty's own ``kitty.actions.get_all_actions()``
    result: a dict mapping a group code (e.g. ``"cp"``) to a list of
    ``(name, group, short_help, long_help)`` tuples (kitty's ``Action``
    namedtuple — indexable the same way as a plain 4-item sequence, which is
    exactly what a JSON round-trip of it would also give).

    *group_titles* is kitty's own ``kitty.actions.groups`` dict, mapping the
    same group codes to a human-readable title (e.g. ``"cp": "Copy/paste"``)
    in kitty's own deliberate display order — groups are emitted in that
    order, skipping any with no actions in *actions_by_group* (kitty
    currently declares a couple, e.g. ``"fs"``/``"session"``, with none).

    Both ``short_help`` and ``long_help`` carry the same RST vocabulary as
    option ``long_text`` (inline roles, ``::`` literal blocks — e.g.
    ``:kbd:`ctrl+c``` shows up in several ``short_help`` strings), so both
    go through ``clean_long_text()``: ``short_help_html`` is always exactly
    one ``<p>...</p>`` (a short_help is always a single line), safe to
    insert directly without re-wrapping.
    """
    groups: list[dict[str, Any]] = []
    for code, title in group_titles.items():
        group_actions = actions_by_group.get(code)
        if not group_actions:
            continue
        groups.append(
            {
                "code": code,
                "title": title,
                "actions": [
                    {
                        "name": name,
                        "short_help_html": clean_long_text(short_help),
                        "long_help_html": clean_long_text(long_help),
                    }
                    for name, _group, short_help, long_help in group_actions
                ],
            }
        )
    return {"groups": groups}
