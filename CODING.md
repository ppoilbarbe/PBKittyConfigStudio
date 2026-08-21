# CODING.md

Developer-facing documentation for PBKittyConfigStudio. For the user-facing
overview (features, install, quick start), see [README.md](README.md).

## Architecture in one paragraph

`config/schema.json` is the single source of truth for every setting the
GUI exposes: it drives both the generated form (`ui/main_window.py`,
`ui/widgets.py`) and the read/write logic for `kitty.conf`
(`core/kitty_conf.py`). It is *generated*, not hand-written from scratch —
`schema_builder/` regenerates it directly from kitty's own option
definitions, and a programmer curates the handful of fields kitty's data
has no equivalent for. This file describes that whole loop.

## The schema pipeline

```text
kitty's kitty/options/definition.py (upstream, cloned into kitty_source/)
        │
        │  schema_builder/build_kitty.sh — clone/pull + build kitty's
        │  fast_data_types C extension (only if needed)
        ▼
schema_builder/extract_definition.py — walks the real `definition` object
        │  (kitty.conf.types.Definition), keeping only documented
        │  Option/MultiOption items — no key/mouse bindings, no
        │  internal-only options (e.g. the 240 color16..color255 slots)
        ▼
schema_builder/merge_schema.py — merges that fresh data with the app's
        │  current config/schema.json: everything kitty provides is
        │  refreshed; a few UI-only fields are carried over from the
        │  previous file, or set to "UNKNOWN" if new
        ▼
src/pb_kitty_config_studio/config/schema.json  (committed to the repo)
```

Run the whole thing with:

```bash
make kitty-schema-skeleton
```

(equivalent to `schema_builder/build_kitty.sh`). It backs up the previous
`schema.json` next to itself (`schema.json.bak_<ISO date>`, gitignored)
before overwriting it. See `schema_builder/README.md` for the build details
(why kitty needs to be compiled, the Go/pixi setup, platform notes).

### The `information` section

`schema.json` has a top-level `information` object, a sibling of `groups`,
always regenerated fresh from kitty (never curator-owned, no merging
needed — `merge_schema.py` passes it through as-is):

- **`total_parameters_detected`** — how many `Option`/`MultiOption`
  parameters kitty declares in total, kept ones plus ignored ones. Key/mouse
  bindings aren't parameters and are never counted here (see the schema
  pipeline diagram above).
- **`ignored_parameters`** — the (sorted) names of every `Option` skipped
  for being undocumented (`documented=False` — e.g. the 240
  `color16`..`color255` slots). A `MultiOption` has no such per-item flag
  and is always kept, so it never appears here.

### What's regenerated vs. what's curated

Every field kitty itself declares is refreshed on every run: `name`,
`ctype`, `default`/`defaults`, `choices` (when kitty declares a real enum),
`documented`, `has_secret`, `is_color_table_color`, `description_html`
(kitty's own RST prose, cleaned to HTML), `multi`, group `title` and
`description_html`.

Two kinds of fields are **curator-owned** — kitty's data has no equivalent
for them at all:

| Field | On what | Meaning |
| --- | --- | --- |
| `icon` | top-level group | Emoji shown in the sidebar |
| `app_type` | option | Which widget to use (see table below) |
| `label` | option | Short display name |

These start at the literal string `"UNKNOWN"` for anything schema_builder
can't carry over from the previous `schema.json` (matched by `name` —
option names are matched across the *whole* file, not scoped to one group,
so curated fields survive kitty reshuffling which top-level group an option
lives under between versions).

Two more fields are curator-owned but **optional** — they're only ever
carried over verbatim, never invented as `"UNKNOWN"`, because most options
don't need them and gating on an irrelevant field would make curation
needlessly noisy:

- **`allow_auto`** — relevant when `app_type == "font"`: whether `"auto"` is
  a valid value.
- **`min` / `max` / `step`** — relevant when `app_type in ("int", "float")`:
  numeric bounds/step. Absent = unconstrained (any number); `min`/`max`
  alone clamp the spin box; `step` alone restricts values to
  `min + n*step`.

`choices` is a special case: normally always fresh from kitty, but if kitty
declares no `choices` for an option (validated by a custom parser function
instead of kitty's own `choices=` mechanism — e.g. `active_tab_font_style`,
`macos_option_as_alt`) and a programmer has hand-curated `app_type:
"select"` with a `choices` list, that list is preserved across
regenerations instead of being wiped back to empty.

### Curating new `"UNKNOWN"` entries

After a kitty update introduces new options, `make kitty-schema-skeleton`
will produce a `schema.json` with some fields set to `"UNKNOWN"`. The app
**refuses to start** while any remain (see "The UNKNOWN gate" below) — this
is deliberate, so a new setting can't silently ship with no label.

