"""Babel extraction method for ``config/schema.json``.

Registered in ``babel.cfg`` — ``schema.json`` isn't Python source (it holds
no ``_()`` calls, unlike the old ``schema.py``), so pybabel's default
extractor can't find its translatable strings on its own. This one walks
the schema and yields each group's ``title`` and each option's ``label`` as
a message to translate.

Kitty's long ``description_html`` prose is deliberately *not* extracted:
it's English-only, straight from kitty's own docs, and too much volume to
translate reliably (see ``CODING.md``).
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

_Message = tuple[int, "str | None", str, list[str]]


def extract_schema_json(
    fileobj: Any, keywords: Any, comment_tags: Any, options: Any
) -> Iterable[_Message]:
    data = json.load(fileobj)

    def walk(groups: list[dict[str, Any]]) -> Iterable[_Message]:
        for group in groups:
            yield 1, None, group["title"], []
            for option in group["options"]:
                yield 1, None, option["label"], []
            yield from walk(group["subgroups"])

    yield from walk(data["groups"])
