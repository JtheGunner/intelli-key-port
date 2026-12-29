#!/usr/bin/env python3
"""
Refresh vendor/kkato/ from the k--kato.intellij-idea-keybindings extension
installed on this machine, and record its version in vendor/kkato/VERSION.

vendor/kkato/ is the offline fallback used when no editor / no extension is
present. The build normally reads the installed extension live (see kkato.py);
run this only to update that pinned fallback.

    python3 sync_vendor.py          # or:  ./port.py --sync-vendor
"""

from __future__ import annotations

import shutil
from pathlib import Path

import kkato
import ui

# Key column of the per-file rows ("updated" is the longest key).
ROW_WIDTH = len("updated")


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Refresh vendor/kkato/ from the installed extension.")
    ui.add_no_color_argument(ap)
    args = ap.parse_args(argv)
    ui.configure(no_color=args.no_color)
    ui.heading("Sync vendor")

    hit = kkato.installed_resource_dir()
    if not hit:
        ui.error("no k--kato.intellij-idea-keybindings extension installed - "
                 "cannot refresh vendor/kkato/. Install it in VS Code / Cursor / … first:\n"
                 "code --install-extension k--kato.intellij-idea-keybindings")
        return 1
    res_dir, version = hit
    before = kkato.vendored_version()

    changed = 0
    for rel in kkato.RESOURCE_FILES:
        src = res_dir / rel
        dst = kkato.VENDOR / rel
        if not src.is_file():
            ui.note(f"skip (not in extension): {rel}")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        old = dst.read_bytes() if dst.is_file() else None
        new = src.read_bytes()
        if old != new:
            shutil.copyfile(src, dst)
            changed += 1
            ui.field("updated", rel, width=ROW_WIDTH, key_style="green")
        else:
            ui.field("same", rel, width=ROW_WIDTH, key_style="dim")

    (kkato.VENDOR / "VERSION").write_text(version + "\n", encoding="utf-8")
    ui.blank()
    ui.ok(f"vendor/kkato pinned: v{before} -> v{version}  "
          f"({changed} file(s) changed)  source: {res_dir.parent.name}")
    return 0


if __name__ == "__main__":
    ui.run_cli(main)
