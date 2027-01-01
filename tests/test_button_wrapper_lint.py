#!/usr/bin/env python3
"""A button is one of the shared set (DESIGN.md, "Patterns": "don't build your own button"): a QML file whose root is
`RippleButton`, or an inline `component X: RippleButton`, is a button of its own, and only the set's own pieces and the
exceptions below, each with its reason, may be one. A new wrapper fails here: use `PopupButton`'s variants and sizes
(`ButtonVariants`), or add the exception with why nothing shared is like it.

A lint kept as a test, as tests/test_token_lint.py is: it forbids a class of text and never requires one.
Run with: python3 tests/run.py button_wrapper_lint
"""
import re
import unittest

from test_token_lint import SHELL, shell_files

# The shared button set: the buttons every other one is built from (DESIGN.md, "Which button")
SET = {
    'modules/common/widgets/PopupButton.qml': 'the button, drawn from ButtonVariants',
    'modules/common/widgets/ConnectedButton.qml': "a connected group's or a split button's segment",
    'modules/common/widgets/FloatingActionButton.qml': "M3's FAB",
    'modules/ii/bar/BarPill.qml': 'a bar pill, drawn from ButtonVariants',
    'modules/ii/bar/PopupChip.qml': "M3's chip, drawn from ButtonVariants.chips",
}

# Path -> why it is a button of its own. Keep it shrinking: an entry goes once its file moves onto the set.
ALLOWED = {
    'modules/common/widgets/NotificationGroupExpandButton.qml': "the Pixel's notification expand pill, not an M3 button: "
        'its count before its arrow, inside the 12 sp header line, as on the Pixel',
    'modules/ii/sidebarRight/calendar/CalendarDayButton.qml': "M3's date picker's day cell",
    'modules/common/widgets/ToolbarTabButton.qml': 'a tab under its bar\'s sliding indicator, not a button',
    'modules/common/widgets/NavigationRailExpandButton.qml': "the settings rail's menu button",
    'modules/common/widgets/ConfigSwitch.qml': 'a settings row whose whole width flips its switch',
    'modules/common/widgets/ContentSubpage.qml': 'a settings row that opens its page',
    'modules/common/widgets/DialogListItem.qml': "a dialog's list row",
    'modules/common/widgets/LightDarkPreferenceButton.qml': 'a card holding a sketch of a window in each scheme',
    'modules/common/widgets/WallpaperCard.qml': 'a card holding a picture and its name',
    'modules/ii/overview/SearchAppCell.qml': "the Pixel's app drawer cell, its icon over its name, on StateSurface",
    'modules/common/widgets/SearchItem.qml': "the launcher's result row, on StateSurface: a list row whose group corners follow "
        'the keys and the pointer, its actions PopupButtons',
    'modules/ii/overview/LayoutTile.qml': 'a card holding a layout drawn to scale and its name, on StateSurface',
    'modules/ii/overview/LayoutSlot.qml': "a layout's slot, drawn to scale with its app and what would happen in it, on StateSurface",
    'modules/ii/onScreenKeyboard/OskKey.qml': "Gboard's key, no M3 button: it types on press and release, a modifier "
        'held across keys, its colours from ButtonVariants',
    'modules/ii/bar/MenuEntry.qml': "M3's menu entry, ItemMenu's and the tray menu's, on StateSurface",
}


def wrappers(text):
    """The lines where the file makes a button of its own: its root, or an inline component, a RippleButton."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        if re.match(r'RippleButton\s*\{', line) or re.match(r'\s*component\s+\w+\s*:\s*RippleButton\s*\{', line):
            found.append(number)
    return found


class ButtonWrapperLintTest(unittest.TestCase):
    def test_no_button_of_its_own_outside_the_set(self):
        found = [f'{path}:{n}' for path in shell_files() if path not in SET and path not in ALLOWED
                 for n in wrappers((SHELL / path).read_text())]
        self.assertEqual(found, [], '\na button of its own: use PopupButton (ButtonVariants), or add it to ALLOWED with why\n'
                         + '\n'.join(found))

    def test_every_entry_is_still_a_wrapper(self):
        files = set(shell_files())
        stale = [path for path in [*SET, *ALLOWED] if path not in files or not wrappers((SHELL / path).read_text())]
        self.assertEqual(stale, [], 'an entry whose file no longer wraps RippleButton: take it out')

    def test_it_catches_a_wrapper(self):
        caught = ['import QtQuick\nRippleButton {\n    buttonRadius: Tokens.shape.small\n}',
                  'Item {\n    component BigButton: RippleButton {\n        implicitHeight: 66\n    }\n}']
        passed = ['import QtQuick\nPopupButton {\n    variant: "icon"\n}',
                  'Item {\n    RippleButton { buttonText: "Act" }\n}',  # A use, not a wrapper
                  '// RippleButton {\nItem {}']
        self.assertEqual([bool(wrappers(text)) for text in caught], [True, True])
        self.assertEqual([bool(wrappers(text)) for text in passed], [False, False, False])


if __name__ == '__main__':
    unittest.main()
