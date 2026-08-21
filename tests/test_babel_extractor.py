import io
import json

from pb_kitty_config_studio.config._babel_extractor import extract_schema_json


def test_extract_schema_json_yields_group_titles_and_option_labels():
    data = {
        "groups": [
            {
                "title": "Group A",
                "options": [{"label": "Option A1"}, {"label": "Option A2"}],
                "subgroups": [
                    {
                        "title": "Subgroup A.1",
                        "options": [{"label": "Option A.1.1"}],
                        "subgroups": [],
                    }
                ],
            },
            {"title": "Group B", "options": [], "subgroups": []},
        ]
    }
    fileobj = io.BytesIO(json.dumps(data).encode("utf-8"))

    messages = list(extract_schema_json(fileobj, None, None, None))

    assert [m[2] for m in messages] == [
        "Group A",
        "Option A1",
        "Option A2",
        "Subgroup A.1",
        "Option A.1.1",
        "Group B",
    ]
    # (lineno, funcname, message, comments) — this extractor has no concept
    # of source location, so lineno/funcname/comments are always these.
    assert all(m[0] == 1 and m[1] is None and m[3] == [] for m in messages)
