"""Walk kitty's real ``Definition`` object graph into a plain, JSON-friendly
skeleton of its groups and options.

This module must run under the Python interpreter that kitty's own
``kitty.fast_data_types`` C extension was linked against (see
``build_schema.py``, which re-execs into it automatically) — it imports
``kitty.conf.types`` to recognise the object kinds kitty builds from
``kitty/options/definition.py``.

Only plain settings are kept (``Option``/``MultiOption``): key bindings
(``Mapping``/``ShortcutMapping``/``MouseMapping``/``Action``) have a
structure that doesn't fit a simple key/value settings form and are out of
scope for this GUI; their count is still reported per group for visibility.

``Option`` items kitty itself marks as undocumented (``documented=False`` —
e.g. the 240 ``color16``..``color255`` extended-palette slots, never meant
to be edited individually) are skipped too: they'd otherwise dominate the
skeleton with entries no one curates by hand. ``MultiOption`` items have no
such per-option flag and are always kept (there are only 12 of them and all
are legitimate user-facing settings).

The returned skeleton carries a top-level ``information`` section (sibling
of ``groups``) reporting how many ``Option``/``MultiOption`` parameters
kitty declares in total (kept + ignored) and the names of the ones skipped
for being undocumented — key/mouse bindings aren't parameters and are never
counted there.
"""

from __future__ import annotations

from typing import Any

from kitty.conf.types import Group, MultiOption, Option
from rst_clean import clean_long_text


def _option_dict(opt: Option | MultiOption) -> dict[str, Any]:
    d: dict[str, Any] = {
        "name": opt.name,
        "multi": isinstance(opt, MultiOption),
        "ctype": opt.ctype,
        "has_secret": opt.has_secret,
        "description_html": clean_long_text(opt.long_text),
    }
    if isinstance(opt, Option):
        # A regular, single-valued setting.
        d["default"] = opt.defval_as_string
        d["choices"] = list(opt.choices)
        d["documented"] = opt.documented
        d["is_color_table_color"] = opt.is_color_table_color
    else:
        # A repeatable directive (e.g. `env`, `symbol_map`): kitty declares
        # its default(s) and any documented examples as a list of values,
        # not a single scalar.
        d["defaults"] = [
            {
                "value": mv.defval_as_str,
                "add_to_default": mv.add_to_default,
                "documented": mv.documented,
            }
            for mv in opt.items
        ]
    return d


def _is_kept_option(it: Any) -> bool:
    if isinstance(it, MultiOption):
        return True
    if isinstance(it, Option):
        return it.documented
    return False


def _walk_parameters(group: Group) -> tuple[list[str], list[str]]:
    """Recursively collect the names of every ``Option``/``MultiOption`` in
    *group* and its subgroups, split into (kept, ignored).

    "Ignored" here means specifically an undocumented ``Option`` (kitty
    provides no such per-item flag for key/mouse bindings, which aren't
    parameters at all and are never counted here — see the module
    docstring).
    """
    kept: list[str] = []
    ignored: list[str] = []
    for it in group.items:
        if isinstance(it, Group):
            sub_kept, sub_ignored = _walk_parameters(it)
            kept.extend(sub_kept)
            ignored.extend(sub_ignored)
        elif isinstance(it, MultiOption):
            kept.append(it.name)
        elif isinstance(it, Option):
            (kept if it.documented else ignored).append(it.name)
    return kept, ignored


def _group_dict(group: Group) -> dict[str, Any]:
    options = [_option_dict(it) for it in group.items if _is_kept_option(it)]
    subgroups = [_group_dict(it) for it in group.items if isinstance(it, Group)]
    skipped = sum(
        1 for it in group.items if not isinstance(it, Group) and not _is_kept_option(it)
    )
    return {
        "name": group.name,
        "title": group.title,
        "description_html": clean_long_text(group.start_text)
        if group.start_text
        else "",
        "options": options,
        "subgroups": subgroups,
        "skipped_non_option_items": skipped,
    }


def build_skeleton(definition: Any) -> dict[str, Any]:
    """Return a JSON-serializable skeleton of *definition* (a kitty
    ``kitty.conf.types.Definition``, e.g. ``kitty.options.definition.definition``).
    """
    root_groups = [g for g in definition.root_group.items if isinstance(g, Group)]

    kept_names: list[str] = []
    ignored_names: list[str] = []
    for g in root_groups:
        kept, ignored = _walk_parameters(g)
        kept_names.extend(kept)
        ignored_names.extend(ignored)

    return {
        "information": {
            "total_parameters_detected": len(kept_names) + len(ignored_names),
            "ignored_parameters": sorted(ignored_names),
        },
        "groups": [_group_dict(g) for g in root_groups],
    }
