# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Setting for the `confirm_quit_on_logout` option (Confirm Quit On Logout,
  macOS only) introduced by kitty after 0.51.1.
- **CI**: failed jobs are re-run automatically when GitHub had no runner
  available (frequent with macOS arm64), up to 10 attempts in total.

### Changed

- Generated data refreshed from kitty master `4d9046fe6` (0.51.1+974,
  previously `84a6e2096`, 0.51.1+278; kitty still reports itself as 0.51.1
  until its next release): `schema.json` (`scrollback_pager` now defaults to
  `kitten pager`, help text fixes), `actions.json` (new actions
  `next_float` and `previous_float`, extended help for `command_palette`,
  `kitten` and `toggle_floating_window`), `kitty_default.conf` and
  `kitty_version.json`.
- Lint: ruff's rule families are now added with `extend-select` on top of
  ruff's own default set instead of replacing it with `select`, and the
  pre-commit hooks are bumped (ruff 0.17.8, markdownlint-cli2 0.25.0, now
  run on the Node.js LTS release). The
  issues the extra rules raised are fixed: helper scripts with a shebang
  are now executable, backup timestamps use a timezone-aware local time,
  and stale `# noqa` comments are gone.

## [[0.7.0]](https://github.com/ppoilbarbe/PBKittyConfigStudio/compare/v0.6.0...v0.7.0) - 2026-11-29

### Added

- Settings for the 8 options introduced by kitty 0.51.1:
  `detect_url_regex` (URL Detection Regex), `hyperlink_target_position`
  (Hyperlink Target Position), `render_interval` (Render Interval),
  `gpu_driver` (GPU Drivers), `window_border_radius` (Border Radius),
  `collapse_window_margins` (Collapse Window Margins),
  `restore_session_after_logout` (Restore Session After Logout) and
  `ime_preedit_style` (IME Pre-edit Style).
- "Default Bindings…" window: every tab is now split into collapsible
  sections (one per kitty group, e.g. "Clipboard", "Scrolling"), collapsed
  by default; clicking a section heading expands or collapses it
  (`ui/main_window.py:_CollapsibleSectionsBrowser`). New "Expand All" /
  "Collapse All" buttons in the search bar act on the current tab
  (`resources/expand-all.svg`/`collapse-all.svg`, copied from PBIcons). A
  search first expands the sections containing the searched text.
