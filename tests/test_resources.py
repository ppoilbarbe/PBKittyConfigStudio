from pb_kitty_config_studio import resources

_GETTERS = [
    resources.icon_path,
    resources.cancel_icon_path,
    resources.refresh_icon_path,
    resources.quit_icon_path,
    resources.save_icon_path,
    resources.save_as_icon_path,
    resources.help_about_icon_path,
    resources.clear_config_icon_path,
    resources.previous_icon_path,
    resources.preferences_icon_path,
    resources.help_documentation_icon_path,
    resources.help_options_icon_path,
    resources.next_icon_path,
    resources.search_icon_path,
    resources.expand_all_icon_path,
    resources.collapse_all_icon_path,
]


def test_icon_paths_point_to_existing_bundled_files():
    for getter in _GETTERS:
        path = getter()
        assert path is not None
        assert path.is_file()


def test_icon_paths_return_none_when_file_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(resources, "_DIR", tmp_path)
    for getter in _GETTERS:
        assert getter() is None