For each `"UNKNOWN"` `app_type`, open the option's `description_html` (and
kitty's own docs if needed) and pick from:

- **`font`** — Font picker (Qt font database). Set `allow_auto: true` if
  `"auto"` is valid.
- **`int` / `float`** — Spin box. Add `min`/`max`/`step` if the value should
  be bounded.
- **`bool`** — Checkbox. Written as `yes`/`no`.
- **`color`** — Color swatch + hex field. Accepts a keyword too if kitty
  allows one (e.g. `"background"`) — it's a plain text field underneath.
- **`select`** — Dropdown. Uses `choices` — either kitty's own (already
  there) or hand-add one (see above).
- **`text`** — Single-line field. Default for anything free-form. Also the
  right choice for a multi-value setting that isn't
  `font_features`/`modify_font` (see below) — `setting["multi"]` alone (not
  `app_type`) drives the multi-line editor.
- **`font_features`** — Multi-line list editor. Only for the
  `font_features` option.
- **`modify_font`** — Multi-line list editor. Only for the `modify_font`
  option.

Then set `label` to a short display name (title case, e.g. `"Scrollback
Lines"`), and for a new top-level group, an `icon` (one emoji).

### The UNKNOWN gate

`config/__init__.py:load_schema()` recursively scans the parsed schema for
any string equal to the literal `"UNKNOWN"` (case-sensitive, exact match —
not a substring search, so it won't misfire on kitty's own prose). If it
finds any, it raises `SchemaNotCuratedError` listing every offending path
(e.g. `groups[3] > options[12] > app_type`). `ui/main_window.py`'s
`try_load_main_window()` catches that at startup and shows both a clear
stderr message and a `QMessageBox`, then exits — instead of a stack trace
or, worse, an uncurated field silently reaching a user.

### Testing schema_builder

`schema_builder/` has no test suite of its own — its tests live under the
main `tests/` directory (`test_schema_builder_*.py`), run by the same
`make test`/`pytest` as the rest of the app. `tests/conftest.py` puts
`schema_builder/` on `sys.path` (it has no `__init__.py`; its modules are
imported as bare top-level names — see `from merge_schema import
merge_schema` in `build_schema.py`) so `import merge_schema`, `import
rst_clean`, `import extract_definition` resolve. This is deliberate: the
two fully-testable modules below have no dependency beyond the standard
library, so folding them into the app's own test run costs nothing —
running them from `schema_builder/`'s own pixi environment (Go, X11/GL/font
dev libraries, see `pixi.toml`) would be pure overhead for code that needs
none of that.

Coverage is a different story: `pyproject.toml`'s `[tool.coverage.run]`
stays scoped to `source = ["src"]`, so these tests exercise
`schema_builder/` without moving its numbers into the app's coverage
report — mixing "app coverage" with "build-tool coverage" would muddy a
number that's meant to answer one question (is the shipped app tested).

Not every file in `schema_builder/` is testable the same way:

- **`merge_schema.py`** and **`rst_clean.py`** are fully unit-tested
  (`test_schema_builder_merge_schema.py`, `test_schema_builder_rst_clean.py`).
  Both are pure by design — no kitty import, no filesystem access (see
  their own module docstrings) — so they run exactly like any other test in
  this project, no `kitty_source` build required.