- "Default Bindings…" window: new "Key Names" tab, in English only, listing
  every name kitty accepts in a mapping: modifiers and their aliases
  (including `kitty_mod`, with the `kitty_mod` option's default), functional
  keys grouped by family (navigation, function, keypad, media, modifier
  keys pressed alone such as `left_super`), named characters (`plus`,
  `space`…) and the other ways to name a key (plain characters, XKB names,
  raw `0x` codes, `>` sequences). Its data, `config/key_names.json`, is
  generated from kitty's own key-name tables by
  `schema_builder/build_key_names.py` (`extract_key_names.py`), in the same
  `make kitty-schema-skeleton` run as the other generated files.

### Changed

- Generated data refreshed from kitty 0.51.1 (`84a6e2096`, previously
  0.48.2): `schema.json`, `actions.json` (new actions
  `clear_bell_indicators`, `set_session`, `shader_event`,
  `toggle_float_focus`, `toggle_floating_window`), `kitty_default.conf`
  and `kitty_version.json`. The `repaint_delay`, `input_delay` and
  `sync_to_monitor` settings are gone, removed by kitty
  (`render_interval` replaces `repaint_delay` and `sync_to_monitor`).
- `core/mappings.py:default_bindings_html()` and
  `core/actions.py:actions_reference_html()` are replaced by
  `default_bindings_sections()`/`actions_reference_sections()`, returning
  one `(title, body HTML)` pair per section instead of a single page.
- Links inside the "Default Bindings…" window's content now open in the
  external browser.
- `schema_builder`: Go 1.27 (required by kitty's `go.mod`) and `fribidi`
  (new kitty build dependency) in its pixi environment.

### Fixed

- `make kitty-schema-skeleton` failed with `AttributeError: module
  'kitty.fast_data_types' has no attribute 'MOUSE_WHEEL_UP'` after kitty's
  source was updated: `build_kitty.sh` reused any previously built
  `fast_data_types` extension, even one compiled from older sources. It now
  records the kitty commit each build was made from
  (`kitty_source/.fast_data_types.build-commit`) and rebuilds when
  `kitty_source` has moved to another commit.
- The Add/Edit Key Mapping dialog flagged any key combination ending with
  a punctuation key (`ctrl+shift+)`, `kitty_mod+/`, `ctrl++`…) as invalid,
  although kitty accepts any single character as a key. It also no longer
  warns while a combination is still being typed (`kitty_mod+`, `ctrl+x>`).

## [[0.6.0]](https://github.com/ppoilbarbe/PBKittyConfigStudio/compare/v0.5.0...v0.6.0) - 2026-08-28

### Added

- **Preferences** dialog (`ui/preferences_dialog.py`), opened from a new
  File > Preferences… menu action (`resources/preferences-system.svg`,
  copied from PBIcons, bound to `Ctrl+,` — not
  `QKeySequence.StandardKey.Preferences`, which on a Linux desktop with no
  window-manager-defined `Ctrl+,` binding falls back to the XF86Settings
  multimedia key and its oddly-localized display name): language override
  (replaces the old top-level "&Language" menu) and logging verbosity
  (`ERROR`/`WARNING`/`INFO`/`DEBUG`, default `INFO`).
- `MainWindow` and the "Default Bindings…" reference window now remember
  their position and size across restarts, saved on close and restored on
  next launch (`app_settings.py`:
  `save_window_geometry()`/`load_window_geometry()`).
- `platform/xdg.py`: standard per-platform user config directory
  (`$XDG_CONFIG_HOME/pbkittyconfigstudio` on Linux, `~/Library/Application
  Support/PBKittyConfigStudio` on macOS, `%APPDATA%\PBKittyConfigStudio` on
  Windows), independent of Qt's own org/app-name-based resolution.
- Icons and F1/F2 keyboard shortcuts on the Help menu's "kitty
  Documentation" and "kitty Options Reference" actions
  (`resources/help-user-manual.svg`/`help-config-options.svg`, copied from
  PBIcons).
- Two toolbars, sharing their `QAction`s with the menus (`MainWindow.
  _build_toolbars()`): Quit / Save / Save As… / Reread File / Restore
  Default Configuration… / Preferences…, and kitty Documentation / kitty
  Options Reference.
- Quitting (Quit action, toolbar, or closing the window) with unsaved
  changes — to either settings or key/mouse mappings — now asks for
  confirmation instead of silently discarding them
  (`MainWindow._has_unsaved_changes()`/`closeEvent()`).
- A search bar in the "Default Bindings…" reference window (search field +
  Search/Previous/Next toolbuttons, sized from
  `QStyle.PixelMetric.PM_ToolBarIconSize` like the setting-row revert/reset
  buttons — `resources/search.svg`/`next.svg`, copied from PBIcons;
  `previous.svg` reused from the revert button): searches the currently
  visible tab's text and selects a match, wrapping circularly at the
  start/end of the document. When nothing matches, reports it in a dialog
  and disables the Previous/Next buttons until the query changes or a
  search succeeds.

### Changed

- Application settings (language override, and now window geometry and log
  level) are stored under the platform's standard config directory instead
  of `~/.config/cardolan/` on Linux — see `app_settings.py`/`platform/xdg.py`.
- Log messages now use the `AAAA-MM-JJ HH:MM:SS niveau message` format
  (previously `HH:MM:SS niveau nom: message`), and default to `INFO`
  instead of `WARNING` — the CLI's remaining one-shot `print()` calls
  (`--auto-update`, `--install-desktop-entry`/`--uninstall-desktop-entry`,
  the schema-not-curated startup error) are now logged at `INFO` instead.
- A setting row's revert/reset `QToolButton` icons now size themselves from
  `QStyle.PixelMetric.PM_ToolBarIconSize` (matching the new toolbars, and
  the current theme/OS) instead of a hardcoded 24x24.

### Fixed

- The Add/Edit Key/Mouse Mapping dialogs no longer block the separate
  "Default Bindings…" reference window — they were application-modal
  (`QDialog.exec()`'s default), which also blocked *every* other window in
  the app, defeating the point of keeping that window open to copy from
  while filling the dialog in. Switching the dialogs to window-modal alone
  wasn't enough: Qt's window-modal blocking also covers the whole owned
  sub-tree of the blocked window, and the reference window was a Qt child
  of `MainWindow` — it no longer is (`MainWindow` still owns and closes it
  explicitly, from `closeEvent()`, since Qt won't do that automatically
  anymore).

## [[0.5.0]](https://github.com/ppoilbarbe/PBKittyConfigStudio/compare/v0.4.1...v0.5.0) - 2026-08-27

### Added

- New **Mappings** tab, alongside the existing Options tab: lists the
  active `map`/`mouse_map` lines from `kitty.conf` (`core/mappings.py`:
  `parse_key_mappings()`/`parse_mouse_mappings()`,
  `apply_key_mappings()`/`apply_mouse_mappings()`), with Add…/Edit…/Remove
  buttons opening specialized dialogs (`ui/mapping_dialogs.py`:
  `KeyMappingDialog`/`MouseMappingDialog`) instead of the generic
  multi-line text editor used for other repeatable settings — a key-combo
  field with non-blocking syntax hinting
  (`mappings.looks_like_key_spec()`), an editable action-name combo box
  pre-filled with common kitty actions, tooltips on every field, and a
  "Help" button opening kitty's actions documentation.
- "Default Bindings…" button on each Mappings sub-page, opening a single
  non-modal, singleton reference window (`ui/main_window.py`:
  `_DefaultBindingsWindow`) with three tabs: **Keyboard Shortcuts** and
  **Mouse** (kitty's compiled-in default bindings, parsed from the
  commented example config into real, copy-pasteable HTML —
  `core/mappings.py:default_bindings_html()`) and **Actions** (every
  kitty action's description, from a new
  `schema_builder/build_actions.py` pipeline — see below —
  `core/actions.py:actions_reference_html()`).
- `schema_builder/extract_actions.py` / `build_actions.py`: a third
  generated data file, `config/actions.json` (142 actions across 11
  groups on the kitty revision this was generated from), extracted from
  kitty's own `kitty.actions.get_all_actions()` registry, RST-cleaned to
  HTML at generation time (`rst_clean.clean_long_text()`) so the runtime
  app never has to parse RST.
- `schema_builder/build_default_config.py`: a fourth generated file,
  `config/kitty_default.conf` — kitty's own pristine, fully-commented
  example `kitty.conf` (`kitty.config.commented_out_default_config()`),
  captured once at schema-generation time instead of queried from an
  installed `kitty` at runtime (see "Changed" below). The same script also
  writes `config/kitty_version.json` (`{"version", "revision"}`, from
  `kitty.constants.str_version` and a `git rev-parse --short HEAD` on
  `kitty_source`) — the exact kitty revision `schema.json`/`actions.json`/
  `kitty_default.conf` were all generated from, so the three can never
  drift apart by having been captured from different kitty versions.
- About dialog: a "Settings based on kitty:" row showing that version and
  revision (e.g. "0.48.2 (6d5d0c440)").
- `schema_builder/kitty_python.py`: the re-exec-under-kitty's-bundled-
  Python logic, extracted out of `build_schema.py` and shared with the two
  new `build_actions.py`/`build_default_config.py` scripts.

### Changed

- `core/kitty_conf.py:generate_default_config()` no longer queries an
  installed `kitty` at runtime at all (previously: a throwaway `kitty`
  window driven over remote control, then later `kitty +runpy`) — it now
  reads the `config/kitty_default.conf` file bundled at build time (see
  "Added" above), read once per process and cached. Both "Restore Default
  Configuration…" and the Mappings tab's "Default Bindings…" window are
  therefore no longer gated on a locally installed `kitty` and are always
  enabled.
- The revert-to-saved-value/reset-to-default icon buttons on each setting
  row are larger (14×14 → 24×24 icons) for legibility.
- `MainWindow`'s minimum width is now computed from the actual rendered
  width every settings row needs to show its label and status/key badges
  without a horizontal scrollbar (`_apply_minimum_window_width()`,
  measured from real widget metrics at first show — font/DPI/style/
  translation-aware, not a hardcoded pixel guess), capped at 75% of the
  screen's available width (`_MAX_MINIMUM_WIDTH_SCREEN_FRACTION`) so an
  unusually long translation can't demand a window wider than the screen.

### Fixed

- A setting row's key/status badges stretched taller than their natural
  height whenever that row's revert/reset buttons were visible (the
  `QHBoxLayout` header stretched every child to the row's tallest item) —
  now vertically centered instead.
- A long, unwrappable `<pre>` block in a setting's description (e.g.
  `scrollback_pager`'s neovim example) forced its `QLabel`'s
  `minimumSizeHint()` to ~900px despite word-wrap being enabled (which
  `minimumSizeHint()` ignores), which in turn forced the *entire*
  scrollable settings page never to shrink narrower than that — every
  other row's buttons/badges got clipped off the visible edge on a
  narrower window even though there was visible space for them. The
  description label now uses an `Ignored` horizontal size policy so long
  content wraps within whatever width it's actually given instead of
  dictating it.

### Removed

- `core/kitty_conf.py:kitty_available()` — no longer needed now that
  nothing queries an installed `kitty` at runtime.

## [[0.4.1]](https://github.com/ppoilbarbe/PBKittyConfigStudio/compare/v0.4.0...v0.4.1) - 2026-08-26

### Changed

- `--auto-update` no longer queries the `api.github.com` JSON API to find
  the latest release, which is capped at 60 anonymous requests/hour shared
  across everyone behind the same source IP and easy to exhaust with no
  per-user token to raise it. It now resolves the latest tag via the
  redirect on `github.com/<repo>/releases/latest` (not subject to that
  limit) and constructs the asset download URL directly from the known
  `pbkittyconfigstudio-<version>-<os>-<arch>` naming convention, probed
  with a `HEAD` request instead of listed from the API response.

### Fixed

- Linux PyInstaller builds still printed fontconfig's "Unable to revert
  mtime" warning on every launch after 0.4.0's `<cachedir>` fix, for
  read-only, root-owned font directories such as distro-packaged
  `msttcorefonts`: the warning comes from a separate mechanism — a
  per-directory `.uuid` cache-key marker file that fontconfig writes
  *inside* the scanned directory itself (not in `<cachedir>`), then tries
  to revert that directory's mtime afterwards. The bundled fontconfig
  (conda-forge, newer) treats the marker already written there by the
  distro's own (older) fontconfig as stale and retries writing it on every
  launch, failing every time since the app has no write access to a
  root-owned directory. The runtime hook now silences stderr around the
  forced `FcInit()` re-scan that triggers this, since it's cosmetic and
  can't be fixed without ownership of the directory.

## [[0.4.0]](https://github.com/ppoilbarbe/PBKittyConfigStudio/compare/v0.3.0...v0.4.0) - 2026-08-26

### Changed

- `--auto-update`'s release-asset lookup no longer falls back to the old
  PascalCase `PBKittyConfigStudio-` prefix — that fallback was added when
  the executable was renamed to lowercase, but no lowercase-named release
  had been published yet at that point, so there was no pre-rename install
  it could ever have helped. `_ASSET_PREFIXES` keeps the ordered-list
  lookup mechanism (a future rename can still prepend its new prefix ahead
  of the current one), just with a single entry for now.

### Fixed

- Saving a setting could silently kill the running PyInstaller-built
  executable instead of reloading kitty: the hot-reload signal was sent
  with `pkill -USR1 kitty`, which matches by substring against the
  process name by default — `pbkittyconfigstudio` truncates to
  `pbkittyconfigst` on Linux (15-character `comm` limit), which itself
  contains `kitty`, so the app also signalled itself. `SIGUSR1` has no
  handler installed and terminates a process by default, producing "User
  defined signal 1" and exiting. `reload_kitty()` now uses `pkill -USR1 -x
  kitty` (exact name match).
- `--auto-update` failed to validate GitHub's TLS certificate on any
  machine other than the one it was built on:
  `ssl.get_default_verify_paths()` resolves to a CA bundle path hardcoded
  into the build machine's conda environment at OpenSSL compile time
  (e.g. `.../envs/default/ssl/cert.pem`), which doesn't exist elsewhere,
  and `SSL_CERT_FILE`/`SSL_CERT_DIR` aren't set to compensate. `certifi`'s
  CA bundle is now bundled as a data file and used explicitly to build the
  SSL context for every HTTPS request in `platform/auto_update.py`,
  independent of the target machine's own certificate store.
- Linux PyInstaller builds could print fontconfig's "Unable to revert
  mtime" warning on every single launch instead of just the first: the
  runtime hook's generated `fonts.conf` never declared a `<cachedir>`, so
  fontconfig fell back to its own default cache location (typically the
  root-owned `/var/cache/fontconfig`, not writable), forcing a full
  re-scan of every font directory — including read-only, root-owned ones
  such as distro-packaged `msttcorefonts` — on every run instead of
  reusing a persisted cache. The generated `fonts.conf` now points
  `<cachedir>` at `$XDG_CACHE_HOME/fontconfig` (or `~/.cache/fontconfig`).

## [[0.3.0]](https://github.com/ppoilbarbe/PBKittyConfigStudio/compare/v0.2.0...v0.3.0) - 2026-08-25

### Changed

- PyInstaller executable and source-archive names are now lowercase
  (`pbkittyconfigstudio-<version>-<os>-<arch>`), for consistency with the
  other PB* tools — previously `PBKittyConfigStudio-…`. `--auto-update`
  looks up release assets under the new prefix first, falling back to the
  old `PBKittyConfigStudio-` prefix so a pre-rename install can still find
  and download its update.

### Fixed

- Linux PyInstaller builds: bundled fonts were resolved through a
  fontconfig config file containing absolute paths hardcoded to the build
  machine's environment, which don't exist on the target machine —
  fontconfig failed to find its config there and Qt fell back to an
  illegible default font. Fonts are now registered directly with
  `QFontDatabase.addApplicationFont` (bypassing fontconfig entirely), with
  the application font forced to Ubuntu; a PyInstaller runtime hook
  (`hooks/pyi_rth_fonts.py`) also regenerates a portable `fonts.conf` at
  startup so other rendering settings (anti-aliasing, hinting, …) are still
  inherited from the target system.

## [[0.2.0]](https://github.com/ppoilbarbe/PBKittyConfigStudio/compare/v0.1.1...v0.2.0) - 2026-08-21

### Added

- German, Spanish, Italian, Russian, Vietnamese and Simplified Chinese
  translations (`de`, `es`, `it`, `ru`, `vi`, `zh_CN`), alongside the
  existing English and French catalogues. Every translated string is
  tagged `# ==AUTO== Automatically translated` pending human review (see
  `CLAUDE.md`'s new "I18n" section); `grep -r "==AUTO=="` lists what's
  still pending.
- Per-row "revert to saved value" button (`previous.svg`, next to the
  existing "reset to default" one): restores just that setting to the
  value currently on disk, without rereading the whole file and losing
  other unsaved edits (`core/kitty_conf.py:values_equal()`,
  `ui/main_window.py:_SettingRow`).
- `config/schema.json` now has a top-level `information` section (sibling
  of `groups`), always regenerated fresh from kitty by
  `schema_builder/extract_definition.py`: `total_parameters_detected` (every
  `Option`/`MultiOption` kitty declares, kept + ignored) and
  `ignored_parameters` (the names of the undocumented `Option`s skipped,
  e.g. the 240 `color16`..`color255` slots). See `CODING.md`.
- The sidebar is now a tree instead of a flat category list: a subgroup
  (e.g. "Color scheme"'s color table, "Mouse"'s mouse actions) is a child
  node with its own settings page, rather than being folded into its
  parent's page as an inline section. A category with a large subgroup no
  longer turns into one giant scrolling page burying that subgroup's
  settings far below the fold — each is now a direct, one-click sidebar
  destination.
- `tests/fixtures/kitty_default.conf`: a frozen, real snapshot of kitty's
  own generated example configuration, used to test
  `parse_config()`/`apply_settings()` against realistic content (mixed
  active/commented/bare-marker/`#:`-documentation lines) instead of only
  hand-written snippets — a static asset, not regenerated in CI. See
  `tests/fixtures/README.md` and `CODING.md`.

### Changed

- Reworded the French about-dialog credits line, which repeated "kitty"
  twice and read awkwardly ("... l'équipe de développement de kitty pour
  le terminal kitty ...").

### Fixed

- `language_name` for the English catalogue was left as the literal
  string `"language_name"` instead of `"English"`, so the language
  selector showed the raw code `en` instead of a name like every other
  language.
- A setting whose only existing line was a bare `# key` marker with no
  value at all (kitty's own generated example config writes these for
  settings with no meaningful default to show, e.g. `# symbol_map`, `# env`
  — 14 such settings in total) was written at the *end* of the file
  instead of replacing that marker in place: the regex locating the line
  to rewrite required at least one value after the key, so it never
  matched a bare marker (`core/kitty_conf.py:_line_regex_for()` /
  `_all_lines_regex_for()`).
- `pyproject.toml`'s `[project.urls]` pointed `Homepage` at kitty's own
  repository instead of this project's (copy-paste leftover) — PyPI showed
  the wrong project link. Added `Repository`/`Issues` alongside it.

## [[0.1.1]](https://github.com/ppoilbarbe/PBKittyConfigStudio/compare/v0.1.0...v0.1.1) - 2026-08-21

### Fixed

- PyInstaller Linux build: `--auto-update` (and any other HTTPS request)
  failed with `error: could not reach GitHub: <urlopen error unknown url
  type: https>`. PyInstaller's automatic shared-library resolution picked
  up the *system* `libssl.so.3`/`libcrypto.so.3` (registered in ldconfig's
  cache) instead of the pixi/conda environment's own copy that Python's
  `_ssl` extension was actually built against (only reachable via its
  RPATH) — silently bundling an older OpenSSL missing symbol versions
  `_ssl` needs, which made `import ssl` fail and left `urllib` with no
  HTTPS support at all. `PBKittyConfigStudio.spec` now force-includes the
  environment's own `libssl.so.3`/`libcrypto.so.3` explicitly on Linux.

## [0.1.0] - 2026-08-21

### Added

- Initial PySide6 desktop application for configuring kitty's `kitty.conf`.
- Declarative settings schema (`config/schema.py`) covering ~70 kitty
  settings across 8 categories: fonts, cursor, scrolling & mouse, colors,
  window layout, tab bar, bell, advanced and performance.
- Non-destructive `kitty.conf` read/write: targeted regex updates, timestamped
  backup before every save, best-effort hot-reload via `SIGUSR1`.
- Gettext-based i18n (pybabel) with English and French catalogues.
- pixi-managed development environment and `Makefile` (venv, translate,
  new-lang, test, lint, format, dist, srcdist, version bumping).
- PyInstaller packaging (`PBKittyConfigStudio.spec`).
- `schema_builder/`: a standalone tool, decoupled from `src/`, that clones
  and builds kitty from source and regenerates
  `config/schema.json` directly from kitty's own
  `kitty.options.definition.definition` object — `schema_builder/build_kitty.sh`
  / `make kitty-schema-skeleton`. RST descriptions are cleaned to HTML
  (`rst_clean.py`); the real option/group tree is merged with the app's
  current schema (`merge_schema.py`), carrying over curator-owned fields
  (`icon`, `app_type`, `label`) and marking anything new `"UNKNOWN"`.
- The settings schema covers **~237 kitty settings across 12 categories**,
  mirroring kitty's own grouping — including a subgroup for the color table
  and one for mouse actions, rendered as in-page subsections.
- `config/__init__.py`: a startup guard (`SchemaNotCuratedError`) that
  refuses to load a schema still containing the literal string `"UNKNOWN"`
  anywhere, with a message listing every offending field — forces new
  settings introduced by a kitty update to be curated before the app runs.
- `ui/widgets.py`: a multi-line list editor (`MultiLineSettingWidget`) for
  repeatable settings (`font_features`, `modify_font`, and any other
  `multi`-valued kitty setting).
- `ui/main_window.py`: a search box filtering settings by name/label across
  every category, and a "default"/"modified" badge per row.
- `core/kitty_conf.py`: support for multi-value settings (every existing
  line for a key is replaced by the full current set); a value equal to its
  schema default is now written back as a commented-out line instead of an
  active one (`kitty_conf.is_default_value()`, shared with the UI badge).
- `config/_babel_extractor.py`: a dedicated pybabel extraction method for
  `schema.json` (group `title`, option `label`).
- `CODING.md`: developer-facing documentation of the schema generation/
  curation pipeline, the `kitty.conf` read/write rules, and the i18n setup.
- "Restore Default Configuration…" File menu action: regenerates kitty's own
  pristine, fully-commented example `kitty.conf` (by launching a throwaway
  `kitty` instance and driving its remote-control `edit_config_file`
  action, `core/kitty_conf.py:generate_default_config()`), then backs up and
  overwrites the current file after a confirmation dialog. Disabled when no
  `kitty` executable is found on `PATH` (`kitty_conf.kitty_available()`).
- PyInstaller executables carry the OS-level app icon: `.ico` embedded
  in the Windows `EXE`, `.icns` in the macOS `.app` `BUNDLE`
  (`PBKittyConfigStudio.spec`).
- `tools/update_icons.py` / `make update-icons`: syncs every bundled icon
  (`resources/*.svg`, the app `.png`/`.ico`/`.icns`) from the `PBIcons`
  project — a local sibling checkout if present, else GitHub.
- PyPI publishing: `make pypi-build` / `publish-pypi` / `publish-testpypi` /
  `verify-pypi` / `verify-testpypi` targets (`build`/`twine`, see
  `CODING.md`'s "Publishing to PyPI").
- `.markdownlint-cli2.yaml`: disables MD013 line-length checking for table
  rows only (unwrappable without breaking table syntax), keeping the
  80-column limit for prose.
