#!/usr/bin/env python3
"""The updates card (modules/ii/bar/updates/UpdatesPopup.qml) in isolated, offscreen Quickshell, with PopupFrame
stubbed: a section past six updates shows six and See all, which opens a page listing every update of that section;
its back arrow and Escape (backRequested) come back to the summary, and the card reopens on the summary. And what the
card says in each state an update can be in, and what its buttons ask of the service, on FixtureUpdates' packages.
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


STATES = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.updates
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow { // An Item's visible reads false with no window over it
        implicitWidth: 400
        implicitHeight: 900
        UpdatesPopup {
            id: popup
            onForceClosed: harness.closed++
        }
    }
    property int closed: 0

    function each(item, visit) {
        if (!item.visible)
            return;
        visit(item);
        for (const child of item.children)
            harness.each(child, visit);
    }
    function find(name) {
        let found = null;
        harness.each(popup.contentItem, item => found = found ?? (item.objectName === name ? item : null));
        return found;
    }
    function words(name) {
        const row = harness.find(name);
        return row ? [row.label, row.subtitle, row.value] : null;
    }
    function tell(key) {
        const texts = [], packages = [], notes = [];
        harness.each(popup.contentItem, item => {
            if (item.objectName === "update" || item.objectName === "settingsFile")
                packages.push([item.icon, item.label, item.value || item.subtitle]);
            else if (item.key !== undefined && item.source !== undefined && item.seeAll !== undefined)
                notes.push(item.key + ": " + item.note);
            else if (typeof item.text === "string" && item.text)
                texts.push(item.text);
        });
        const offers = ["updates:again", "updates:log", "updates:dismiss", "updates:session", "updates:apply", "updates:check"].filter(name => harness.find(name));
        console.log("TEST " + key + ": " + JSON.stringify({ texts, packages, notes, offers, step: harness.words("updates:step"),
            outcome: harness.words("updates:outcome"), restart: harness.words("updates:restart"), settings: harness.words("updates:settings"),
            check: harness.words("updates:check") }));
    }
    readonly property var steps: FixtureUpdates.states.map(state => [() => FixtureUpdates.show(state), () => harness.tell(state)]).concat([
        [() => FixtureUpdates.show("settings"), () => harness.find("updates:settings").tapped()],
        [() => {}, () => { harness.tell("settings page"); popup.backRequested(); }],
        [() => FixtureUpdates.show("failed"), () => {
            harness.find("updates:again").clicked();
            harness.find("updates:log").clicked();
            const card = harness.closed;
            harness.find("updates:dismiss").clicked();
            console.log("TEST failed asks: " + JSON.stringify([SystemUpdates.asked, card, SystemUpdates.outcome]));
            SystemUpdates.asked = [];
        }],
        [() => FixtureUpdates.show("restart"), () => {
            const before = GlobalStates.sessionOpen;
            harness.find("updates:session").clicked();
            console.log("TEST restart opens the session screen: " + JSON.stringify([before, GlobalStates.sessionOpen]));
        }],
        [() => {}, () => harness.find("updates:outcome").tapped()],
        [() => {}, () => { harness.tell("done page"); popup.backRequested(); }],
        [() => {}, () => {
            const before = SystemUpdates.outcome.seen;
            popup.active = false;
            console.log("TEST seen once its card closes: " + JSON.stringify([before, SystemUpdates.outcome.seen]));
            SystemUpdates.asked = [];
            popup.active = true;
            console.log("TEST opening asks: " + JSON.stringify(SystemUpdates.asked));
            SystemUpdates.asked = [];
        }],
        [() => FixtureUpdates.show("unchecked"), () => {
            harness.each(popup.contentItem, item => { if (item.label === "Try again") item.clicked(); });
            harness.find("updates:check").tapped();
            console.log("TEST unchecked asks: " + JSON.stringify(SystemUpdates.asked));
        }]
    ])

    StepTimer {
        property int step: 0
        interval: 350 // Past a page's own move
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (step > 0)
                harness.steps[step - 1][1]();
            if (step === harness.steps.length) {
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            harness.steps[step][0]();
            step++;
        }
    }
}
'''


class UpdatesCardStatesTest(ShellHarnessTest):
    SHELL = STATES
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('SystemUpdates.qml',)

    def run_once(self):
        self.stub_bar_popups()
        frame = self.config / 'modules/ii/bar/PopupFrame.qml'
        frame.write_text(frame.read_text().replace('function forceClose(now) {}', 'signal forceClosed()\n    function forceClose(now) { root.forceClosed(); }'))
        service = self.config / 'services/SystemUpdates.qml'
        text = service.read_text()
        for name in ('applyUpdates', 'openLog', 'readSystem', 'refresh', 'refreshPacman', 'refreshAur'):  # Only counted
            head = f'    function {name}() {{\n'
            self.assertEqual(text.count(head), 1, name)
            text = text.replace(head, f'{head}        root.asked = root.asked.concat("{name}");\n        return;\n')
        service.write_text(text.replace('    property var run: null\n', '    property var run: null\n    property var asked: []\n'))
        with mock.patch.dict(os.environ, {'QS_FIXTURE': 'demo'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items()}

    def marks(self, state):
        return {label: icon for icon, label, _ in self.values[state]['packages']}

    def test_updates_waiting_say_the_version_now_and_the_next_and_when_each_source_was_checked(self):
        card = self.values['waiting']
        self.assertIn(['package_2', 'harbor-sync', '2.4.1-1 → 2.5.0-1'], card['packages'])
        self.assertEqual([note.split(' ')[1] for note in card['notes']], ['Checked', 'Checked'])
        self.assertEqual(card['offers'], ['updates:apply', 'updates:check'])
        self.assertEqual((card['step'], card['outcome'], card['restart'], card['settings']), (None, None, None, None))

    def test_a_check_keeps_the_list_and_the_first_one_has_none(self):
        self.assertEqual(self.values['checking']['check'][0], 'Checking…')
        self.assertEqual(self.values['checking']['packages'], self.values['waiting']['packages'])
        first = self.values['first']
        self.assertEqual((first['packages'], first['offers'], first['texts'].count('Checking…')), ([], [], 2))

    def test_it_says_it_waits_for_the_password_first_and_midway(self):
        for state, done in (('asking', 0), ('askingAgain', 8)):
            with self.subTest(state):
                self.assertEqual(self.values[state]['step'][0], 'Waiting for your password')
                self.assertEqual(self.values[state]['notes'], [f'pacman: {done} of 8', 'aur: 0 of 2'])

    def test_while_they_are_applied_each_says_where_it_is_and_none_moves(self):
        card = self.values['applying']
        self.assertEqual((card['step'][0], card['step'][2]), ('Installing lumen-editor', '4 of 8'))
        self.assertEqual(self.marks('applying'), {'linux': 'check_circle', 'mesa': 'check_circle', 'harbor-sync': 'check_circle', 'lumen-editor': 'arrow_circle_right',
                                                  'orbit-terminal': 'circle', 'paperlane': 'circle', 'glassbird-bin': 'circle', 'nightjar': 'circle'})
        self.assertEqual(card['notes'], ['pacman: 3 of 8', 'aur: 0 of 2'])
        self.assertEqual(card['offers'], [])
        self.assertEqual([row[1] for row in card['packages']], [row[1] for row in self.values['waiting']['packages']])

    def test_past_its_time_it_says_so_and_goes_on(self):
        self.assertEqual(self.values['applying']['step'][1], "Don't turn the PC off")
        self.assertEqual(self.values['overdue']['step'], ['Installing lumen-editor', "It's taking longer than usual. Don't turn the PC off", '4 of 8'])

    def test_one_that_did_not_end_well_says_why_and_offers_the_next_step(self):
        for state, title, text, offers in (
                ('failed', 'Update failed', "nightjar couldn't be built. Updated before that: 9 of 10.", ['updates:again', 'updates:log', 'updates:dismiss', 'updates:check']),
                ('cancelled', 'Update cancelled', "The password wasn't given. Nothing was updated.", ['updates:again', 'updates:dismiss', 'updates:check']),
                ('stopped', 'Update timed out', 'It took more than 45 minutes. Updated before that: 8 of 10.', ['updates:again', 'updates:log', 'updates:dismiss', 'updates:check']),
                ('unknown', 'The update was cut off', "The shell or the PC stopped midway, so how it ended isn't known. Updated before that: 5 of 10.",
                 ['updates:again', 'updates:log', 'updates:dismiss', 'updates:check'])):
            with self.subTest(state):
                self.assertEqual((self.values[state]['outcome'][:2], self.values[state]['offers']), ([title, text], offers))

    def test_its_buttons_ask_for_what_they_say(self):
        asked, closed, outcome = self.values['failed asks']
        self.assertEqual((asked[-2:], closed, outcome), (['applyUpdates', 'openLog'], 1, None))

    def test_one_that_ended_well_says_what_and_when_and_opens_the_list(self):
        self.assertEqual(self.values['done']['outcome'][:2], ['10 packages updated', 'linux, mesa and 8 more'])
        self.assertRegex(self.values['done']['outcome'][2], r'\d')
        self.assertIsNone(self.values['done']['restart'])
        page = [row[1] for row in self.values['done page']['packages']]
        self.assertEqual((len(page), page[:2], 'nightjar' in page), (10, ['linux', 'mesa'], True))
        self.assertEqual(self.values['seen once its card closes'], [False, True])

    def test_a_restart_says_why_and_only_opens_the_session_screen(self):
        self.assertEqual(self.values['restart']['restart'][:2], ['Restart needed', 'Kernel 6.11.8-arch1-1 was replaced. Devices you plug in may not work until you restart.'])
        self.assertEqual(self.values['restart opens the session screen'], [False, True])

    def test_settings_files_are_one_row_that_opens_their_paths(self):
        self.assertEqual(self.values['settings']['settings'][0], '3 settings files to review')
        self.assertEqual([row[1:] for row in self.values['settings page']['packages']][:2], [['pacman.conf', '/etc/pacman.conf.pacnew'], ['mirrorlist', '/etc/pacman.d/mirrorlist.pacnew']])

    def test_each_source_fails_apart_with_its_own_try_again(self):
        card = self.values['unchecked']
        self.assertIn("Couldn't check the official repos.", card['texts'])
        self.assertNotIn("Couldn't check the AUR.", card['texts'])
        self.assertEqual([row[1] for row in card['packages']], ['glassbird-bin', 'nightjar'])
        self.assertEqual(self.values['unchecked asks'], ['refreshPacman', 'refresh'])

    def test_opening_it_reads_the_system_again(self):
        self.assertEqual(self.values['opening asks'], ['readSystem'])


if __name__ == '__main__':
    unittest.main()