- **`extract_definition.py`** imports the real `kitty.conf.types` (`Group`,
  `Option`, `MultiOption`), which only exists once `kitty_source/` is
  cloned and built (`build_kitty.sh` — Go, a C compiler, and a page of X11/
  GL/font dev libraries, Linux-only). `test_schema_builder_extract_definition.py`
  avoids that build by installing a *fake* `kitty.conf.types` module into
  `sys.modules` before importing `extract_definition` — small duck-typed
  dataclasses exposing exactly the attributes `build_skeleton()` reads
  (`name`, `ctype`, `defval_as_string`, `choices`, `long_text`, `items`,
  …), registered under the real names so the module's own `from
  kitty.conf.types import ...` picks them up transparently. This is an
  accepted, deliberate tradeoff: the fakes' shape is only as accurate as
  that test file keeps it, and a future kitty release could change
  `kitty.conf.types`'s real attributes without these tests noticing. What
  *does* catch that: running `make kitty-schema-skeleton` (or
  `build_kitty.sh`) against a freshly-built `kitty_source` exercises the
  real import path end to end — do that after bumping which kitty revision
  the schema is generated from, not just when editing
  `extract_definition.py`.
- **`build_schema.py`**'s pure helpers (`_backup`, `_bundled_python`,
  `_count`) are unit-testable in isolation the same way; its `main()` —
  re-execing into kitty's bundled interpreter, importing
  `kitty.options.definition` — needs the real build, same as
  `extract_definition.py`'s production path.
- **`build_kitty.sh`** (clone + native build of kitty) has no automated
  test at all, and isn't expected to: a real run clones a large upstream
  repository over the network and compiles it (Go toolchain, several
  minutes), which is a fundamentally different cost profile from the rest
  of this suite (215 tests, sub-second, no network, no compilation) and
  would tie CI's health to whether kitty's *own* build happens to work that
  day. It stays a manual/occasional check — run it yourself before relying
  on a schema regenerated from a newer kitty — rather than part of `make
  test`.

## `kitty.conf` read/write (`core/kitty_conf.py`)

kitty.conf is never fully parsed/re-serialized — like the original
prototype this project is based on, each setting is located and rewritten
with a targeted regex, so everything else in the file (comments, unrelated
directives, `include` lines) is left untouched.

- **Single-value setting**: one regex matches the existing active-or-
  commented line (if any) and replaces it in place; a key with no existing
  line is appended at the end.
- **Multi-value setting** (`setting["multi"]` is true — currently
  `font_features`, `modify_font`, `symbol_map`, `narrow_symbols`,
  `remote_control_password`, `env`, `filter_notification`, `watcher`,
  `exe_search_path`, `menu_map`, `action_alias`, `kitten_alias`): *every*
  existing active-or-commented line for that key is removed and the full
  current set of values is re-inserted as one line per value, at the
  position of the first line that was removed (or appended if none
  existed).
- **Default-value comments**: a value equal to the setting's schema default
  (`kitty_conf.is_default_value()`, shared with the UI's "default"/
  "modified" row badge) is written as a commented-out line (`# key value`)
  instead of an active one — documents the setting without forcing it, and
  keeps a from-scratch `kitty.conf` readable. Numeric comparisons are
  numeric (`1.50` from a spin box still counts as the default `1.5`), not a
  literal string match.
- **Write order**: keys with no existing line are appended in schema order
  (`config.iter_settings()`); keys that already have a line keep their
  original position in the file.
- **Ordering across groups**: `iter_settings()` yields
  `(group_path, group, key, setting)`, walking subgroups depth-first in the
  order they appear in `schema.json` — the same order `schema_builder`
  wrote them in, which itself mirrors kitty's own `definition.root_group`
  order.
- **Bare, valueless marker lines**: kitty's own generated example config
  marks a setting with no meaningful default to show as just `# key`, no
  value at all — the real example lives separately, in `#:`-prefixed
  documentation lines (e.g. `# symbol_map` followed by
  `#: E.g. symbol_map U+E0A0-U+E0A3,U+E0C0-U+E0C7 PowerlineSymbols`). The
  line-locating regexes treat the value as optional for exactly this
  reason — a version that required at least one value after the key never
  matched this shape, so saving such a setting appended it at the end of
  the file instead of replacing the marker in place. See
  `tests/fixtures/README.md`.

### Testing against a real kitty.conf

`tests/fixtures/kitty_default.conf` is a frozen, byte-for-byte snapshot of
kitty's real generated example configuration (see
`tests/fixtures/README.md`) — used by `test_kitty_conf.py` to exercise
`parse_config()`/`apply_settings()` against realistic content no
hand-written snippet reliably covers (mixed active/commented/bare-marker/
`#:`-documentation lines). It's a static asset, refreshed manually and
deliberately, not regenerated in CI — doing so would need a real,
launchable `kitty` binary there, which every other test in this file
(mocked `subprocess.Popen`/`.run()`) is careful to avoid needing.

### Restoring kitty's default configuration

`kitty_conf.generate_default_config()` reproduces the pristine, fully-
commented example `kitty.conf` kitty itself generates (the one bound to
Ctrl+Shift+F2): it launches a throwaway `kitty` process in an isolated temp
config directory (`KITTY_CONFIG_DIRECTORY`, `EDITOR=/usr/bin/true` so no
real editor opens), triggers the `edit_config_file` action over kitty's own
remote-control protocol (`kitty @ --to unix:<socket> action
edit_config_file`), then reads the file kitty wrote before tearing the temp
instance down. `kitty_conf.kitty_available()` gates the feature (a `kitty`
executable must be on `PATH`); `ui/main_window.py`'s "Restore Default
Configuration…" File menu action wires it up behind a confirmation dialog,
backing up and overwriting the current file the same way a normal save does.

## Icons

`src/pb_kitty_config_studio/resources/` bundles two kinds of icon, both
sourced from the separate `PBIcons` project: per-action SVGs (toolbar/menu)
and the app icon proper (`pbkittyconfigstudio.png` for the in-app window
icon, `.ico`/`.icns` for the PyInstaller-built Windows executable and macOS
`.app` bundle, see `PBKittyConfigStudio.spec`). `tools/update_icons.py`
(`make update-icons`) re-syncs every one of them byte-for-byte from a local
`PBIcons` checkout sibling to this repo's root if present, else from
PBIcons' GitHub repository — run it after an icon changes upstream.

