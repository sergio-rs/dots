#!/usr/bin/env python3
"""A note that comes and goes above other content (ArrivingNote), in isolated, offscreen Quickshell
(tests/shell_harness.py): one there from the start shows at once, one that arrives opens its room little by little,
and one that leaves keeps its words, takes no more clicks, and is then gone. How it looks is
motion, which offscreen can't show: check it in the running shell.
Run with: python3 tests/run.py arriving_note
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
import qs
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({ opening: [], leaving: [] })
    property string phase: ""
    function look() {
        return { shown: note.visible, room: note.room, takes: words.enabled, text: words.text };
    }
    FloatingWindow {
        implicitWidth: 200
        implicitHeight: 300
        ColumnLayout {
            spacing: 0
            ArrivingNote { id: first; note: "there"; Text { text: String(first.held) } }
            ArrivingNote { id: note; gap: 10; Text { id: words; text: String(note.held) } }
            Rectangle { implicitWidth: 100; implicitHeight: 100 }
        }
        Component.onCompleted: harness.seen.first = [first.visible, first.room, first.held]
    }
    StepTimer {
        interval: 10
        running: harness.phase.length > 0
        onFired: harness.seen[harness.phase].push(harness.look())
    }
    property int at: 0
    readonly property var steps: [
        () => {
            harness.seen.before = harness.look();
            harness.phase = "opening";
            note.note = "Added";
        },
        () => {
            harness.seen.open = harness.look();
            harness.phase = "leaving";
            note.note = null;
        },
        () => {
            harness.phase = "";
            harness.seen.gone = Object.assign(harness.look(), { height: note.implicitHeight });
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        interval: 400
        running: ForkConfig.ready
        onFired: harness.steps[harness.at++]()
    }
}
'''


class ArrivingNoteTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_one_there_from_the_start_shows_at_once(self):
        self.assertEqual(self.seen['first'], [True, 1, 'there'])

    # What is under it eases to its new place: at least one look finds the room part open.
    def test_its_room_opens_little_by_little(self):
        self.assertFalse(self.seen['before']['shown'])
        self.assertTrue(any(0 < look['room'] < 1 for look in self.seen['opening']), self.seen)
        self.assertEqual(self.seen['open'], {'shown': True, 'room': 1, 'takes': True, 'text': 'Added'})

    def test_one_that_leaves_keeps_its_words_but_takes_no_click(self):
        leaving = [look for look in self.seen['leaving'] if look['shown']]
        self.assertTrue(leaving, self.seen)
        self.assertEqual({(look['text'], look['takes']) for look in leaving}, {('Added', False)}, self.seen)

    def test_once_gone_it_takes_no_room(self):
        self.assertEqual([self.seen['gone'][key] for key in ('shown', 'room', 'height')], [False, 0, 0])


if __name__ == '__main__':
    unittest.main()
