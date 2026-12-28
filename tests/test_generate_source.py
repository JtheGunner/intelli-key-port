"""Which keymap file in source/ generate.py ports (generate.resolve_source_xml)."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import generate

KEYMAP = '<keymap version="1" name="k"/>'


class ResolveSourceXml(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name)
        patcher = mock.patch.object(generate, "SOURCE_DIR", self.source)
        patcher.start()
        self.addCleanup(patcher.stop)

    def add(self, name: str, mtime: int) -> Path:
        path = self.source / name
        path.write_text(KEYMAP, encoding="utf-8")
        os.utime(path, (mtime, mtime))
        return path

    def resolve(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            path = generate.resolve_source_xml()
        return path, err.getvalue()

    def test_several_resolved_files_use_newest_and_note_the_others(self):
        self.add("a.resolved.xml", 1000)
        newest = self.add("b.resolved.xml", 2000)
        self.add("raw.xml", 3000)
        path, err = self.resolve()
        self.assertEqual(path, newest)
        self.assertIn("using newest 'b.resolved.xml'", err)
        self.assertIn("ignoring: a.resolved.xml", err)

    def test_raw_exports_are_the_fallback(self):
        self.add("a.xml", 1000)
        newest = self.add("b.xml", 2000)
        path, err = self.resolve()
        self.assertEqual(path, newest)
        self.assertIn("ignoring: a.xml", err)


if __name__ == "__main__":
    unittest.main()