## i18n

Only two kinds of string are translated: an option's `label` and a group's
`title`. Kitty's own long `description_html` prose is deliberately **not**
translated — it's English-only, straight from kitty's docs, and too much
volume (200+ entries, often multi-paragraph) to translate reliably.

Since `schema.json` isn't Python source, its strings can't be picked up by
pybabel's normal `_()` scan. A dedicated extraction method
(`config/_babel_extractor.py:extract_schema_json`, registered in
`babel.cfg` via an `[extractors]` alias — Babel's config format only splits
a section header on the *first* colon, so a `module:function` path can't be
used directly as a section name) walks `schema.json` and yields every
`label`/`title` as a message.

At render time, `ui/main_window.py` still calls `_()` on those strings to
look up the translation — but through a local variable, never
`_(setting["label"])` directly. pybabel's Python extractor is a naive token
scanner (not AST-aware): it just collects string literals appearing between
a call's parentheses, so `_(setting["label"])` makes it wrongly extract the
literal `"label"` as a bogus message. Always write:

```python
label_text = setting["label"]
_(label_text)
```

Run `make translate` after any schema or source change to re-extract,
merge into the `.po` files, and compile `.mo` files. To actually fill in
new/changed strings for existing languages, use the `update-translation`
skill (or translate by hand) — `make translate` alone only syncs structure,
it doesn't translate anything.

## Publishing to PyPI

Unlike `dist`/`srcdist`, the PyPI targets always use the static
`project.version` from `pyproject.toml` (via `make bump-*`) — never `dev`,
since PyPI permanently reserves whatever version number is uploaded.

| Target | Effect |
| --- | --- |
| `make pypi-build` | Builds wheel + sdist into `dist/pypi/` via `python -m build` (separate from `dist/` to avoid mixing with the PyInstaller executables and `srcdist`'s archive) |
| `make publish-testpypi` | `pypi-build` then `twine upload --repository testpypi` |
| `make publish-pypi` | `pypi-build` then `twine upload` to the real PyPI — asks for an explicit `yes` confirmation first (irreversible: PyPI never allows re-uploading the same version) |
| `make verify-testpypi` / `make verify-pypi` | Install the latest published release into a throwaway venv, run `PBKittyConfigStudio $(ARGS)` (default `--version`) as a smoke test, then remove the venv — cleanup always runs, even on failure |

`twine` reads credentials from `~/.pypirc` (`chmod 600`, two sections —
`[pypi]` and `[testpypi]`, both with `username = __token__` and a project API
token as `password`) or the `TWINE_USERNAME`/`TWINE_PASSWORD` environment
variables. TestPyPI and PyPI are separate accounts with separate tokens.

Since `.mo` catalogues are gitignored (see [i18n](#i18n) above), the
`hatch_build.py` Hatchling build hook compiles them from the committed `.po`
sources at wheel-build time and force-includes the result — without it, a
PyPI install would ship with no translations (`i18n.py`'s
`available_languages()` discovers languages by globbing `.mo` files). The
hook also force-includes `config/schema.json` (not picked up automatically
by hatchling's normal "package code" inclusion, being a data file rather
than Python source) and only runs for the `wheel` target; `babel` is a
`[build-system] requires` dependency so it's available in the isolated
build environment.

## Repository layout

```text
schema_builder/            standalone tool, decoupled from src/ (see above)
src/pb_kitty_config_studio/
├── config/
│   ├── schema.json          the settings schema (source of truth, generated + curated)
│   ├── _babel_extractor.py  pulls label/title out of schema.json for pybabel
│   └── __init__.py          load_schema() [+ UNKNOWN gate], iter_settings()
├── core/
│   └── kitty_conf.py        read/parse/write kitty.conf, backup, hot-reload
├── ui/
│   ├── widgets.py            one widget class per app_type
│   └── main_window.py        sidebar + search + generated settings form
├── locale/                   gettext catalogues (en, fr, …)
└── resources/                bundled icon
```

## Commands

- `make kitty-schema-skeleton` — regenerate `config/schema.json` from kitty
- `make venv` / `make test` / `make lint` / `make format`
- `make translate` — extract + sync `.po`/`.mo` (see i18n above)
- `make update-icons` — sync bundled icons from `PBIcons` (see Icons above)
- `make dist` / `make srcdist` — packaging (both `config/schema.json` and
  the `.mo` catalogues are bundled as data files, see `hatch_build.py` /
  `PBKittyConfigStudio.spec`)
- `make pypi-build` / `publish-pypi` / `publish-testpypi` / `verify-pypi` /
  `verify-testpypi` — PyPI publishing (see [Publishing to PyPI](#publishing-to-pypi))
