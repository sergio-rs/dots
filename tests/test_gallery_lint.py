#!/usr/bin/env python3
"""Every shared widget (the .qml files of modules/common/widgets itself, not its subfolders) and each of the bar's shared
popup pieces is either a specimen in the component gallery (modules/ii/gallery) or a helper in
docs/design/components/README.md's table, and each specimen has its section in one of that folder's files.

Read from the files, so it says so in a second; that the gallery really shows them is tests/test_gallery_qml.py's.
Run with: python3 tests/run.py gallery_lint
"""
import re
import unittest

from shell_harness import SOURCE

BAR_PIECES = {'PopupFrame', 'PopupSection', 'PopupRow', 'PopupStateRows', 'PopupButton', 'PopupChip', 'BarPill', 'CoverRow',
              'ItemMenu'}
# A surface's own piece the gallery shows as well, as only there can its states be forced (the right sidebar's status
# row, the wallpaper selector's cell, the file picker's tile, the desktop's clock and weather, the dock's app, the
# on-screen keyboard's key)
SURFACE_PIECES = {'NotificationStatusButton', 'WallpaperDirectoryItem', 'FilePickerItem', 'ClockWidget', 'WeatherWidget',
                  'DockAppButton', 'OskKey'}
WIDGETS = {path.stem for path in (SOURCE / 'modules/common/widgets').glob('*.qml')}
COMPONENTS = SOURCE.parents[3] / 'docs/design/components'


# The names the gallery's files give their specimens, one each
def specimens():
    return [name for path in sorted((SOURCE / 'modules/ii/gallery').glob('*.qml'))
            for name in re.findall(r'^\s*GallerySpecimen \{\n\s*name: "(\w+)"$', path.read_text(), flags=re.M)]


# The names in backticks of the headings in docs/design/components
def sections():
    return {name for path in COMPONENTS.glob('*.md') for line in path.read_text().splitlines() if line.startswith('#')
            for name in re.findall(r'`(\w+)`', line)}


# The widgets of the README's helpers' table: no look of their own, or none without live data, so not on the gallery
def helpers():
    table = (COMPONENTS / 'README.md').read_text().split('\n## Helpers\n', 1)[1].split('\n## ', 1)[0]
    return set(re.findall(r'^\| `(\w+)` \|', table, flags=re.M))


class GalleryLintTest(unittest.TestCase):
    def test_every_shared_component_is_a_specimen_or_a_helper(self):
        expected = WIDGETS | BAR_PIECES | SURFACE_PIECES
        shown = set(specimens()) | helpers()
        self.assertEqual(sorted(expected - shown), [], 'neither a specimen in modules/ii/gallery nor a helper in '
                                                       'docs/design/components/README.md')
        self.assertEqual(sorted(shown - expected), [], 'a specimen or helper with no such shared component')
        self.assertEqual(sorted(set(specimens()) & helpers()), [], 'both a specimen and a helper')

    def test_each_specimen_has_its_section_in_the_docs(self):
        self.assertEqual(sorted(set(specimens()) - sections()), [], 'a specimen with no section in docs/design/components')


if __name__ == '__main__':
    unittest.main()
