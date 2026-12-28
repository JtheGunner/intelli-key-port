# source/

`resolve_keymap.py` writes `<active-keymap-name>.resolved.xml` here — a flat,
fully-inherited copy of your IDE's **active** keymap. It is per-user output and
is git-ignored.

No JetBrains IDE on this machine? Drop a raw *Settings → Keymap → gear →
Export Keymap* `.xml` here (any file name) and run `./port.py --skip-resolve`
(or `python3 generate.py`). `generate.py` prefers a `*.resolved.xml`, else
falls back to any `<keymap>` XML in this folder. `install.py` has no such
fallback: for JetBrains targets it needs a `*.resolved.xml` or `--resolved PATH`.

Several `*.resolved.xml` files here? Both scripts use the newest one (by
modification time) and print a note naming the files they ignore.
