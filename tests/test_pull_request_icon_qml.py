#!/usr/bin/env python3
"""Load the shared pull request icon in isolated, offscreen Quickshell and read what each state of a
pull request and its checks draws: its checks while it is open or a draft, else its own mark.

The same isolated setup as the shell's other harnesses (tests/shell_harness.py).
Run with: python3 tests/run.py pull_request_icon
"""
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    PullRequestIcon { id: icon; plainIcon: "home" }

    function drawn(pullState, checkState, mergeState) {
        icon.pullState = pullState;
        icon.checkState = checkState;
        icon.mergeState = mergeState ?? "";
        const colors = [[Appearance.colors.colError, "error"], [Appearance.m3colors.m3success, "success"],
                        [Appearance.m3colors.m3pending, "pending"], [Appearance.colors.colTertiary, "tertiary"],
                        [Appearance.colors.colSubtext, "subtext"]];
        const color = colors.find(pair => Qt.colorEqual(pair[0], icon.color))?.[1] ?? "?";
        return [icon.mark || icon.icon || "none", icon.fill, color].join(" ");
    }

    Timer {
        interval: 500
        running: true
        repeat: false
        onTriggered: {
            console.log("TEST load ok: true");
            for (const pull of ["open", "draft", "merged", "closed", ""]) {
                for (const check of ["failed", "pending", "passed", ""])
                    console.log(`TEST ${pull || "none"} ${check || "unchecked"}: ` + harnessRoot.drawn(pull, check));
            }
            for (const merge of ["ready", "blocked"]) {
                for (const [pull, check] of [["open", "passed"], ["draft", "passed"], ["open", "failed"], ["open", "pending"],
                                             ["open", ""], ["merged", "passed"]])
                    console.log(`TEST ${merge} ${pull} ${check || "unchecked"}: ` + harnessRoot.drawn(pull, check, merge));
            }
            // Which glyph goes with what GitHub says of a pull request, in its row and on its page
            const says = [{isDraft: true, checkStatus: "FAILURE"}, {reviewDecision: "CHANGES_REQUESTED", checkStatus: "SUCCESS"},
                          {reviewDecision: "APPROVED", checkStatus: "FAILURE"}, {reviewDecision: "APPROVED", checkStatus: "PENDING"},
                          {checkStatus: "PENDING"}, {checkStatus: "ERROR"}, {checkStatus: "SUCCESS"}, {}];
            console.log("TEST popup: " + says.map(pr => Github.verdictIcon(pr) + "/" + Github.checkState(pr)).join(" "));
            Qt.quit();
        }
    }
}
'''


class PullRequestIconTest(ShellHarnessTest):
    CONFIG = {}
    SHELL = HARNESS

    def test_it_draws_the_checks_then_the_pull_request(self):
        values = self.run_harness()
        # Open or a draft, its checks are the icon, in a colour, only failing filled; running draws
        # no glyph, as the ring takes its place.
        for pull in ('open', 'draft'):
            self.assertEqual(values[f'{pull} failed'], 'cancel 1 error')
            self.assertEqual(values[f'{pull} passed'], 'check 0 success')
            self.assertEqual(values[f'{pull} pending'], 'none 0 subtext')
        # Passed is green only where it can merge: ready, a double check; held back, grey.  With
        # nothing to say either way (no `mergeState`), the check above stays green.
        for pull in ('open', 'draft'):
            self.assertEqual(values[f'ready {pull} passed'], 'done_all 0 success')
            self.assertEqual(values[f'blocked {pull} passed'], 'check 0 subtext')
        # It changes nothing else: failing, running, no checks and merged draw as they did.
        for merge in ('ready', 'blocked'):
            self.assertEqual(values[f'{merge} open failed'], 'cancel 1 error')
            self.assertEqual(values[f'{merge} open pending'], 'none 0 subtext')
            self.assertEqual(values[f'{merge} open unchecked'], 'git-pull-request-symbolic 0 tertiary')
            self.assertEqual(values[f'{merge} merged passed'], 'git-merge-symbolic 0 success')
        # With no checks, its own mark.
        self.assertEqual(values['open unchecked'], 'git-pull-request-symbolic 0 tertiary')
        self.assertEqual(values['draft unchecked'], 'git-pull-request-draft-symbolic 0 subtext')
        # Merged or closed, whatever its checks said.
        for check in ('failed', 'pending', 'passed', 'unchecked'):
            self.assertEqual(values[f'merged {check}'], 'git-merge-symbolic 0 success')
            self.assertEqual(values[f'closed {check}'], 'git-pull-request-closed-symbolic 0 subtext')
        # No pull request: what the row shows without one.
        self.assertEqual(values['none failed'], 'home 0 subtext')
        self.assertEqual(values['none unchecked'], 'home 0 subtext')
        # What GitHub says of one, in its row's order: a draft says only that; changes asked, then failing checks, then
        # approved, then running or passed checks.
        self.assertEqual(values['popup'], '/ rule/passed /failed verified/pending /pending /failed /passed /')


if __name__ == '__main__':
    unittest.main()
