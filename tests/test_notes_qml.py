#!/usr/bin/env python3
"""Load the Notes overlay's editor in isolated, offscreen Quickshell.

The editor is a text area as the lone child of a ScrollView.  Anchored to its parent there, it was
only as wide as its content -- its widest line, or the placeholder's -- and wrapped at that width
however wide the overlay was.  The width is a plain binding, so offscreen loading can hold it: the
same isolated setup as the shell's other harnesses (tests/shell_harness.py), with the editor.
Run with: python3 -m unittest discover -s tests -p 'test_notes_qml.py' -v
"""
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.ii.overlay.notes
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    NotesContent {
        id: notes
        width: 800
        height: 500
    }

    // NotesContent does not expose its editor; it is the one item with a cursor and a placeholder.
    function findEditor(item) {
        if (item.cursorRectangle !== undefined && item.placeholderText !== undefined) return item;
        for (const child of item.children) {
            const found = findEditor(child);
            if (found) return found;
        }
        if (item.contentItem && item.contentItem !== item) return findEditor(item.contentItem);
        return null;
    }

    Timer {
        interval: 1500
        running: true
        repeat: false
        onTriggered: {
            const editor = harnessRoot.findEditor(notes);
            console.log("TEST load ok: " + (editor !== null));
            editor.text = "Test" + " ".repeat(200);
            editor.cursorPosition = editor.text.length;
            console.log("TEST spaces cursor: " + Math.round(editor.cursorRectangle.x) + "/"
                + Math.round(editor.width - editor.rightPadding) + "/" + Math.round(notes.width));
            editor.text = "word ".repeat(100);
            console.log("TEST long text: " + Math.round(editor.width) + "/" + editor.lineCount);
            Qt.quit();
        }
    }
}
'''


class NotesEditorTest(ShellHarnessTest):
    CONFIG = {}
    SHELL = HARNESS

    def test_the_editor_wraps_at_the_overlay_width(self):
        values = self.run_harness()
        self.assertEqual(values['load ok'], 'true', values)
        # A run of spaces after a word takes the cursor to the editor's edge, and the editor spans
        # the overlay rather than its placeholder's widest line.
        cursor_x, edge, width = map(int, values['spaces cursor'].split('/'))
        self.assertGreater(edge, width * 0.8, values)
        self.assertGreaterEqual(cursor_x, edge - 5, values)
        # 500 characters of words at the full width take a handful of lines, not dozens.
        editor_width, lines = map(int, values['long text'].split('/'))
        self.assertGreater(editor_width, width * 0.8, values)
        self.assertLess(lines, 12, values)


if __name__ == '__main__':
    unittest.main()
