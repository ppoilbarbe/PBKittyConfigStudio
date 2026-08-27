"""Reference HTML for kitty's action registry (``config/actions.json``).

The data is pre-generated at build time by ``schema_builder/build_actions.py``
directly from kitty's own ``kitty.actions.get_all_actions()`` — including
each action's description, already cleaned from RST to HTML by
``schema_builder/rst_clean.py``. This module does no parsing at all, only
assembly: turn the already-clean groups/actions into one HTML fragment for
the Mappings tab's "Default Bindings…" window's "Actions" tab.
"""

from __future__ import annotations

import functools
import html

from pb_kitty_config_studio.config import load_actions


@functools.lru_cache(maxsize=1)
def actions_reference_html() -> str:
    """HTML reference of every kitty action, grouped the same way kitty's
    own action registry is (``config/actions.json``'s declared group
    order). Cached: the data is static for the lifetime of the process.
    """
    parts: list[str] = []
    for group in load_actions()["groups"]:
        parts.append(f"<h2>{html.escape(group['title'])}</h2>")
        for action in group["actions"]:
            parts.append(f"<h3><code>{html.escape(action['name'])}</code></h3>")
            parts.append(action["short_help_html"])
            if action["long_help_html"]:
                parts.append(action["long_help_html"])
    return "\n".join(parts)
