#!/usr/bin/env python3
"""Every icon in the shell's icons folder (assets/icons) is named by the shell's QML, and every one it names is there:
an unused one is still third-party art to credit, and a missing one draws nothing.
Run with: python3 tests/run.py icons_used
"""
import re
import unittest
from pathlib import Path

SHELL = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii'
# A quoted name. A bare "-symbolic", as in endsWith(), isn't one
NAME = re.compile(r"""["']([a-z][a-z0-9-]*-symbolic)["']""")


class IconsUsedTest(unittest.TestCase):
    def test_the_folder_and_the_qml_name_the_same_icons(self):
        folder = SHELL / 'assets/icons'
        there = {str(p.relative_to(folder)) for p in folder.rglob('*') if not p.is_dir()}
        named = {f'{name}.svg' for qml in SHELL.rglob('*.qml') for name in NAME.findall(qml.read_text())}
        self.assertEqual(there, named)


if __name__ == '__main__':
    unittest.main()
