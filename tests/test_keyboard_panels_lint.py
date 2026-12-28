#!/usr/bin/env python3
"""A panel of the shell that can have the keyboard says so to GlobalFocusGrab.addUngrabbed.

The clipboard pastes into the window the launcher was opened over, unless a panel had the keyboard
(GlobalFocusGrab.hasKeyboard), which it can only ask of the panels it knows. One left out has what is copied pasted
into the window behind it.
Run with: python3 tests/run.py keyboard_panels
"""
import re
import unittest
from pathlib import Path

SHELL = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii'
IN_THE_GRAB = 'in the focus grab (addDismissable) all the time it is up'
KNOWN = {
    'modules/ii/overview/Overview.qml': 'the launcher itself',
    'modules/ii/photoFullscreen/PhotoFullscreen.qml': IN_THE_GRAB,
    'modules/ii/sidebarLeft/SidebarLeft.qml': IN_THE_GRAB,
    'modules/ii/sidebarRight/SidebarRight.qml': IN_THE_GRAB,
    'modules/ii/wallpaperSelector/WallpaperSelector.qml': IN_THE_GRAB,
}


def unregistered(text):
    text = re.sub(r'//.*', '', text)
    return bool(re.search(r'\bkeyboardFocus\s*:', text)) and 'GlobalFocusGrab.addUngrabbed(' not in text


class KeyboardPanelsLintTest(unittest.TestCase):
    def test_each_panel_that_takes_the_keyboard_is_registered(self):
        found = {str(path.relative_to(SHELL)) for path in SHELL.rglob('*.qml') if unregistered(path.read_text())}
        self.assertEqual(sorted(found - set(KNOWN)), [], 'call GlobalFocusGrab.addUngrabbed(window) as it completes')
        self.assertEqual(sorted(set(KNOWN) - found), [], 'registered or gone: take it off the list')

    def test_the_lint_finds_one(self):
        panel = 'PanelWindow {\n    WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand\n'
        self.assertTrue(unregistered(panel + '    // GlobalFocusGrab.addUngrabbed(panel)\n}'))
        self.assertFalse(unregistered(panel + '    Component.onCompleted: GlobalFocusGrab.addUngrabbed(panel)\n}'))
        self.assertFalse(unregistered('PanelWindow {\n    // WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand\n}'))


if __name__ == '__main__':
    unittest.main()
