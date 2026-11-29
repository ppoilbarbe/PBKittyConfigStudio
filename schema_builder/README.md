# schema_builder

A standalone helper, decoupled from `src/`, that regenerates
`src/pb_kitty_config_studio/config/schema.json` (this app's settings schema)
directly from the settings kitty itself declares in
[`kitty/options/definition.py`](https://github.com/kovidgoyal/kitty/blob/master/kitty/options/definition.py).

It uses kitty's own `definition` object (built by that file) rather than
re-parsing it, so it stays correct across kitty's own DSL changes.

## Usage

```bash
./build_kitty.sh
```

(equivalent to `make kitty-schema-skeleton` from the repo root.) This will:

1. Clone `kitty` into `kitty_source/` (gitignored), or `git pull` it if
   already present.
2. Build kitty's `kitty.fast_data_types` C extension, **only if not already
   built** — `kitty.options.definition` cannot be imported without it (it's
   a single compiled extension bundling kitty's whole low-level engine).
   Building uses kitty's own build tool (`go run bypy/devenv.go build`) with
   Go and the required system libraries provided by the dedicated pixi
   environment in `pixi.toml` (Linux only — see below), and the *system* C
   compiler for linking (see comments in `build_kitty.sh` for why). Set
   `FORCE_REBUILD=1` to rebuild even if already built (e.g. after an update
   changed something relevant).
3. Run `build_schema.py`, which imports the real
   `kitty.options.definition.definition` object, walks it
   (`extract_definition.py`), merges the result with the app's current
   `config/schema.json` (`merge_schema.py`), and overwrites that file —
   after backing up the previous version alongside it
   (`schema.json.bak_<ISO date>`, gitignored).
4. Run `build_actions.py`, which imports the real `kitty.actions` module
   (`get_all_actions()` + its `groups` title dict), turns it into
   `config/actions.json` (`extract_actions.py`) — the data behind the
   Mappings tab's "Default Bindings…" window's "Actions" tab. No merge, no
   backup: every field comes straight from kitty, nothing to curate.
5. Run `build_key_names.py`, which imports kitty's key-name tables
   (`GLFW_MOD_*` modifier bits, `kitty.options.utils.mod_map`,
   `gen/key_constants.py`'s functional key names, `kitty.key_names`'
   aliases, the `kitty_mod` option's default), turning them into
   `config/key_names.json` (`extract_key_names.py`) — the data behind the
   "Default Bindings…" window's "Key Names" tab. Same no-merge, no-backup
   deal as `actions.json`.
6. Run `build_default_config.py`, which imports the real
   `kitty.config.commented_out_default_config()` and
   `kitty.constants.str_version`, writing `config/kitty_default.conf`
   (kitty's pristine example config — used by "Restore Default
   Configuration…" and the "Default Bindings…" window's keyboard/mouse
   tabs) and `config/kitty_version.json` (`{"version", "revision"}`, the
   latter from `git rev-parse --short HEAD` on `kitty_source` — shown in
   the About dialog). Same no-merge, no-backup deal as `actions.json`.

Only `Option`/`MultiOption` items (plain settings) are included; key/mouse
bindings (`Mapping`/`ShortcutMapping`/`MouseMapping`) don't fit a simple
key-value settings form and are out of scope for this GUI. `Option` items
kitty itself marks as undocumented (e.g. the 240 `color16`..`color255`
extended-palette slots) are excluded too. Both kinds are still counted per
group as `skipped_non_option_items`, for visibility.

Descriptions are kitty's own RST `long_text`, cleaned by `rst_clean.py`:
cross-reference roles (`:opt:`, `:ref:`, `:doc:`, ...) are reduced to their
plain visible label (we have no document to resolve them against);
`:link:`/`:disc:` become real `<a>` tags; inline code/emphasis and indented
literal blocks become `<code>`/`<em>`/`<pre>`.

## The merge: what's regenerated vs. what's curated

kitty's own `Option`/`Group` objects don't carry a short UI `label`, a short
`icon`, or which kind of widget an option should use — those don't exist in
kitty's data at all. So every field kitty *does* provide (`name`, `ctype`,
`default`, `choices`, `description_html`, `multi`, ...) is refreshed from
kitty on every run, while a handful of UI-only fields are **curated** —
carried forward from the schema's previous state, or set to the literal
string `"UNKNOWN"` for anything new:

* group: `icon` (top-level groups only — subgroups render as in-page
  subsections, not sidebar entries).
* option: `app_type` (which widget to use) and `label` (short display
  name).

The app refuses to start while any `"UNKNOWN"` remains (see
`config/__init__.py`) — this is what forces a programmer to curate newly
introduced settings after a kitty update instead of them silently missing a
label. See `../CODING.md` for the full curation workflow and the
`app_type` → widget mapping.

## Platform support

Only validated on Linux. On macOS, kitty's own build needs far fewer system
dependencies (see `kitty_source/docs/build.rst` once cloned) — just run
`kitty_source/dev.sh build` directly instead of using `pixi.toml` here, then
`python3 build_schema.py`, `python3 build_actions.py` and
`python3 build_default_config.py`.
