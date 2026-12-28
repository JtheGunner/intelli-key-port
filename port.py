#!/usr/bin/env python3
"""
One command for the whole flow:  resolve the active keymap of a JetBrains IDE
(incl. Android Studio)  ->  generate keybindings.generated.json + report.md  ->
install into the IDEs you pick: VS Code-family editors, and (opt-in, via the
picker or --only) JetBrains IDEs incl. Android Studio. Interactive checkbox
prompt when more than one target is found; --only / --dry-run / no tty skip it.

    ./port.py                        # all three steps
    ./port.py --product WebStorm     # (resolve) a different JetBrains IDE
    ./port.py --product AndroidStudio --only PhpStorm   # Android Studio -> PhpStorm
    ./port.py --keymap macOS         # (resolve) a specific keymap
    ./port.py --only Code --dry-run  # (install) restrict / preview
    ./port.py --skip-install         # stop after generate
    ./port.py --skip-resolve         # reuse the existing source/*.resolved.xml
    ./port.py --layer windows-keymap # (generate) stack an override layer (repeatable)
    ./port.py --sync-vendor          # refresh vendor/kkato/ from the installed extension, then exit
    ./port.py --no-color             # plain output (also: NO_COLOR=1; automatic in pipes)

Each step is still runnable on its own:
    python3 resolve_keymap.py [--product ... --keymap ... --app ... --config-dir ...]
    python3 generate.py      [--layer NAME|PATH ...]
    python3 install.py       [--only NAME ... --dry-run --file PATH --resolved PATH]
    python3 sync_vendor.py

`--dry-run` previews the install only; resolve/generate always run (they just
rewrite the git-ignored build artifacts).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import generate            # noqa: E402
import install             # noqa: E402
import resolve_keymap      # noqa: E402
import sync_vendor         # noqa: E402
import ui                  # noqa: E402


def _run(title: str, fn, argv: list[str]) -> None:
    try:
        rc = fn(argv)
    except SystemExit as exc:  # argparse errors / explicit raises inside a step
        rc = exc.code
        if isinstance(rc, str):
            ui.error(rc)
            rc = 1
    if rc:
        sys.exit(f"[port] '{title}' failed (exit {rc}) - stopping.")


def _print_summary(statuses: dict[str, str]) -> None:
    """Closing block: what each step did and where the build files are.

    `ok` means the step ran without an error, not that something was installed:
    install also succeeds when the user cancels the picker.
    """
    ui.heading("Summary", rule="=")
    width = len("keybindings")
    styles = {"ok": "green", "preview": "yellow", "skipped": "dim"}
    for step, status in statuses.items():
        ui.field(step, status, width=width, value_style=styles[status])
    ui.field("keybindings", generate.OUT_KEYBINDINGS, width=width)
    ui.field("report", generate.OUT_REPORT, width=width)
    ui.blank()
    ui.ok("[port] done.")


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    g_res = ap.add_argument_group("resolve step (see resolve_keymap.py)")
    g_res.add_argument("--product", help="JetBrains product (default: PhpStorm)")
    g_res.add_argument("--keymap", help="keymap name (default: the IDE's active keymap)")
    g_res.add_argument("--config-dir", help="explicit <Product><version> config dir")
    g_res.add_argument("--app", help="explicit IDE install dir / .app bundle")

    g_gen = ap.add_argument_group("generate step (see generate.py)")
    g_gen.add_argument("--layer", action="append", metavar="NAME|PATH",
                       help="stack an override layer on overrides.jsonc: layers/NAME.jsonc "
                            "or your own .jsonc file (repeatable, applied in order)")

    g_ins = ap.add_argument_group("install step (see install.py)")
    g_ins.add_argument("--only", action="append", metavar="NAME",
                       help="restrict install to this editor config-folder or JetBrains "
                            "config-dir name / product prefix (repeatable)")
    g_ins.add_argument("--dry-run", action="store_true", help="preview the install")
    g_ins.add_argument("--file", help="keybindings file to install (default: the generated one)")
    g_ins.add_argument("--resolved", metavar="PATH",
                       help="resolved keymap for JetBrains targets (default: the one the "
                            "resolve step just wrote)")

    g_flow = ap.add_argument_group("flow")
    g_flow.add_argument("--skip-resolve", action="store_true",
                        help="reuse the existing source/*.resolved.xml")
    g_flow.add_argument("--skip-install", action="store_true",
                        help="stop after generate")
    g_flow.add_argument("--sync-vendor", action="store_true",
                        help="refresh vendor/kkato/ from the installed extension, then exit")
    ui.add_no_color_argument(g_flow)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    ui.configure(no_color=args.no_color)
    output_argv = ["--no-color"] if args.no_color else []

    if args.sync_vendor:
        _run("sync-vendor", sync_vendor.main, output_argv)
        return 0

    resolve_argv: list[str] = []
    for flag, val in (("--product", args.product), ("--keymap", args.keymap),
                      ("--config-dir", args.config_dir), ("--app", args.app)):
        if val:
            resolve_argv += [flag, val]

    generate_argv: list[str] = []
    for layer in args.layer or []:
        generate_argv += ["--layer", layer]

    install_argv: list[str] = []
    if args.file:
        install_argv += ["--file", args.file]
    if args.resolved:
        install_argv += ["--resolved", args.resolved]
    for name in args.only or []:
        install_argv += ["--only", name]
    if args.dry_run:
        install_argv.append("--dry-run")

    if args.skip_resolve and resolve_argv:
        ui.note(f"[port] --skip-resolve: ignoring {' '.join(resolve_argv)}")
    if args.skip_install and install_argv:
        ui.note(f"[port] --skip-install: ignoring {' '.join(install_argv)}")

    statuses = {"resolve": "skipped", "generate": "ok", "install": "skipped"}
    if not args.skip_resolve:
        _run("resolve", resolve_keymap.main, resolve_argv + output_argv)
        statuses["resolve"] = "ok"
        if not args.resolved and resolve_keymap.last_output:
            install_argv += ["--resolved", str(resolve_keymap.last_output)]
    _run("generate", generate.main, generate_argv + output_argv)
    if not args.skip_install:
        _run("install", install.main, install_argv + output_argv)
        statuses["install"] = "preview" if args.dry_run else "ok"

    _print_summary(statuses)
    return 0


if __name__ == "__main__":
    ui.run_cli(main)
