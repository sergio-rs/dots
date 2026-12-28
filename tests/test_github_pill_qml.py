#!/usr/bin/env python3
"""The bar's GitHub pill in isolated, offscreen Quickshell (tests/shell_harness.py), on the real PopupFrame: shown only
while pull requests are open, how many (your own open ones and those waiting on your review, each once), its icon always
there with a dot on its corner: red, the count with it, while checks on one of yours fail (not a draft's), an amber ring
while they run. A click opens the left sidebar on its tab, the next closes it, or pins the card when cards open on a click. Nothing is fetched: `gh` is a stand-in that fails.
Run with: python3 tests/run.py github_pill
"""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from shell_harness import ShellHarnessTest, SOURCE
from test_bar_popup_window_qml import offscreen_popup_window

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.github
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 40
        GithubBar { id: githubBar; x: 300 }
    }
    readonly property var card: githubBar.data.find(child => child.made !== undefined).card
    function find(item, name) {
        for (const child of item.children) {
            const found = child.objectName === name ? child : harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    // Whether a pill shows its card open (its PillState's open fill)
    function open(pill) {
        const walk = item => item.pill === pill && item.open !== undefined ? item
            : Array.from(item.children).map(walk).find(found => found) ?? null;
        return walk(pill).open;
    }
    // What the pill shows: whether the bar shows it, its count, its colours, and the dot on the icon's corner
    function pill() {
        const icon = harness.find(githubBar, "github:icon");
        const count = harness.find(githubBar, "github:count");
        const dot = harness.find(githubBar, "github:dot");
        const colour = color => Qt.colorEqual(color, Tokens.color.error) ? "red"
            : Qt.colorEqual(color, Tokens.color.warning) ? "amber" : Qt.colorEqual(color, Tokens.color.onSurfaceVariant) ? "neutral" : String(color);
        return { shown: githubBar.shown, count: count.text, icon: colour(icon.color), text: colour(count.color),
            dot: !dot.visible ? null : dot.color.a > 0 ? colour(dot.color) : colour(dot.border.color) + " ring", width: githubBar.implicitWidth };
    }
    function cardState() {
        return { pinned: harness.card?.pinned ?? false, open: harness.open(githubBar), sidebar: GlobalStates.sidebarLeftOpen, tab: LeftSidebar.tab };
    }
    function pr(number, status, draft) {
        return { number, title: "PR " + number, repo: "user/dots", author: "user", url: "https://example.com/" + number,
            updatedAt: new Date().toISOString(), checkStatus: status, isDraft: draft };
    }

    property int step: 0
    StepTimer {
        interval: 300
        running: Config.ready
        onFired: {
            const step = harness.step++;
            const say = (key, value) => console.log("TEST " + key + ": " + JSON.stringify(value));
            if (step === 0) {
                say("nothing open", harness.pill());
                Github.own.succeed([harness.pr(1, "SUCCESS", false), harness.pr(2, "SUCCESS", false)]);
            } else if (step === 1) {
                say("passing", harness.pill());
                Github.own.succeed([harness.pr(1, "PENDING", false), harness.pr(2, "SUCCESS", false)]);
            } else if (step === 2) {
                say("running", harness.pill());
                Github.own.succeed([harness.pr(1, "PENDING", false), harness.pr(2, "FAILURE", false)]);
                Github.review.succeed([harness.pr(2, "FAILURE", false), harness.pr(3, "SUCCESS", false)]); // One of yours asks for your review too
            } else if (step === 3) {
                say("failing", harness.pill());
                Github.own.succeed([harness.pr(1, "FAILURE", true), harness.pr(2, "ERROR", true)]);
                Github.review.succeed([]);
            } else if (step === 4) {
                say("drafts failing", harness.pill());
                Github.own.succeed(Array.from({ length: 120 }, (_, i) => harness.pr(i, "SUCCESS", false)));
            } else if (step === 5) {
                say("many", harness.pill());
                Github.own.succeed([]);
            } else if (step === 6) {
                say("all merged", harness.pill());
                ForkConfig.options.bar.github.enable = false;
            } else if (step === 7) {
                Github.own.succeed([harness.pr(1, "SUCCESS", false)]); // Set after the switch, which clears them
                Github.review.succeed([harness.pr(3, "SUCCESS", false)]);
            } else if (step === 8) {
                say("turned off", harness.pill());
                ForkConfig.options.bar.github.enable = true; // Its refresh, which fails here, leaves them
            } else if (step === 9) {
                Github.own.succeed([harness.pr(1, "SUCCESS", false)]);
                Github.review.succeed([harness.pr(3, "SUCCESS", false)]);
                githubBar.clicked();
            } else if (step === 10) {
                say("clicked", harness.cardState());
                githubBar.clicked();
            } else if (step === 11) {
                say("clicked again", harness.cardState());
                Config.options.bar.tooltips.clickToShow = true;
                githubBar.clicked();
            } else if (step === 12) {
                say("clicked for its card", harness.cardState());
                githubBar.clicked();
            } else if (step === 13) {
                say("clicked its card away", harness.cardState());
                say("load ok", true);
                Qt.quit();
            }
        }
    }
}
'''


class GithubPillTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'updates': {'enableCheck': False}, 'bar': {'github': {'enable': True}}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        tools = Path(tempfile.mkdtemp(prefix='github-pill-bin-'))
        self.addCleanup(shutil.rmtree, tools)
        for name in ('gh', 'secret-tool'):  # GitHub unreachable, the keyring empty: nothing is asked of anyone
            (tools / name).write_text('#!/bin/sh\nexit 1\n')
            (tools / name).chmod(0o755)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{tools}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        offscreen_popup_window(self.config)
        self.values = {key: json.loads(value) for key, value in self.run_harness().items()}

    def test_hidden_with_no_pull_request_open(self):
        self.assertFalse(self.values['nothing open']['shown'])

    def test_your_open_pull_requests_with_their_checks_passing_are_a_quiet_count(self):
        passing = self.values['passing']
        self.assertEqual({key: passing[key] for key in ('shown', 'count', 'icon', 'text', 'dot')},
                         {'shown': True, 'count': '2', 'icon': 'neutral', 'text': 'neutral', 'dot': None})

    def test_checks_running_are_an_amber_ring_on_the_icon_and_keep_the_pills_width(self):
        running, passing = self.values['running'], self.values['passing']
        self.assertEqual((running['dot'], running['icon'], running['text']), ('amber ring', 'neutral', 'neutral'))
        self.assertEqual(running['width'], passing['width'])

    def test_a_failing_check_is_a_red_dot_and_count_over_one_running(self):
        failing = self.values['failing']
        self.assertEqual((failing['dot'], failing['icon'], failing['text']), ('red', 'neutral', 'red'))

    def test_a_review_waiting_counts_and_your_own_asking_for_it_counts_once(self):
        self.assertEqual(self.values['failing']['count'], '3')

    def test_a_drafts_failing_checks_are_not_red(self):
        drafts = self.values['drafts failing']
        self.assertTrue(drafts['shown'])
        self.assertEqual((drafts['dot'], drafts['icon'], drafts['text']), (None, 'neutral', 'neutral'))

    def test_past_99_it_says_99_plus(self):
        self.assertEqual(self.values['many']['count'], '99+')

    def test_with_all_merged_it_hides_and_keeps_its_last_count_while_it_fades(self):
        merged = self.values['all merged']
        self.assertFalse(merged['shown'])
        self.assertEqual(merged['count'], '99+')

    def test_turned_off_it_never_shows(self):
        self.assertFalse(self.values['turned off']['shown'])

    def test_a_click_opens_the_sidebar_on_github_and_the_next_closes_it(self):
        self.assertEqual(self.values['clicked'], {'pinned': False, 'open': False, 'sidebar': True, 'tab': 'github'})
        self.assertFalse(self.values['clicked again']['sidebar'])

    def test_when_cards_open_on_a_click_it_pins_its_card_and_the_next_closes_it(self):
        pinned, away = self.values['clicked for its card'], self.values['clicked its card away']
        self.assertEqual((pinned['pinned'], pinned['open'], pinned['sidebar']), (True, True, False))
        self.assertEqual((away['pinned'], away['open']), (False, False))


if __name__ == '__main__':
    unittest.main()
