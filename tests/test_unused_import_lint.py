#!/usr/bin/env python3
"""A QML file of the shell imports only what it uses: an import of one of the shell's own folders (`import qs.…`,
`import "./…"`) names a type the file uses, and an import `as Name` has its name used. What a change stops using
goes out with it.

A lint kept as a test, as tests/test_token_lint.py is. The imports that were unused when the lint landed are listed
in tests/unused_imports.txt, which only shrinks: a new one fails, and so does a line there whose import is used or
gone. Qt's and Quickshell's own modules without a name are not checked, as what they provide is not in this
repository.
Run with: python3 tests/run.py unused_import_lint
"""
import re
import unittest
from pathlib import Path

from test_token_lint import SHELL, Source, shell_files

KNOWN = Path(__file__).with_name('unused_imports.txt')
AT_MOST = 284  # its lines when it was last shortened: lower it with the list, never raise it
IMPORT = re.compile(r'^\s*import\s+(?:(?P<module>[\w.]+)|"(?P<path>[^"]+)")(?:\s+[\d.]+)?(?:\s+as\s+(?P<name>\w+))?\s*;?\s*$')
STRING = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'')
INSERT = re.compile(r'\$\{([^{}]*)\}')
EXPORT = re.compile(r'^(?:singleton\s+)?(\w+)\s+[\d.]+\s+\S+', re.M)


def provided(folder):
    """The type names a folder gives a file that imports it: its capitalised QML files, and what its qmldir names."""
    qmldir = folder / 'qmldir'
    return {p.stem for p in folder.glob('*.qml') if p.stem[:1].isupper()} | set(EXPORT.findall(qmldir.read_text()) if qmldir.is_file() else ())


def unused(path, text, shell=SHELL):
    """Each import of the file at path (relative to shell) that nothing in it uses, as written."""
    lines = Source(text, path).lines
    imports = [(line.strip(), m) for line in lines if (m := IMPORT.match(line))]
    # A name in a text is no use, but one in a template's ${...} is, quotes round it or not
    body = STRING.sub(lambda m: ' '.join(INSERT.findall(m[0])), '\n'.join(line for line in lines if not IMPORT.match(line)))
    found = []
    for written, m in imports:
        if m['name']:
            names = {m['name']}
        elif m['module'] and (m['module'] == 'qs' or m['module'].startswith('qs.')):
            names = provided(shell.joinpath(*m['module'].split('.')[1:]))
        elif m['path'] and (shell / path).parent.joinpath(m['path']).is_dir():
            names = provided((shell / path).parent / m['path'])
        else:
            continue
        if names and not re.search(r'\b(?:' + '|'.join(map(re.escape, sorted(names))) + r')\b', body):
            found.append(written)
    return found


def known():
    return {tuple(line.split('\t')) for line in KNOWN.read_text().splitlines() if line and not line.startswith('#')}


class UnusedImportLintTest(unittest.TestCase):
    def test_no_file_imports_what_it_does_not_use(self):
        found = {(path, written) for path in shell_files() for written in unused(path, (SHELL / path).read_text())}
        self.assertEqual(sorted(found - known()), [], 'an import nothing in its file uses: take it out')
        self.assertLessEqual(len(known()), AT_MOST, f'{KNOWN.name} grew: it only shrinks')
        self.assertEqual(sorted(known() - found), [],
                         f'a line of {KNOWN.name} whose import is used now, or gone: take the line out')

    def test_the_lint_fires_on_seeded_imports(self):
        path = 'modules/ii/bar/Seed.qml'
        seeds = {
            'import qs.modules.common.functions\nItem {}': ['import qs.modules.common.functions'],
            'import qs.modules.common.functions\nItem { color: ColorUtils.mix(a, b, 0.5) }': [],
            'import qs.modules.common.functions\nItem {} // ColorUtils': ['import qs.modules.common.functions'],
            'import qs.modules.common.functions\nItem { property string s: "ColorUtils" }': ['import qs.modules.common.functions'],
            'import qs.modules.common.functions\nItem { property string s: `\'${ColorUtils.mix(a, b, 0.5)}\'` }': [],
            'import qs\nItem { property var shell }': ['import qs'],
            'import qs\nItem { visible: GlobalStates.barOpen }': [],
            'import "../../common/widgets"\nItem {}': ['import "../../common/widgets"'],
            'import "../../common/widgets"\nStyledText {}': [],
            'import QtQuick.Layouts as L\nItem {}': ['import QtQuick.Layouts as L'],
            'import QtQuick.Layouts as L\nL.RowLayout {}': [],
            'import "./notifications.js" as Notifications\nItem {}': ['import "./notifications.js" as Notifications'],
            'import QtQuick\nimport Quickshell.Io\nItem {}': [],
        }
        for text, expected in seeds.items():
            with self.subTest(text=text):
                self.assertEqual(unused(path, text), expected)


if __name__ == '__main__':
    unittest.main()
