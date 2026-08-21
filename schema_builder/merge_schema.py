"""Merge a freshly extracted kitty skeleton with the app's previously
curated ``config/schema.json``, carrying forward the UI-only fields kitty
knows nothing about.

Pure and dependency-free (no kitty imports, no filesystem access) so it can
be unit-tested without ``kitty_source`` being built — see ``build_schema.py``
for the I/O (loading the existing file, backing it up, writing the result).

Every field kitty itself provides (``name``, ``ctype``, ``default``,
``choices``, ``description_html``, ...) is always taken from the fresh
*skeleton* — kitty is the source of truth for those and they're refreshed on
every run. Two fields are curator-owned, mandatory, and never inferred here:

* group ``icon`` — an emoji for the sidebar.
* option ``app_type`` / ``label`` — the GUI widget kind and its short
  display name; kitty's data has neither.

They default to the ``UNKNOWN`` sentinel unless a group/option of the same
``name`` already carried a real (non-``UNKNOWN``) value in *existing* — the
app refuses to start while any ``UNKNOWN`` remains (see
``config/__init__.py``), which is what forces a human to curate new entries
after a kitty update.

``allow_auto`` (relevant only for ``app_type == "font"``) and
``min``/``max``/``step`` (relevant only for ``app_type in ("int", "float")``)
are optional and situational: they are carried over verbatim when already
present, but never invented as ``UNKNOWN`` placeholders — most options don't
need them, and gating on irrelevant fields would make curation needlessly
noisy. A programmer adds them by hand once they've set the matching
``app_type``.

``choices`` is normally always taken fresh from kitty (it's kitty's own
declared enum for options that use its ``choices=`` mechanism — e.g.
``scrollbar``, ``cursor_shape``). But some options are conceptually a fixed
set of values without kitty declaring them that way (validated by a custom
parser function instead, e.g. ``active_tab_font_style``,
``macos_option_as_alt``): for those, a programmer can curate ``app_type:
"select"`` with a hand-written ``choices`` list, and it's preserved across
regenerations — kitty's own (empty) list never overwrites a non-empty
curated one.
"""

from __future__ import annotations

from typing import Any

UNKNOWN = "UNKNOWN"

_MANDATORY_OPTION_FIELDS = ("app_type", "label")
_OPTIONAL_OPTION_FIELDS = ("allow_auto", "min", "max", "step")


def _flatten_options(groups: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Index every option in *groups* (recursing into subgroups) by name.

    Kitty option names are stable, unique identifiers even when kitty
    reshuffles which top-level group an option lives under between
    versions — matching by name only (not "same group too") keeps curated
    fields attached to the right option across such reshuffles.
    """
    flat: dict[str, dict[str, Any]] = {}
    for group in groups:
        for option in group.get("options", []):
            flat[option["name"]] = option
        flat.update(_flatten_options(group.get("subgroups", [])))
    return flat


def _merge_option(
    option: dict[str, Any], old_options: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    old = old_options.get(option["name"])
    merged = dict(option)

    if not merged.get("choices") and old and old.get("choices"):
        merged["choices"] = old["choices"]

    for field in _MANDATORY_OPTION_FIELDS:
        value = old.get(field) if old else None
        merged[field] = value if value not in (None, UNKNOWN) else UNKNOWN

    for field in _OPTIONAL_OPTION_FIELDS:
        if old and field in old:
            merged[field] = old[field]

    return merged


def _merge_group(
    group: dict[str, Any],
    old_groups: dict[str, dict[str, Any]],
    old_options: dict[str, dict[str, Any]],
    *,
    top_level: bool,
) -> dict[str, Any]:
    merged = dict(group)
    if top_level:
        # Subgroups (e.g. "colors.table") render as in-page subsections, not
        # sidebar entries (see ui/main_window.py) — only top-level groups
        # need a sidebar icon.
        old_group = old_groups.get(group["name"])
        icon = old_group.get("icon") if old_group else None
        merged["icon"] = icon if icon not in (None, UNKNOWN) else UNKNOWN
    merged["options"] = [_merge_option(o, old_options) for o in group["options"]]
    merged["subgroups"] = [
        _merge_group(g, old_groups, old_options, top_level=False)
        for g in group["subgroups"]
    ]
    return merged


def _flatten_groups(groups: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    flat = {g["name"]: g for g in groups}
    for g in groups:
        flat.update(_flatten_groups(g.get("subgroups", [])))
    return flat


def merge_schema(
    skeleton: dict[str, Any], existing: dict[str, Any] | None
) -> dict[str, Any]:
    """Return *skeleton* (fresh from kitty) with curated fields carried over
    from *existing* (the app's current ``config/schema.json``, or ``None``
    on a first run) wherever a group/option of the same ``name`` already had
    one. Anything not carried over is set to the ``UNKNOWN`` sentinel (groups
    ``icon``; options ``app_type``/``label``).

    Options are matched by name across the *whole* file (not scoped to a
    single group) so curated fields survive kitty reshuffling which
    top-level group an option lives under; groups are matched by name too,
    for their ``icon``.
    """
    existing_groups = (existing or {}).get("groups", [])
    old_groups = _flatten_groups(existing_groups)
    old_options = _flatten_options(existing_groups)
    return {
        # Always fresh from kitty, like every other kitty-owned field —
        # never curator-owned, so no merging needed. Defaults to an empty
        # placeholder for skeletons that predate this field (or minimal
        # test fixtures) rather than raising.
        "information": skeleton.get(
            "information", {"total_parameters_detected": 0, "ignored_parameters": []}
        ),
        "groups": [
            _merge_group(g, old_groups, old_options, top_level=True)
            for g in skeleton["groups"]
        ],
    }
