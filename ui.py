#!/usr/bin/env python3
"""
Shared terminal output for all scripts - stdlib only.

Layout helpers (heading, field, line) write to stdout. Messages carry an ASCII
prefix: `ok:` on stdout; `note:`, `warning:` and `error:` on stderr.

Colour is decided at every write, separately for stdout and stderr. It is off
when the stream is not a terminal, when NO_COLOR is set and not empty, when
TERM=dumb, or after configure(no_color=True) (the --no-color flag). Text passed
in is untrusted (paths, keymap names, extension versions): control characters
are replaced before the module adds its own colour codes.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import re
import sys
from typing import Callable, Iterable, TextIO

RULE_WIDTH = 60

_RESET = "\x1b[0m"
_STYLES = {
    "bold": "\x1b[1m",
    "dim": "\x1b[2m",
    "red": "\x1b[31m",
    "green": "\x1b[32m",
    "yellow": "\x1b[33m",
    "cyan": "\x1b[36m",
}

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_CONTROL_CHARS_EXCEPT_NEWLINE = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]")

_ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004

_no_color = False


# --------------------------------------------------------------------------- #
# colour decision
# --------------------------------------------------------------------------- #
def add_no_color_argument(parser: argparse._ActionsContainer) -> None:
    parser.add_argument("--no-color", action="store_true",
                        help="plain output without colours (NO_COLOR and TERM=dumb do the same)")


def configure(*, no_color: bool) -> None:
    """Apply the --no-color flag to all following output of this process."""
    global _no_color
    _no_color = no_color


def _enable_windows_vt(stream: TextIO) -> bool:
    """Switch a Windows console to ANSI escape handling; False if it cannot."""
    try:
        import ctypes
        import msvcrt
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        handle = wintypes.HANDLE(msvcrt.get_osfhandle(stream.fileno()))
        mode = wintypes.DWORD()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        if mode.value & _ENABLE_VIRTUAL_TERMINAL_PROCESSING:
            return True
        return bool(kernel32.SetConsoleMode(
            handle, wintypes.DWORD(mode.value | _ENABLE_VIRTUAL_TERMINAL_PROCESSING)))
    except (ImportError, AttributeError, OSError, ValueError):
        return False


def color_enabled(stream: TextIO) -> bool:
    if _no_color or os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        return False
    if not stream.isatty():
        return False
    return sys.platform != "win32" or _enable_windows_vt(stream)


# --------------------------------------------------------------------------- #
# text
# --------------------------------------------------------------------------- #
def safe(value: object, *, keep_newlines: bool = False) -> str:
    """`value` as text with control characters (C0, DEL, C1) replaced by `?`."""
    pattern = _CONTROL_CHARS_EXCEPT_NEWLINE if keep_newlines else _CONTROL_CHARS
    return pattern.sub("?", str(value))


def _styled(text: str, style: str | None, stream: TextIO) -> str:
    if style is None or not color_enabled(stream):
        return text
    return f"{_STYLES[style]}{text}{_RESET}"


def _write(text: str, stream: TextIO) -> None:
    if stream is sys.stderr:
        # Keep the order when both streams end up in the same log file. A closed
        # stdout pipe must not abort the run here; it surfaces on stdout itself.
        with contextlib.suppress(OSError):
            sys.stdout.flush()
    print(text, file=stream)


# --------------------------------------------------------------------------- #
# layout (stdout)
# --------------------------------------------------------------------------- #
def blank() -> None:
    _write("", sys.stdout)


def heading(title: str, *, rule: str = "-") -> None:
    """Section title over a rule, with a blank line before and after."""
    out = sys.stdout
    blank()
    _write(_styled(safe(title), "bold", out), out)
    _write(_styled(rule * RULE_WIDTH, "dim", out), out)
    blank()


def field(key: str, value: object, *, width: int = 0,
          key_style: str = "cyan", value_style: str | None = None) -> None:
    """One `key : value` row; `width` pads the key so that rows line up."""
    out = sys.stdout
    label = _styled(f"{safe(key):<{width}} :", key_style, out)
    _write(f"{label} {_styled(safe(value), value_style, out)}", out)


def fields(rows: Iterable[tuple[str, object]]) -> None:
    """A block of `key : value` rows, aligned to the longest key."""
    rows = list(rows)
    width = max((len(key) for key, _ in rows), default=0)
    for key, value in rows:
        field(key, value, width=width)


def line(text: str) -> None:
    """Indented detail row below a message or a field block."""
    _write(f"  {safe(text)}", sys.stdout)


# --------------------------------------------------------------------------- #
# messages
# --------------------------------------------------------------------------- #
def _message(prefix: str, style: str, text: object, stream: TextIO) -> None:
    # Continuation lines are indented, so text from outside that contains a line
    # break cannot pass for a message of its own.
    indent = "\n" + " " * (len(prefix) + 1)
    body = safe(text, keep_newlines=True).replace("\n", indent)
    _write(f"{_styled(prefix, style, stream)} {body}", stream)


def ok(text: object) -> None:
    _message("ok:", "green", text, sys.stdout)


def note(text: object, *, to_stdout: bool = False) -> None:
    """A hint on stderr; `to_stdout` is for notes that are the step's result."""
    _message("note:", "cyan", text, sys.stdout if to_stdout else sys.stderr)


def warning(text: object) -> None:
    _message("warning:", "yellow", text, sys.stderr)


def error(text: object) -> None:
    _message("error:", "red", text, sys.stderr)


# --------------------------------------------------------------------------- #
# script entry
# --------------------------------------------------------------------------- #
def run_cli(main: Callable[[], int]) -> None:
    """Run `main` and exit; `SystemExit("text")` is shown as an error (exit 1)."""
    try:
        code = main()
    except SystemExit as exc:
        if not isinstance(exc.code, str):
            raise
        error(exc.code)
        code = 1
    raise SystemExit(code)
