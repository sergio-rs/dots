#!/usr/bin/env python3
"""The updates card (modules/ii/bar/updates/UpdatesPopup.qml) in isolated, offscreen Quickshell, with PopupFrame
stubbed: a section past six updates shows six and See all, which opens a page listing every update of that section;
its back arrow and Escape (backRequested) come back to the summary, and the card reopens on the summary.
Run with: python3 tests/run.py updates_popup
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.ii.bar.updates
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    UpdatesPopup { id: popup }

    function find(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function all(item, name) {
        const found = item.objectName === name ? [item] : [];
        for (const child of item.children)
            found.push(...harness.all(child, name));
        return found;
    }
    function visibleText(item) {
        if (!item.visible)
            return [];
        const texts = typeof item.text === "string" && item.text.length > 0 ? [item.text] : [];
        for (const child of item.children)
            texts.push(...harness.visibleText(child));
        return texts;
    }
    function shown(step) {
        const summary = harness.find(popup.contentItem, "summary");
        const page = harness.find(popup.contentItem, "page");
        const texts = harness.visibleText(summary);
        const list = harness.find(page, "pageList");
        console.log("TEST " + step + ": " + JSON.stringify({
            summary: !summary.visible ? null : {
                pacman: texts.filter(text => text.startsWith("pkg")),
                aur: texts.filter(text => text.startsWith("aur")),
                seeAll: texts.filter(text => text.startsWith("See all"))
            },
            page: !page.visible ? null : {
                heading: harness.find(page, "pageHeading").label,
                updates: Array.from({ length: list.count }, (_, i) => list.model.values[i].name)
            }
        }));
    }

    // A page slides in and out, so each step reads the card once the slide would have ended
    StepTimer {
        property int step: 0
        interval: 500
        running: Config.ready && ForkConfig.ready
        onFired: {
            const seeAll = (at) => harness.all(popup.contentItem, "seeAll")[at].tapped();
            const updates = (prefix, count) => Array.from({ length: count }, (_, i) =>
                ({ name: prefix + String(i + 1).padStart(2, "0"), oldVer: "1-1", newVer: "2-1" }));
            if (step === 0) {
                SystemUpdates.pacman.succeed(updates("pkg", 10));
                SystemUpdates.aur.succeed(updates("aur", 8));
            } else if (step === 1) {
                harness.shown("summary");
                seeAll(0);
            } else if (step === 2) {
                harness.shown("pacman page");
                popup.backRequested();
            } else if (step === 3) {
                harness.shown("back");
                console.log("TEST back ready: " + popup.canGoBack);
                seeAll(1);
            } else if (step === 4) {
                harness.shown("aur page");
                popup.active = false;
                popup.active = true;
                harness.shown("reopened");
                console.log("TEST load ok: true");
                Qt.quit();
            }
            step++;
        }
    }
}
'''

PACKAGES = [f'pkg{i:02}' for i in range(1, 11)]
AUR = [f'aur{i:02}' for i in range(1, 9)]
SUMMARY = {'summary': {'pacman': PACKAGES[:6], 'aur': AUR[:6], 'seeAll': ['See all 10', 'See all 8']}, 'page': None}


class UpdatesPopupTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('SystemUpdates.qml',)

    def run_once(self):
        self.stub_bar_popups()
        with mock.patch.dict(os.environ, {'QS_FIXTURE': 'demo'}):  # checkupdates and yay aren't run
            values = self.run_harness()
        self.back_ready = values['back ready']
        self.steps = {step: json.loads(value) for step, value in values.items()
                      if step in ('summary', 'pacman page', 'back', 'aur page', 'reopened')}

    def test_see_all_opens_a_page_of_the_section_and_back_returns(self):
        steps = self.steps
        self.assertEqual(steps['summary'], SUMMARY)
        self.assertEqual(steps['pacman page'], {'summary': None,
                                                'page': {'heading': 'Official repos · pacman', 'updates': PACKAGES}})
        self.assertEqual(steps['back'], SUMMARY)
        # Back on the summary, Escape closes the card again.
        self.assertEqual(self.back_ready, 'false')
        self.assertEqual(steps['aur page'], {'summary': None, 'page': {'heading': 'AUR · yay', 'updates': AUR}})
        # Left on a page, the card reopens on the summary.
        self.assertEqual(steps['reopened'], SUMMARY)


if __name__ == '__main__':
    unittest.main()
