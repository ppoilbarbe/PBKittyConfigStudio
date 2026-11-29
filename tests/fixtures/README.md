# Test fixtures

## `kitty_default.conf`

A frozen, byte-for-byte snapshot of kitty's own pristine, fully-commented
example configuration — the same content `core/kitty_conf.py`'s
`generate_default_config()` produces via `kitty +runpy` (see `CODING.md`).

Captured from kitty 0.32.2. Used by:

- `test_kitty_conf.py`, to exercise `parse_config()`/`apply_settings()`
  against realistic content — real `kitty.conf` files mix several line
  shapes a hand-written test snippet easily misses, in particular a bare
  `# key` marker with **no value at all** for a setting with nothing
  meaningful to show as a default (e.g. `# symbol_map`, `# env` — kitty
  writes the actual example separately, as `#:`-prefixed documentation
  lines). Exactly this shape caused a real bug once: the regex locating a
  line to rewrite required at least one value after the key, so it never
  matched a bare marker and the new value was appended at the end of the
  file instead of replacing it in place.
- `test_mappings.py`, to exercise `default_bindings_sections()`'s parsing of
  the `# map ...`/`# mouse_map ...` comment blocks documenting kitty's
  compiled-in default bindings.

This file is a static test asset, not regenerated automatically — doing so
would require a real, launchable `kitty` binary in CI, which is exactly
what this fixture avoids needing. Refresh it manually and deliberately
(review the diff) if kitty's example-config format itself changes in a way
that matters to the parsing logic:

```bash
pixi run -- python3 -c "
from pb_kitty_config_studio.core import kitty_conf
open('tests/fixtures/kitty_default.conf', 'w', encoding='utf-8').write(
    kitty_conf.generate_default_config()
)
"
```
