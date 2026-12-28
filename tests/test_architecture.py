#!/usr/bin/env python3
"""ARCHITECTURE.md's map lists every service, script and surface of the shell, once each, and none that's gone. The
document stays short enough to be read whole, and the files and folders it names exist.
Run with: python3 tests/run.py architecture
"""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SHELL = REPO / 'dots/.config/quickshell/ii'
DOC = REPO / 'ARCHITECTURE.md'
MOST = 12_000  # Bytes: about 3,000 tokens


def section(title):
    return DOC.read_text().split(f'\n## {title}\n')[1].split('\n## ')[0]


def column(index):
    """The names in one column of the map's table, as many times as they're there."""
    rows = [line.split('|')[1:-1] for line in section('The map').splitlines() if line.startswith('|')]
    return sorted(name for row in rows[2:] for name in re.findall(r'`([^`]+)`', row[index]))


class ArchitectureTest(unittest.TestCase):
    maxDiff = None

    def test_the_map_lists_every_service_once(self):
        self.assertEqual(column(1), sorted(path.stem for path in (SHELL / 'services').glob('*.qml')))

    def test_the_map_lists_every_script_once(self):
        scripts = SHELL / 'scripts'
        self.assertEqual(column(2), sorted(str(path.relative_to(scripts)) for path in scripts.rglob('*')
                                           if path.suffix in ('.py', '.sh')))

    def test_the_map_lists_every_surface_once(self):
        self.assertEqual(column(3), sorted(path.name for path in (SHELL / 'modules/ii').iterdir() if path.is_dir()))

    def test_the_paths_it_names_exist(self):
        """A name with a slash or a known extension, outside the map: from the repo's root or from the shell's folder."""
        text = DOC.read_text().replace(section('The map'), '')
        named = {name.split()[0] for name in re.findall(r'`([^`\n]+)`', text) if '<' not in name and '~' not in name}
        paths = {name for name in named if '/' in name or name.endswith(('.qml', '.py', '.sh', '.json'))}
        # Named by where they sit: Hyprland's two folders, and those the text places in another
        elsewhere = {'hyprland/': 'dots/.config/hypr/hyprland', 'custom/': 'dots/.config/hypr/custom',
                     'widgets/': 'dots/.config/quickshell/ii/modules/common/widgets',
                     'home/': 'dots/.config/quickshell/ii/modules/ii/home',
                     'library/': 'dots/.config/quickshell/ii/modules/ii/library',
                     'CalmBar.qml': 'dots/.config/quickshell/ii/modules/ii/bar/CalmBar.qml',
                     'HomeSidebarContent.qml': 'dots/.config/quickshell/ii/modules/ii/sidebarLeft/HomeSidebarContent.qml'}
        self.assertTrue(paths)
        self.assertEqual(sorted(path for path in paths
                                if not (REPO / elsewhere.get(path, path)).exists() and not (SHELL / path).exists()), [])
        self.assertEqual([link for link in re.findall(r'\]\(([^)#:]+)', text) if not (REPO / link).exists()], [])

    def test_it_stays_short(self):
        self.assertLessEqual(DOC.stat().st_size, MOST, "a file's detail goes in its own header")


if __name__ == '__main__':
    unittest.main()
