# CLAUDE.md

## Mode

`full-en` — code and all communication in English.

## Project

Desktop GUI for configuring the [kitty](https://github.com/kovidgoyal/kitty) terminal.
Python 3.12+, PySide6 (Qt6), src layout.
Author: Marcel Spock <mrspock@cardolan.net> | License: GPL-3.0-or-later

## Stack

- GUI: PySide6, hand-built widgets (no Qt Designer .ui files)
- Settings schema: `src/pb_kitty_config_studio/config/schema.json` —
  generated directly from kitty's own option definitions by
  `schema_builder/` (`make kitty-schema-skeleton`), then curated by hand for
  the fields kitty has no equivalent for (`app_type`, `label`, `icon`,
  `allow_auto`, `min`/`max`/`step`); the GUI form is generated entirely from
  it. See `CODING.md` for the full pipeline — start there before touching a
  setting.
- i18n: gettext via pybabel, plus a dedicated extraction method for
  `schema.json`'s `label`/`title` strings (`config/_babel_extractor.py`)
- Tests: pytest (+ pytest-qt for anything that needs a QApplication)
- Lint: ruff (line-length 88, target py312)
- Env: pixi (conda-forge channel) — `make venv`
- Packaging: PyInstaller (`PBKittyConfigStudio.spec`) — `make dist`

## Layout

```text
schema_builder/             standalone tool: kitty source → config/schema.json
src/pb_kitty_config_studio/
├── __init__.py            version
├── __main__.py             CLI entry point / QApplication bootstrap
├── i18n.py                 gettext bootstrap
├── config/
│   ├── schema.json          the settings schema (source of truth, generated + curated)
│   ├── _babel_extractor.py  pulls label/title out of schema.json for pybabel
│   └── __init__.py          schema loader (load_schema [+ UNKNOWN gate], iter_settings)
├── core/
│   └── kitty_conf.py        read/parse/write kitty.conf, backup, hot-reload
├── ui/
│   ├── widgets.py            one widget class per app_type
│   └── main_window.py        sidebar + search + generated settings form
├── resources/                bundled icon
└── locale/                   gettext catalogues (en, fr, …)
```

## Commands

- `make venv` — create/update the pixi env
- `make run` — launch the app
- `make test` / `make lint` / `make format`
- `make kitty-schema-skeleton` — regenerate `config/schema.json` from kitty's source
- `make translate` — extract strings, update/compile .po → .mo
  (`make new-lang LOCALE=xx` to add one)
- `make dist` / `make srcdist` — PyInstaller executable / source archive

## I18n

### Auto-translation markers

All auto-translated strings are tagged `==AUTO==` (format varies by
mechanism — see the `translations` and `update-translation` skills).
Remove the marker once a human has reviewed and validated the string.
Use `grep -r "==AUTO=="` to list pending strings.

## Notes

- Every save writes the *entire* current form state to kitty.conf (matching
  the original prototype's behaviour), not just changed keys; an existing
  line is rewritten in place (including commented-out ones), everything else
  in the file is left untouched. A value equal to its schema default is
  written back as a commented-out line rather than an active one.
- A timestamped backup (`kitty.conf.bak_<ISO date>`) is written before every save.
- Reload is best-effort (`pkill -USR1 kitty`); failure is not fatal.
- The app refuses to start if `config/schema.json` still has any field set
  to the literal `"UNKNOWN"` — see `CODING.md` for the curation workflow.
