#!/usr/bin/env python3
"""The texts that were cut short on an ordinary day, whole at their cards' own width, in isolated, offscreen Quickshell
(tests/shell_harness.py): the Capture card's longest choice, and the
title of a due task in Today, whose Undo row then stands as tall as its two lines.
Run with: python3 tests/run.py card_texts_fit
"""
import json
import shutil
import unittest

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 1600
        implicitHeight: 800
        CapturePopup { id: capture; hoverTarget: null }
        ClockWidgetPopup { id: today; hoverTarget: null }
    }
    function walk(item, found) {
        if (!item.visible)
            return found;
        if (typeof item.text === "string" && item.lineCount !== undefined && item.iconSize === undefined && item.text.length > 0)
            found.push(item);
        for (const child of item.children)
            harness.walk(child, found);
        return found;
    }
    function row(label) { // The row a text is in
        let item = harness.walk(today.contentItem, []).find(text => text.text === label);
        while (item && item.labelLines === undefined)
            item = item.parent;
        return item;
    }
    function dayIn(item) {
        return item.objectName === "day" ? item : Array.from(item.children).map(harness.dayIn).find(found => found) ?? null;
    }
    function texts(card) {
        const found = harness.walk(card.contentItem, []);
        return { said: found.map(text => text.text), cut: found.filter(text => text.truncated).map(text => text.text), width: card.contentItem.width };
    }
    property int step: 0
    StepTimer {
        interval: 300
        running: Config.ready && ForkConfig.ready
        onFired: {
            const title = "Book the yearly bike service";
            if (harness.step === 0) {
                Vikunja.list = [{ id: 1, content: title, description: "", projectId: 1, dueAt: Date.now() - 60000, createdAt: 0, nextReminderAt: null,
                    repeatAfter: 0, repeatMonthly: false, done: false, status: "todo", images: [] }];
            } else if (harness.step === 1) {
                for (const [name, card] of [["capture", capture], ["today", today]])
                    console.log("TEST " + name + ": " + JSON.stringify(harness.texts(card)));
                harness.height = harness.row(title).height;
                const day = harness.dayIn(today.contentItem);
                day.markDone(day.entries[0], harness.height);
            } else {
                console.log("TEST ticked: " + JSON.stringify(harness.texts(today)));
                console.log("TEST heights: " + JSON.stringify([harness.height, harness.row("Done: " + title).height]));
                console.log("TEST load ok: true");
                Qt.quit();
            }
            harness.step++;
        }
    }
    property real height: 0
}
'''


class CardTextsFitTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'bar': {'weather': {'enable': False, 'enableGPS': False}}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        self.stub_bar_popups()
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_the_longest_way_to_capture_is_whole(self):
        self.assertIn('Screenshot the whole screen', self.values['capture']['said'])
        self.assertEqual(self.values['capture']['cut'], [])

    def test_a_due_tasks_title_takes_a_second_line_and_its_undo_row_the_same_height(self):
        self.assertIn('Book the yearly bike service', self.values['today']['said'])
        self.assertEqual(self.values['today']['cut'], [])
        self.assertEqual(self.values['ticked']['cut'], [])
        task, undo = self.values['heights']
        self.assertGreater(task, 48)
        self.assertEqual(undo, task)


if __name__ == '__main__':
    unittest.main()
