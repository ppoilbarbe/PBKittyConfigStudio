# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.4.1] - 2026-08-26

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

## [0.4.0] - 2026-08-26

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

## [0.3.0] - 2026-08-25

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

## [0.2.0] - 2026-08-21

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

## [0.1.1] - 2026-08-21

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
