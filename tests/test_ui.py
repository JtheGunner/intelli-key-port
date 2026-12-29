#!/usr/bin/env python3
"""
Tests for the shared output module and how the scripts use it.

    python3 -m unittest discover -s tests
"""

from __future__ import annotations

import ast
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock as mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import generate  # noqa: E402
import install  # noqa: E402
import kkato  # noqa: E402
import port  # noqa: E402
import prompt_select  # noqa: E402
import resolve_keymap  # noqa: E402
import sync_vendor  # noqa: E402
import ui  # noqa: E402

SCRIPTS = ("port.py", "generate.py", "install.py", "resolve_keymap.py", "sync_vendor.py")
ESC = "\x1b"


class _TtyIO(io.StringIO):
    def isatty(self):
        return True


class OutputCase(unittest.TestCase):
    """Captures both streams in a neutral colour environment."""

    def setUp(self):
        env = {k: v for k, v in os.environ.items() if k not in ("NO_COLOR", "TERM")}
        for patcher in (mock.patch.dict(os.environ, {**env, "TERM": "xterm"}, clear=True),
                        mock.patch.object(ui, "_no_color", False)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def capture(self, fn, *, out_tty: bool = False, err_tty: bool = False):
        out = _TtyIO() if out_tty else io.StringIO()
        err = _TtyIO() if err_tty else io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.result = fn()
        return out.getvalue(), err.getvalue()


class ColorDecision(OutputCase):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(ui, "_enable_windows_vt", return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_on_for_a_terminal(self):
        self.assertTrue(ui.color_enabled(_TtyIO()))

    def test_off_without_a_terminal(self):
        self.assertFalse(ui.color_enabled(io.StringIO()))

    def test_off_when_no_color_is_set(self):
        with mock.patch.dict(os.environ, {"NO_COLOR": "1"}):
            self.assertFalse(ui.color_enabled(_TtyIO()))

    def test_empty_no_color_does_not_count_as_set(self):
        with mock.patch.dict(os.environ, {"NO_COLOR": ""}):
            self.assertTrue(ui.color_enabled(_TtyIO()))

    def test_off_for_dumb_terminal(self):
        with mock.patch.dict(os.environ, {"TERM": "dumb"}):
            self.assertFalse(ui.color_enabled(_TtyIO()))

    def test_flag_switches_colour_off_and_on_again(self):
        ui.configure(no_color=True)
        self.assertFalse(ui.color_enabled(_TtyIO()))
        ui.configure(no_color=False)
        self.assertTrue(ui.color_enabled(_TtyIO()))

    def test_windows_console_without_vt_mode_stays_plain(self):
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(ui, "_enable_windows_vt", return_value=False):
            self.assertFalse(ui.color_enabled(_TtyIO()))

    def test_streams_are_decided_separately(self):
        def both():
            ui.ok("done")
            ui.warning("careful")

        out, err = self.capture(both, out_tty=True)
        self.assertIn(ESC, out)
        self.assertNotIn(ESC, err)
        out, err = self.capture(both, err_tty=True)
        self.assertNotIn(ESC, out)
        self.assertIn(ESC, err)


@unittest.skipIf(sys.platform == "win32", "msvcrt exists on Windows")
class WindowsVtFallback(unittest.TestCase):
    def test_missing_console_api_means_no_colour(self):
        self.assertFalse(ui._enable_windows_vt(_TtyIO()))


class Messages(OutputCase):
    def test_prefix_and_stream(self):
        cases = ((ui.ok, "ok:", "out"), (ui.note, "note:", "err"),
                 (ui.warning, "warning:", "err"), (ui.error, "error:", "err"))
        for fn, prefix, stream in cases:
            with self.subTest(prefix=prefix):
                out, err = self.capture(lambda: fn("text"))
                expected = f"{prefix} text\n"
                self.assertEqual((out, err),
                                 (expected, "") if stream == "out" else ("", expected))

    def test_note_can_go_to_stdout(self):
        self.assertEqual(self.capture(lambda: ui.note("text", to_stdout=True)),
                         ("note: text\n", ""))

    def test_colours_differ_per_message_type(self):
        styles = set()
        for fn in (ui.ok, ui.note, ui.warning, ui.error):
            out, err = self.capture(lambda: fn("text"), out_tty=True, err_tty=True)
            styles.add((out + err).split("m", 1)[0])
        self.assertEqual(len(styles), 4)

    def test_multi_line_message_keeps_its_breaks_indented(self):
        _, err = self.capture(lambda: ui.error("first\nok: second"))
        self.assertEqual(err, "error: first\n       ok: second\n")


class Safe(OutputCase):
    def test_c0_del_and_c1_are_replaced(self):
        self.assertEqual(ui.safe("a\x1b[31m\x00\r\n\t\x7f\x9bz"), "a?[31m??????z")

    def test_newlines_can_be_kept(self):
        self.assertEqual(ui.safe("a\r\nb", keep_newlines=True), "a?\nb")

    def test_other_text_is_unchanged(self):
        self.assertEqual(ui.safe("Schlüssel § → 键"), "Schlüssel § → 键")

    def test_every_output_function_sanitises(self):
        def everything():
            ui.heading("t\x1b[2J")
            ui.field("k\x1b[2J", "v\x1b[2J\nx")
            ui.line("l\x1b[2J")
            for fn in (ui.ok, ui.note, ui.warning, ui.error):
                fn("m\x1b[2J")

        out, err = self.capture(everything)
        self.assertNotIn(ESC, out + err)
        self.assertIn("v?[2J?x\n", out)


class Layout(OutputCase):
    def test_heading_has_rule_and_blank_lines(self):
        out, _ = self.capture(lambda: ui.heading("Resolve"))
        self.assertEqual(out, f"\nResolve\n{'-' * ui.RULE_WIDTH}\n\n")

    def test_fields_are_aligned_to_the_longest_key(self):
        out, _ = self.capture(lambda: ui.fields([("product", "X"), ("a", 1)]))
        self.assertEqual(out, "product : X\na       : 1\n")

    def test_coloured_key_and_separator_stay_contiguous(self):
        out, _ = self.capture(lambda: install._row("wrote", "/x"), out_tty=True)
        self.assertIn("wrote       :", out)

    def test_no_fields_print_nothing(self):
        self.assertEqual(self.capture(lambda: ui.fields([])), ("", ""))


class RunCli(OutputCase):
    def _exit_code(self, main):
        def call():
            with self.assertRaises(SystemExit) as cm:
                ui.run_cli(main)
            return cm.exception.code

        streams = self.capture(call)
        return self.result, *streams

    def test_text_exit_becomes_an_error_with_code_1(self):
        def main():
            raise SystemExit("broken")

        self.assertEqual(self._exit_code(main), (1, "", "error: broken\n"))

    def test_return_value_is_the_exit_code(self):
        self.assertEqual(self._exit_code(lambda: 0), (0, "", ""))
        self.assertEqual(self._exit_code(lambda: 1), (1, "", ""))

    def test_numeric_exit_passes_through(self):
        def main():
            raise SystemExit(2)

        self.assertEqual(self._exit_code(main), (2, "", ""))


class Scripts(OutputCase):
    def test_no_script_prints_directly(self):
        for name in (*SCRIPTS, "jb_keymap.py"):
            tree = ast.parse((ROOT / name).read_text(encoding="utf-8"))
            calls = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call)
                     and isinstance(n.func, ast.Name) and n.func.id == "print"]
            self.assertEqual(calls, [], name)

    def test_every_script_accepts_no_color_and_exits_cleanly(self):
        # An unknown layer / missing path stops each script before it writes.
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, "HOME": home, "USERPROFILE": home, "APPDATA": home,
                   "XDG_CONFIG_HOME": home}
            for name, argv in (
                ("port.py", ["--skip-resolve", "--skip-install", "--layer", "no-such-layer"]),
                ("generate.py", ["--layer", "no-such-layer"]),
                ("install.py", []),
                ("resolve_keymap.py", ["--app", str(Path(home) / "missing")]),
                ("sync_vendor.py", []),
            ):
                with self.subTest(script=name):
                    done = subprocess.run(
                        [sys.executable, str(ROOT / name), "--no-color", *argv],
                        env=env, capture_output=True, text=True)
                    self.assertEqual(done.returncode, 1, done.stderr)
                    self.assertTrue(done.stderr.startswith("error: "), done.stderr)

    @unittest.skipIf(sys.platform == "win32", "pty is POSIX-only")
    def test_colours_on_a_real_terminal_only_without_the_flag(self):
        import pty

        for argv, coloured in (([], True), (["--no-color"], False)):
            with self.subTest(argv=argv):
                master, slave = pty.openpty()
                self.addCleanup(os.close, master)
                subprocess.run(
                    [sys.executable, str(ROOT / "generate.py"), "--layer", "no-such-layer", *argv],
                    stdout=slave, stderr=slave, stdin=subprocess.DEVNULL)
                seen = os.read(master, 4096).decode()
                os.close(slave)
                self.assertIn("Generate", seen)
                self.assertEqual(ESC in seen, coloured, seen)

    def test_sync_vendor_rows_and_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            res, vendor = Path(tmp) / "ext" / "resource", Path(tmp) / "vendor"
            res.mkdir(parents=True)
            vendor.mkdir()
            (res / kkato.RESOURCE_FILES[0]).write_text("{}", encoding="utf-8")
            with mock.patch.object(kkato, "installed_resource_dir", return_value=(res, "2.0")), \
                    mock.patch.object(kkato, "VENDOR", vendor):
                out, err = self.capture(lambda: sync_vendor.main([]))
        self.assertIn(f"updated : {kkato.RESOURCE_FILES[0]}\n", out)
        self.assertIn("ok: vendor/kkato pinned: v? -> v2.0", out)
        self.assertIn("note: skip (not in extension): ", err)

    def test_unresolved_conflicts_are_one_warning_on_stderr(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            source = tmp / "k.xml"
            source.write_text('<keymap version="1" name="k" />', encoding="utf-8")
            conflict = [("ctrl+x", [("one", "", "generated"), ("two", "", "generated")])]
            with mock.patch.object(generate, "resolve_source_xml", return_value=source), \
                    mock.patch.object(generate, "OUT_KEYBINDINGS", tmp / "out.json"), \
                    mock.patch.object(generate, "OUT_REPORT", tmp / "report.md"), \
                    mock.patch.object(generate, "ROOT", tmp), \
                    mock.patch.object(generate, "find_key_conflicts", return_value=(conflict, [])):
                out, err = self.capture(lambda: generate.main([]))
        self.assertIn("\nGenerate\n---", out)
        self.assertIn("ok: generated ", out)
        self.assertIn("warning: 1 key(s) bound to 2+ commands", err)
        self.assertIn("\n         ctrl+x  ->  one, two\n", err)


class InstallOutput(OutputCase):
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dst = Path(tmp.name) / "User" / "keybindings.json"
        self.dst.parent.mkdir()
        self.src = Path(tmp.name) / "kb.json"
        self.src.write_text("[]", encoding="utf-8")
        self.targets = [("Code", "VS Code", self.dst)]
        for patcher in (
            mock.patch.object(install, "discover_targets", lambda wanted: self.targets),
            mock.patch.object(install, "discover_jetbrains_targets", lambda: []),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_dry_run_is_marked_as_preview(self):
        out, _ = self.capture(lambda: install.main(["--dry-run", "--file", str(self.src)]))
        self.assertIn("\nInstall (dry run - preview)\n", out)
        self.assertIn(f"would write : {self.dst}", out)
        self.assertTrue(out.endswith("\nnote: dry run - nothing was installed\n"), out)
        self.assertFalse(self.dst.exists())

    def test_real_run_is_not_marked_as_preview(self):
        out, _ = self.capture(lambda: install.main(["--file", str(self.src)]))
        self.assertIn("\nInstall\n", out)
        self.assertIn(f"wrote       : {self.dst}", out)
        self.assertIn("\nok: done - 1 editor(s).", out)
        self.assertNotIn("dry run", out)

    def _picker_call(self, *argv: str, env: dict | None = None):
        self.targets = [("Code", "VS\x1b[2J Code", self.dst), ("Cursor", "Cursor", self.dst)]
        with mock.patch.object(install, "choose", return_value=None) as choose, \
                mock.patch.object(sys.stdin, "isatty", lambda: True), \
                mock.patch.object(ui, "_enable_windows_vt", return_value=True), \
                mock.patch.dict(os.environ, env or {}):
            self.capture(lambda: install.main(["--file", str(self.src), *argv]), out_tty=True)
        return choose.call_args

    def test_picker_labels_are_sanitised(self):
        labels = self._picker_call().args[0]
        self.assertTrue(labels[0].startswith("VS?[2J Code"), labels[0])

    def test_picker_follows_the_colour_decision(self):
        self.assertTrue(self._picker_call().kwargs["color"])
        self.assertFalse(self._picker_call("--no-color").kwargs["color"])
        self.assertFalse(self._picker_call(env={"TERM": "dumb"}).kwargs["color"])


class PickerColor(OutputCase):
    def _draw(self, color: bool) -> str:
        with mock.patch.multiple(prompt_select, _RESET="\x1b[0m", _BOLD="\x1b[1m",
                                 _DIM="\x1b[2m", _GREEN="\x1b[32m", _CYAN="\x1b[36m"):
            out, _ = self.capture(lambda: prompt_select._interact(
                ["one", "two"], [True, False], "pick", color, lambda: "\r"))
        self.assertEqual(self.result, [0])
        return out

    def test_plain_picker_has_same_text_without_styles(self):
        coloured, plain = self._draw(True), self._draw(False)
        self.assertIn("\x1b[32m[x]\x1b[0m", coloured)
        self.assertIn("❯ [x] one", plain)
        self.assertEqual(prompt_select._STYLE_CODE.sub("", coloured), plain)

    def test_picker_and_ui_agree_on_no_color(self):
        # The picker reads NO_COLOR on import, so each value needs a new process.
        for value, coloured in (("", True), ("1", False)):
            with self.subTest(NO_COLOR=value):
                done = subprocess.run(
                    [sys.executable, "-c", "import prompt_select; print(prompt_select._COLOR)"],
                    cwd=ROOT, env={**os.environ, "NO_COLOR": value},
                    capture_output=True, text=True, check=True)
                self.assertEqual(done.stdout.strip(), str(coloured))


class PortOutput(OutputCase):
    def setUp(self):
        super().setUp()
        self.calls: dict[str, list[str]] = {}
        for name, module in (("resolve", resolve_keymap), ("generate", generate),
                             ("install", install), ("sync-vendor", sync_vendor)):
            patcher = mock.patch.object(module, "main", self._recorder(name))
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.object(resolve_keymap, "last_output", None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _recorder(self, name: str):
        def fn(argv):
            self.calls[name] = list(argv)
            return 0
        return fn

    def test_no_color_is_forwarded_to_every_step(self):
        self.capture(lambda: port.main(["--no-color"]))
        self.capture(lambda: port.main(["--no-color", "--sync-vendor"]))
        self.assertEqual(self.calls, dict.fromkeys(
            ("resolve", "generate", "install", "sync-vendor"), ["--no-color"]))

    def test_nothing_is_forwarded_without_the_flag(self):
        self.capture(lambda: port.main([]))
        self.assertEqual(self.calls, {"resolve": [], "generate": [], "install": []})

    def test_no_color_is_not_reported_as_ignored(self):
        _, err = self.capture(
            lambda: port.main(["--no-color", "--skip-resolve", "--skip-install"]))
        self.assertEqual(err, "")

    def test_summary_lists_status_and_paths(self):
        for argv, resolve, install_status in (
            ([], "ok", "ok"),
            (["--dry-run"], "ok", "preview"),
            (["--skip-resolve", "--skip-install"], "skipped", "skipped"),
        ):
            with self.subTest(argv=argv):
                out, _ = self.capture(lambda: port.main(argv))
                self.assertEqual(self.result, 0)
                self.assertEqual(out, (
                    f"\nSummary\n{'=' * ui.RULE_WIDTH}\n\n"
                    f"resolve     : {resolve}\n"
                    "generate    : ok\n"
                    f"install     : {install_status}\n"
                    f"keybindings : {generate.OUT_KEYBINDINGS}\n"
                    f"report      : {generate.OUT_REPORT}\n"
                    "\nok: [port] done.\n"))

    def test_text_exit_of_a_step_is_an_error_and_stops(self):
        def failing(argv):
            raise SystemExit("no keymap")

        def call():
            with self.assertRaises(SystemExit) as cm:
                port.main([])
            return cm.exception.code

        with mock.patch.object(generate, "main", failing):
            out, err = self.capture(call)
        self.assertEqual(err, "error: no keymap\n")
        self.assertEqual(self.result, "[port] 'generate' failed (exit 1) - stopping.")
        self.assertNotIn("install", self.calls)
        self.assertNotIn("Summary", out)


if __name__ == "__main__":
    unittest.main()
