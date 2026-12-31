import json
import os
from pathlib import Path
import tempfile
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.modules.ii.bar.github
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harness

    GithubPopup { id: popup }

    function pr(number, title, checkStatus, isDraft = false) {
        return {number, title, checkStatus, isDraft, author: "octocat", repo: "octocat/example",
            url: `https://github.com/octocat/example/pull/${number}`, updatedAt: new Date().toISOString()};
    }

    function named(item, name, result = []) {
        if (item.objectName === name)
            result.push(item);
        for (const child of item.children)
            harness.named(child, name, result);
        return result;
    }
    function visibleText(item, result = [], positions = false) {
        if (!item.visible)
            return result;
        if (typeof item.text === "string" && item.text.length > 0)
            result.push(positions ? [item.text, item.mapToItem(popup.contentItem, 0, 0).x] : item.text);
        for (const child of item.children)
            harness.visibleText(child, result, positions);
        return result;
    }

    StepTimer {
        interval: 100
        running: Config.ready
        property int stage: 0
        onFired: {
            const current = stage++;
            if (current === 0) {
                const review = harness.pr(1, "Review this", "FAILURE");
                const hiddenReview = harness.pr(20, "Failing PR past the review limit", "FAILURE");
                Github.account.succeed({login: "octocat", name: "", avatarUrl: "", profileUrl: "https://github.com/octocat",
                    orgs: [{login: "example", url: "https://github.com/example", avatarUrl: ""}]});
                const routine = harness.pr(6, "Routine review", "SUCCESS");
                Github.review.succeed([review, routine, ...Array.from({length: 6}, (_, i) => harness.pr(i + 10, "Another review", "SUCCESS")), hiddenReview]);
                Github.own.succeed([harness.pr(2, "Ready to merge", "SUCCESS"), review,
                    harness.pr(3, "Fix the failed check", "FAILURE"), harness.pr(4, "Fix the check error", "ERROR"),
                    harness.pr(5, "Still a draft", "FAILURE", true), hiddenReview]);
                Github.minutes.succeed(694);
            } else if (current === 1) {
                console.log("TEST signed in: " + JSON.stringify(harness.visibleText(popup.contentItem)));
                const buttons = [];
                const rowInsets = [];
                const find = item => {
                    if (!item.visible)
                        return;
                    if (item.objectName === "githubPr:1") {
                        const content = item.children.find(child => child.spacing !== undefined && child.shrinksOnPress === undefined);
                        rowInsets.push(item.implicitHeight - content.implicitHeight);
                        const web = item.trailing.find(child => child.symbol === "open_in_new");
                        buttons.push([web.implicitWidth, web.implicitHeight]);
                    }
                    for (const child of item.children)
                        find(child);
                };
                find(popup.contentItem);
                console.log("TEST control sizes: " + JSON.stringify(buttons));
                console.log("TEST PR vertical padding: " + JSON.stringify(rowInsets));
                Github.review.clear();
                Github.review.fail("unreachable", "GitHub answered only in part");
                Github.minutes.clear();
                Github.minutes.fail("not_configured", Github.minutesScopeText);
            } else if (current === 2) {
                console.log("TEST partial: " + JSON.stringify(harness.visibleText(popup.contentItem)));
                Github.account.clear();
                Github.account.fail("unreachable", "Run gh auth login");
                Github.review.succeed([]);
                Github.own.succeed([]);
                Github.minutes.clear();
            } else if (current === 3) {
                console.log("TEST setup: " + JSON.stringify(harness.visibleText(popup.contentItem)));
                Github.account.succeed({login: "octocat"});
                const reviewedOwn = harness.pr(40, "Own PR already in reviews", "SUCCESS");
                Github.review.succeed([reviewedOwn]);
                Github.own.succeed([...Array.from({length: 8}, (_, i) => harness.pr(i + 50, "Failing PR " + i, "FAILURE")), reviewedOwn]);
            } else if (current === 4) {
                console.log("TEST full failures: " + JSON.stringify(harness.visibleText(popup.contentItem)));
                Github.own.succeed([...Github.ownPrs, harness.pr(58, "Ninth failing PR", "FAILURE")]);
            } else if (current === 5) {
                const icons = [];
                const find = item => {
                    if (!item.visible)
                        return;
                    if (item.pullState !== undefined)
                        icons.push([item.size, item.mapToItem(popup.contentItem, 0, 0).x + item.width]);
                    for (const child of item.children)
                        find(child);
                };
                find(popup.contentItem);
                console.log("TEST pr icons: " + JSON.stringify(icons));
            } else if (current === 6) {
                console.log("TEST overflow positions: " + JSON.stringify(harness.visibleText(popup.contentItem, [], true)));
                harness.named(popup.contentItem, "seeAll").filter(row => row.visible)[0].tapped();
            } else if (current === 7) {
                const list = harness.named(popup.contentItem, "pageList")[0];
                console.log("TEST see all page: " + JSON.stringify({open: popup.canGoBack, heading: harness.named(popup.contentItem, "pageHeading")[0].label,
                    rows: list.model.values.map(pr => pr.title)}));
                popup.backRequested();
            } else if (current === 8) {
                console.log("TEST back on the summary: " + JSON.stringify(!popup.canGoBack && harness.visibleText(popup.contentItem).includes("See all 9")));
            } else {
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class GithubPopupTest(ShellHarnessTest):
    SHELL = HARNESS

    def setUp(self):
        super().setUp()
        self.stub_bar_popups()

    def test_failing_checks_come_before_reviews_other_prs_and_billing(self):
        values = self.run_harness()
        text = json.loads(values['signed in'])
        ordered = ['Failing checks in your repositories', 'Review this', 'Fix the failed check',
                   'Fix the check error', 'Failing PR past the review limit', 'Pull requests to review', 'Routine review',
                   'Pull requests in your repositories',
                   'Ready to merge', 'Still a draft', 'Actions minutes this month', 'Open GitHub billing']
        self.assertEqual([entry for entry in text if entry in ordered], ordered)
        self.assertTrue(any(entry.startswith('694 / ') for entry in text), text)
        self.assertTrue(any(entry.startswith('Profile') for entry in text), text)
        self.assertTrue(any(entry.startswith('Repositories') for entry in text), text)
        self.assertIn('example', text, 'an organisation is a row with its name')
        self.assertEqual(json.loads(values['control sizes']), [[28, 28]])
        self.assertEqual(json.loads(values['PR vertical padding']), [24])  # groupRowVerticalPadding above and below its text

        partial = json.loads(values['partial'])
        self.assertIn('GitHub answered only in part', partial)
        self.assertNotIn('No pull requests to review.', partial)
        self.assertIn('Fix the failed check', partial)
        self.assertIn('Open GitHub billing', partial)
        self.assertIn('To see them here, run gh auth refresh -h github.com -s user', partial)

        setup = json.loads(values['setup'])
        self.assertIn('Run gh auth login', setup)
        self.assertFalse(any(entry.startswith('Profile') for entry in setup), setup)

        full = json.loads(values['full failures'])
        self.assertEqual([entry for entry in full if entry.startswith('Failing PR ')],
                         [f'Failing PR {i}' for i in range(8)])
        self.assertFalse(any(entry.startswith('See all') for entry in full), full)
        icons = json.loads(values['pr icons'])
        self.assertGreater(len(icons), 0)
        self.assertEqual({size for size, _ in icons}, {19})  # end-4's settings icon size, as the other rows
        positions = dict(json.loads(values['overflow positions']))
        self.assertTrue(all(abs(positions['Failing PR 0'] - (right + 12)) < 1 for _, right in icons[:1]), (icons, positions))
        # A ninth opens every one on a page of the card, its label on the titles' column
        self.assertEqual(positions['See all 9'], positions['Failing PR 0'])
        # It opens a page of the section in the card, every failing one listed, and back comes to the summary
        page = json.loads(values['see all page'])
        self.assertEqual(page['open'], True)
        self.assertEqual(page['heading'], 'Failing checks in your repositories')
        self.assertEqual(sorted(page['rows']), sorted([f'Failing PR {i}' for i in range(8)] + ['Ninth failing PR']))
        self.assertEqual(values['back on the summary'], 'true')


ACTIONS_HARNESS = """//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.modules.common
import qs.modules.ii.bar.github
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harness

    GithubPopup { id: popup }

    function pr(number, checkStatus, mergeable, mergeState, isDraft = false) {
        return {number, title: "PR " + number, checkStatus, isDraft, mergeable, mergeState, headOid: "sha" + number,
            reviewDecision: "APPROVED", author: "octocat", repo: "octocat/example",
            url: `https://github.com/octocat/example/pull/${number}`, updatedAt: new Date().toISOString()};
    }
    function find(item, test) {
        if (test(item))
            return item;
        for (const child of item.children) {
            const found = harness.find(child, test);
            if (found)
                return found;
        }
        return null;
    }
    function row(number) {
        return harness.find(popup.contentItem, item => item.objectName === "githubPr:" + number);
    }
    function shown(number, name) {
        const found = harness.find(harness.row(number), item => item.objectName === name);
        return !!found && found.visible;
    }
    readonly property var menu: harness.find(popup.contentItem, item => item.objectName === "itemMenu")
    // The menu a right click on the row opens: its entries' words, closed again.
    function menuOf(number) {
        harness.row(number).menuRequested();
        const texts = harness.menu.shown ? harness.menu.entries.filter(entry => !entry.separator).map(entry => entry.text) : null;
        harness.menu.close();
        return texts;
    }
    // The buttons under a row, by what they say, and a press on one
    function buttons(number) {
        const found = [];
        const walk = item => {
            if (!item.visible)
                return;
            if (item.objectName.startsWith("githubAction:") || ["githubConfirm", "githubCancel"].includes(item.objectName))
                found.push(item.enabled ? item.label : `(${item.label})`); // A disabled one in brackets
            for (const child of item.children)
                walk(child);
        };
        walk(harness.row(number));
        return found;
    }
    function press(number, name) {
        harness.find(harness.row(number), item => item.objectName === name && item.visible).clicked();
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function outcome(number, repo = "octocat/example") {
        return Github.outcomes[`https://github.com/${repo}/pull/${number}`]?.state ?? "";
    }
    // Someone else's pull request that asks for their review
    function asked(number, reviewDecision, isDraft = false) {
        return Object.assign(harness.pr(number, "SUCCESS", "MERGEABLE", "BLOCKED", isDraft), {author: "mona", repo: "mona/dotfiles",
            reviewDecision, url: `https://github.com/mona/dotfiles/pull/${number}`});
    }

    property int step: 0
    readonly property var steps: [
        [() => Config.ready, () => {
            Github.account.succeed({login: "octocat"});
            Github.own.succeed([harness.pr(2, "SUCCESS", "MERGEABLE", "CLEAN"),
                Object.assign(harness.pr(3, "FAILURE", "MERGEABLE", "UNSTABLE"), {failedChecks: ["lint", "tests (arch)"]}),
                harness.pr(5, "SUCCESS", "MERGEABLE", "DRAFT", true), Object.assign(harness.pr(6, "FAILURE", "MERGEABLE", "DRAFT", true), {author: "mona"}), // A collaborator's draft
                harness.pr(7, "SUCCESS", "CONFLICTING", "DIRTY"), harness.pr(8, "PENDING", "MERGEABLE", "UNSTABLE"),
                harness.pr(9, "SUCCESS", "MERGEABLE", "BLOCKED"), harness.pr(99, "SUCCESS", "MERGEABLE", "CLEAN")]);
            // Asked to review: their own (10, 11), and someone else's waiting (13), already approved (14) and a draft (15)
            Github.review.succeed([harness.pr(10, "SUCCESS", "MERGEABLE", "CLEAN"), Object.assign(harness.pr(11, "FAILURE", "MERGEABLE", "UNSTABLE"), {failedChecks: ["lint", "tests", "gitleaks"]}),
                harness.asked(13, "REVIEW_REQUIRED"), harness.asked(14, "APPROVED"), harness.asked(15, "REVIEW_REQUIRED", true)]);
        }],
        [() => !!harness.row(99) && !!harness.row(15), () => {
            const numbers = [2, 3, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15];
            harness.say("offers", numbers.map(number => [number, harness.menuOf(number)]));
            harness.say("buttons", numbers.map(number => [number, harness.buttons(number)]));
            harness.say("failed checks", [harness.row(3).subtitle, harness.row(11).subtitle]);
            harness.press(2, "githubAction:merge");
            const asked = [harness.row(2).label, harness.buttons(2), Github.acting];
            harness.press(2, "githubCancel");
            harness.say("asked then cancelled", [asked, [harness.row(2).label, harness.buttons(2), Github.acting]]);
            harness.press(2, "githubAction:merge");
            harness.press(2, "githubConfirm");
            harness.say("while merging", [harness.shown(2, "githubPrActing"), harness.buttons(2), harness.buttons(3), harness.menuOf(3)]);
        }],
        [() => harness.outcome(2) === "done", () => {
            harness.say("merged", [harness.row(2).subtitle, harness.shown(2, "githubPrActing"), harness.menuOf(2), harness.buttons(2)]);
            harness.press(3, "githubAction:rerun");
        }],
        [() => harness.outcome(3) === "done", () => {
            harness.say("rerun", harness.row(3).subtitle);
            harness.press(5, "githubAction:ready");
        }],
        [() => harness.outcome(5) === "done", () => {
            harness.say("ready", harness.row(5).subtitle);
            harness.press(13, "githubAction:approve");
            harness.say("approve asked", [harness.row(13).label, harness.buttons(13)]);
            harness.press(13, "githubConfirm");
        }],
        [() => harness.outcome(13, "mona/dotfiles") === "done", () => {
            harness.say("approved", harness.row(13).subtitle);
            harness.press(99, "githubAction:merge");
            harness.press(99, "githubConfirm");
        }],
        [() => harness.outcome(99) === "failed", () => {
            harness.say("refused", harness.row(99).subtitle);
            popup.active = false;
            popup.active = true;
            Github.own.succeed([harness.pr(3, "FAILURE", "MERGEABLE", "UNSTABLE")]);
        }],
        [() => !!harness.row(3) && !harness.row(99), () => {
            harness.say("reopened", [harness.row(3).subtitle.startsWith("octocat/example#3"), harness.menuOf(3), harness.buttons(3)]);
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
    StepTimer {
        interval: 100
        running: harness.step < harness.steps.length // Qt.quit() is not at once: a tick past the last step would find none
        onFired: {
            const [until, then] = harness.steps[harness.step];
            if (until()) {
                harness.step++;
                then();
            }
        }
    }
}
"""

# Logs each call's arguments, one JSON list a line. A merge of #99 is refused as GitHub refuses one, and #2's takes a
# second, so the row can be seen while it runs; sha3's commit has two failed runs.
FAKE_GH = """#!/usr/bin/env python3
import json, sys, time
args = sys.argv[1:]
with open(%r, 'a') as log:
    log.write(json.dumps(args) + '\\n')
if args[:2] == ['pr', 'merge'] and args[2] == '99':
    sys.stderr.write('X Pull request octocat/example#99 is not mergeable: the base branch policy prohibits the merge.\\n'
                     'To have the pull request merged after all the requirements have been met, add the --auto flag.\\n')
    sys.exit(1)
if args[:2] == ['pr', 'merge']:
    time.sleep(1)
if args[:2] == ['run', 'list'] and 'sha3' in args:
    print('11')
    print('12')
"""


class GithubRowActionsTest(ShellHarnessTest):
    SHELL = ACTIONS_HARNESS

    def run_once(self):
        tools = Path(tempfile.mkdtemp(prefix='github-actions-bin-'))
        self.gh_log = tools / 'gh.log'
        (tools / 'gh').write_text(FAKE_GH % str(self.gh_log))
        (tools / 'gh').chmod(0o755)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{tools}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.stub_bar_popups()
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.calls = [json.loads(line) for line in self.gh_log.read_text().splitlines()]

    def test_each_action_is_offered_only_where_github_would_take_it(self):
        offers = dict((number, entries) for number, entries in self.values['offers'])
        self.assertEqual(offers[2], ['Open in the sidebar', 'Open on GitHub', 'Merge'])  # Approved, checks passed, GitHub says clean
        self.assertEqual(offers[3], ['Open in the sidebar', 'Open on GitHub', 'Rerun failed'])
        self.assertEqual(offers[5], ['Open in the sidebar', 'Open on GitHub', 'Ready for review'])  # A draft, its checks green
        # A collaborator's draft (failing, so not rerun either), a conflict, checks running, blocked by a rule
        for number in (6, 7, 8, 9):
            self.assertEqual(offers[number], ['Open in the sidebar', 'Open on GitHub'], number)
        # Their own asked of them, clean and green or failing: GitHub refuses approving their own, and nothing else is offered
        for number in (10, 11):
            self.assertEqual(offers[number], ['Open in the sidebar', 'Open on GitHub'], number)
        self.assertEqual(offers[13], ['Open in the sidebar', 'Open on GitHub', 'Approve'])  # Someone else's, waiting on them
        self.assertEqual(offers[14], ['Open in the sidebar', 'Open on GitHub'])  # Already approved
        self.assertEqual(offers[15], ['Open in the sidebar', 'Open on GitHub'])  # A draft isn't for review yet

    def test_the_rows_show_what_they_can_do_as_buttons_under_their_text(self):
        buttons = dict((number, labels) for number, labels in self.values['buttons'])
        offers = dict((number, entries) for number, entries in self.values['offers'])
        for number, labels in buttons.items():  # The menu's actions, in its order
            self.assertEqual(labels, offers[number][2:], number)

    def test_a_failing_row_names_its_failed_checks(self):
        three, eleven = self.values['failed checks']
        self.assertTrue(three.startswith('lint, tests (arch) failed · octocat/example#3'), three)
        self.assertTrue(eleven.startswith('lint and 2 more failed · octocat/example#11'), eleven)

    def test_merge_runs_only_after_its_question_is_answered_and_never_overrides_github(self):
        asked, cancelled = self.values['asked then cancelled']
        # Cancel where Merge was, so a second click of a double click can't merge
        self.assertEqual(asked, ['Merge this pull request?', ['Cancel', 'Merge'], False])
        self.assertEqual(cancelled, ['PR 2', ['Merge'], False])
        merges = [call for call in self.calls if call[:2] == ['pr', 'merge']]
        self.assertEqual(merges[0], ['pr', 'merge', '2', '--repo', 'octocat/example', '--squash', '--delete-branch',
                                     '--match-head-commit', 'sha2'])
        self.assertEqual([call[2] for call in merges], ['2', '99'])  # Cancel ran nothing
        self.assertFalse([call for call in self.calls if '--admin' in call or '--auto' in call])
        acting, own_buttons, other_buttons, other_menu = self.values['while merging']
        self.assertTrue(acting)
        self.assertEqual(own_buttons, [])
        self.assertEqual(other_buttons, ['(Rerun failed)'])  # One action at a time: kept in place, not to be pressed
        self.assertEqual(other_menu, ['Open in the sidebar', 'Open on GitHub'])
        subtitle, still_acting, menu_after, buttons_after = self.values['merged']
        self.assertTrue(subtitle.startswith('Merged · octocat/example#2'), subtitle)
        self.assertFalse(still_acting)
        self.assertEqual(menu_after, ['Open in the sidebar', 'Open on GitHub'])  # Not offered twice before the card closes
        self.assertEqual(buttons_after, [])

    def test_rerun_reruns_the_failed_jobs_of_each_failed_run_on_the_head_commit(self):
        listed = [call for call in self.calls if call[:2] == ['run', 'list']]
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0][listed[0].index('--commit') + 1], 'sha3')
        self.assertEqual([call for call in self.calls if call[:2] == ['run', 'rerun']],
                         [['run', 'rerun', '11', '--repo', 'octocat/example', '--failed'],
                          ['run', 'rerun', '12', '--repo', 'octocat/example', '--failed']])
        self.assertTrue(self.values['rerun'].startswith('CI rerun started · '), self.values['rerun'])

    def test_ready_for_review_marks_the_draft_ready_without_asking(self):
        self.assertIn(['pr', 'ready', '5', '--repo', 'octocat/example'], self.calls)
        self.assertTrue(self.values['ready'].startswith('Marked ready · octocat/example#5'), self.values['ready'])

    def test_approve_asks_then_approves_the_head_the_row_showed(self):
        self.assertEqual(self.values['approve asked'], ['Approve this pull request?', ['Cancel', 'Approve']])
        reviews = [call for call in self.calls if call[:1] == ['api']]
        self.assertEqual(reviews, [['api', '--method', 'POST', 'repos/mona/dotfiles/pulls/13/reviews',
                                    '-f', 'event=APPROVE', '-f', 'commit_id=sha13']])
        self.assertTrue(self.values['approved'].startswith('Approved · mona/dotfiles#13'), self.values['approved'])

    def test_a_refused_action_leaves_the_first_line_of_its_error_on_the_row(self):
        self.assertTrue(self.values['refused'].startswith(
            'X Pull request octocat/example#99 is not mergeable: the base branch policy prohibits the merge. · '),
            self.values['refused'])
        self.assertNotIn('--auto flag', self.values['refused'])

    def test_a_closed_card_forgets_the_outcomes_and_offers_the_actions_again(self):
        self.assertEqual(self.values['reopened'], [True, ['Open in the sidebar', 'Open on GitHub', 'Rerun failed'], ['Rerun failed']])

FETCH_HARNESS = """//@ pragma UseQApplication
import qs.modules.common
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    StepTimer {
        interval: 100
        running: true
        onFired: {
            if (Github.ownPrs.length === 0)
                return;
            running = false;
            console.log("TEST read: " + JSON.stringify(Github.ownPrs.map(pr => [pr.number, pr.checkStatus, pr.failedChecks])));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
"""

# GitHub's answer to the pull request search: a check run and a status context that failed, each with one that
# didn't, and one pull request whose head has no checks at all.
SEARCH_ANSWER = {'data': {'review': {'nodes': []}, 'own': {'nodes': [
    {'number': 3, 'title': 'Failing', 'url': 'https://github.com/octocat/example/pull/3', 'isDraft': False,
     'headRefOid': 'sha3', 'updatedAt': '2026-12-19T10:00:00Z', 'author': {'login': 'octocat'},
     'repository': {'nameWithOwner': 'octocat/example'},
     'commits': {'nodes': [{'commit': {'statusCheckRollup': {'state': 'FAILURE', 'contexts': {'nodes': [
         {'name': 'lint', 'conclusion': 'SUCCESS'}, {'name': 'tests (arch)', 'conclusion': 'FAILURE'},
         {'name': 'build', 'conclusion': 'TIMED_OUT'}, {'name': 'docs', 'conclusion': 'SKIPPED'},
         {'name': 'running', 'conclusion': None},
         {'context': 'ci/legacy', 'state': 'ERROR'}, {'context': 'ci/ok', 'state': 'SUCCESS'}]}}}}]}},
    {'number': 4, 'title': 'No checks', 'url': 'https://github.com/octocat/example/pull/4', 'isDraft': False,
     'headRefOid': 'sha4', 'updatedAt': '2026-12-19T10:00:00Z', 'author': {'login': 'octocat'},
     'repository': {'nameWithOwner': 'octocat/example'}, 'commits': {'nodes': [{'commit': {'statusCheckRollup': None}}]}},
]}}}

# Answers the shell's reads only: the search, and an empty user (so the minutes aren't asked for)
FETCH_GH = """#!/usr/bin/env python3
import sys
if sys.argv[1:3] == ['api', 'graphql']:
    print(%r)
elif sys.argv[1:3] == ['api', 'user']:
    print('{}')
elif sys.argv[1:3] == ['api', 'user/orgs']:
    print('[]')
else:
    sys.exit(1)
"""


class GithubChecksFetchTest(ShellHarnessTest):
    SHELL = FETCH_HARNESS
    CONFIG = {'bar': {'github': {'enable': True}}}

    def run_once(self):
        tools = Path(tempfile.mkdtemp(prefix='github-fetch-bin-'))
        (tools / 'gh').write_text(FETCH_GH % json.dumps(SEARCH_ANSWER))
        (tools / 'gh').chmod(0o755)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{tools}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.read = json.loads(self.run_harness()['read'])

    def test_a_pull_request_names_the_checks_that_failed_on_its_head(self):
        self.assertEqual(self.read, [[3, 'FAILURE', ['tests (arch)', 'build', 'ci/legacy']], [4, None, []]])


RUNNING_HARNESS = """//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar.github
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    GithubPopup { id: popup }
    function rows(item, result = {}) {
        if (item.modelData?.number > 0 && item.subtitle !== undefined)
            result[item.modelData.number] = [item.subtitle, item.subtitleShort];
        for (const child of item.children)
            harness.rows(child, result);
        return result;
    }
    StepTimer {
        interval: 100
        running: true
        onFired: {
            const rows = harness.rows(popup.contentItem);
            if (Object.keys(rows).length < 8 || !Github.account.has)
                return;
            running = false;
            console.log("TEST rows: " + JSON.stringify(rows));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
"""

# A gh that gives a check's start and the checks' number only to a query that asks for them, as GitHub does, and counts
# the searches
RUNNING_GH = """#!/usr/bin/env python3
import datetime, json, pathlib, sys
args = sys.argv[1:]
if args[:2] == ['api', 'user']:
    sys.exit(print(json.dumps({'login': 'octocat', 'name': '', 'html_url': 'https://github.com/octocat'})))
if args[:2] != ['api', 'graphql']:
    sys.exit(print('[]') if args[:2] == ['api', 'user/orgs'] else 1)
query = ' '.join(args)
with (pathlib.Path(__file__).parent / 'searches').open('a') as asked:
    asked.write('.')
def ago(minutes):
    return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes, seconds=20)).strftime('%Y-%m-%dT%H:%M:%SZ')
def run(conclusion=None, minutes=None):
    return {'name': 'check', 'conclusion': conclusion, **({'startedAt': minutes and ago(minutes)} if 'startedAt' in query else {})}
def status(state, minutes):
    return {'context': 'ci', 'state': state, **({'createdAt': ago(minutes)} if 'createdAt' in query else {})}
def pull(number, state, checks, total=None, draft=False, review=None):
    contexts = {'nodes': checks, **({'totalCount': total or len(checks)} if 'totalCount' in query else {})}
    return {'number': number, 'title': f'Pull {number}', 'url': f'https://github.com/octocat/example/pull/{number}', 'isDraft': draft,
            'updatedAt': ago(180), 'author': {'login': 'octocat'}, 'repository': {'nameWithOwner': 'octocat/example'}, 'reviewDecision': review,
            'commits': {'nodes': [{'commit': {'statusCheckRollup': {'state': state, 'contexts': contexts}}}]}}
print(json.dumps({'data': {'review': {'nodes': [
    pull(1, 'PENDING', [run('SUCCESS', 40), run('SKIPPED', 40), run(None, 5), run(None, 12), run()]),
    pull(2, 'PENDING', [run('SUCCESS', 200), run(None, 125)], total=51),
    pull(3, 'PENDING', [run(), run()]),
    pull(4, 'PENDING', [status('SUCCESS', 90), status('PENDING', 60)], review='APPROVED')]},
  'own': {'nodes': [
    pull(5, 'FAILURE', [run('FAILURE', 30), run(None, 30)]), pull(6, 'SUCCESS', [run('SUCCESS', 30)]),
    pull(7, 'PENDING', [run(None, 30)], draft=True), pull(8, 'SUCCESS', [run('SUCCESS', 30)], review='APPROVED')]}}}))
"""


class GithubRunningChecksTest(ShellHarnessTest):
    """A pull request whose checks run says in its row, after which it is, how many are done and for how long, from the one search"""
    SHELL = RUNNING_HARNESS
    CONFIG = {'bar': {'github': {'enable': True}}}

    def run_once(self):
        self.stub_bar_popups()
        tools = Path(tempfile.mkdtemp(prefix='github-running-bin-'))
        (tools / 'gh').write_text(RUNNING_GH)
        (tools / 'gh').chmod(0o755)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{tools}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.rows = json.loads(self.run_harness()['rows'])
        self.searches = len((tools / 'searches').read_text())

    def test_it_counts_the_checks_done_and_the_time_of_the_one_that_has_run_the_longest(self):
        self.assertEqual(self.rows['1'], ['octocat/example#1 · Checks running: 2 of 5 done · 12 min · octocat', 'octocat/example#1 · 2 of 5 checks · 12 min'])
        self.assertEqual(self.rows['4'][0], 'octocat/example#4 · Checks running: 1 of 2 done · 1 h · octocat') # A status, approved already

    def test_what_github_did_not_say_is_left_out(self):
        self.assertEqual(self.rows['2'], ['octocat/example#2 · Checks running · 2 h 5 min · octocat', 'octocat/example#2 · Running · 2 h 5 min']) # The first of 51: no count
        self.assertEqual(self.rows['3'][0], 'octocat/example#3 · Checks running: 0 of 2 done · octocat') # Waiting for a machine: no time

    def test_a_row_with_none_running_reads_as_before(self):
        self.assertEqual({number: self.rows[number] for number in '5678'}, {
            '5': ['check failed · octocat/example#5 · 3h ago', ''], '6': ['octocat/example#6 · 3h ago', ''],
            '7': ['octocat/example#7 · 3h ago', ''], '8': ['octocat/example#8 · 3h ago', '']})

    def test_it_costs_no_other_search(self):
        self.assertEqual(self.searches, 1)


REFRESH_HARNESS = """//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar.github
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    GithubPopup { id: popup }
    function texts(item, result = []) {
        if (!item.visible)
            return result;
        if (typeof item.text === "string" && item.text.length > 0)
            result.push(item.text);
        for (const child of item.children)
            harness.texts(child, result);
        return result;
    }
    function say(key) {
        console.log("TEST " + key + ": " + JSON.stringify(harness.texts(popup.contentItem)));
    }
    property int step: 0
    readonly property var steps: [
        [() => Config.ready && Github.own.status === "loading", () => {}],
        [() => true, () => harness.say("first load")], // A tick later, its rows made
        [() => Github.account.has && Github.own.has && Github.minutes.has, () => Github.refresh()],
        [() => [Github.account, Github.own, Github.minutes].every(load => load.error.length > 0), () => {}],
        [() => true, () => {
            harness.say("failed refresh");
            Github.refreshPrs();
            console.log("TEST error while it retries: " + JSON.stringify([Github.own.refreshing, Github.lastError]));
        }],
        [() => Github.ownPrs.some(pr => pr.number === 3), () => {}],
        [() => true, () => {
            harness.say("half an answer");
            Github.refreshPrs();
        }],
        [() => !Github.review.refreshing, () => {}],
        [() => true, () => {
            harness.say("none, with an error");
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
    StepTimer {
        interval: 100
        running: harness.step < harness.steps.length
        onFired: {
            const [until, then] = harness.steps[harness.step];
            if (until()) {
                harness.step++;
                then();
            }
        }
    }
}
"""

# Each question answers the first time and fails the second; the third search has the user's own pull requests and an
# error in place of the reviews, as when an organisation refuses them; the fourth has the error and an empty list.
REFRESH_GH = """#!/usr/bin/env python3
import json, pathlib, sys, time
args = sys.argv[1:]
kind = 'search' if args[1] == 'graphql' else 'orgs' if args[1] == 'user/orgs' else 'user' if args[1] == 'user' else 'minutes'
asked = pathlib.Path(%r) / kind
asked.write_text(asked.read_text() + '.' if asked.exists() else '.')
times = len(asked.read_text())
def pull(number, title):
    return {'number': number, 'title': title, 'url': f'https://github.com/octocat/example/pull/{number}', 'author': {'login': 'octocat'}}
if times == 2:
    sys.exit('error connecting to api.github.com')
if kind == 'search' and times == 1:
    time.sleep(1)
    print(json.dumps({'data': {'review': {'nodes': [pull(1, 'Asked of me')]}, 'own': {'nodes': [pull(2, 'Mine')]}}}))
elif kind == 'search':
    print(json.dumps({'data': {'review': None if times == 3 else {'nodes': []}, 'own': {'nodes': [pull(3, 'Mine, newer')]}},
                      'errors': [{'path': ['review'], 'message': 'Resource protected by SAML'}]}))
    sys.exit(1)
elif kind == 'user':
    print(json.dumps({'login': 'octocat', 'name': 'Mona', 'html_url': 'https://github.com/octocat'}))
elif kind == 'orgs':
    print('[]')
else:
    print(json.dumps({'usageItems': [{'unitType': 'Minutes', 'grossQuantity': 694}]}))
"""


class GithubRefreshTest(ShellHarnessTest):
    SHELL = REFRESH_HARNESS
    CONFIG = {'bar': {'github': {'enable': True}}}

    def run_once(self):
        self.stub_bar_popups()
        tools = Path(tempfile.mkdtemp(prefix='github-refresh-bin-'))
        (tools / 'gh').write_text(REFRESH_GH % str(tools))
        (tools / 'gh').chmod(0o755)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{tools}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.values = {key: json.loads(value) for key, value in self.run_harness().items()}

    def test_the_first_load_says_it_checks_never_that_there_are_none(self):
        said = self.values['first load']
        self.assertEqual(said.count('Checking…'), 2, said)
        self.assertNotIn('No pull requests to review.', said)
        self.assertNotIn('None open in your repositories.', said)

    def test_a_failed_refresh_keeps_the_pull_requests_the_profile_and_the_minutes(self):
        said = self.values['failed refresh']
        for text in ('Asked of me', 'Mine', 'Mona', 'Profile', 'Open GitHub billing', 'error connecting to api.github.com'):
            self.assertIn(text, said)
        # Reviews, your own and the minutes, each from when
        self.assertEqual(len([text for text in said if text.startswith(("Couldn't refresh · from", 'As of'))]), 3, said)

    def test_the_error_stays_while_it_tries_again(self):
        self.assertEqual(self.values['error while it retries'], [True, 'error connecting to api.github.com'])

    def test_a_search_that_fails_alone_keeps_its_rows_and_the_other_takes_its_answer(self):
        said = self.values['half an answer']
        self.assertIn('Mine, newer', said)
        self.assertNotIn('Mine', said)
        self.assertIn('Asked of me', said)
        self.assertIn('Resource protected by SAML', said)

    def test_an_empty_list_with_an_error_beside_it_is_the_list(self):
        said = self.values['none, with an error']
        self.assertNotIn('Asked of me', said)
        self.assertIn('Resource protected by SAML', said)


class GithubWithoutGhTest(ShellHarnessTest):
    SHELL = REFRESH_HARNESS[:REFRESH_HARNESS.index('        [() => Config.ready')] + """
        [() => Config.ready && [Github.own, Github.review].every(load => load.error.length > 0), () => {}],
        [() => true, () => {
            harness.say("no gh");
            console.log("TEST load ok: true");
            Qt.quit();
        }],
""" + REFRESH_HARNESS[REFRESH_HARNESS.index('    ]\n    StepTimer'):]
    CONFIG = {'bar': {'github': {'enable': True}}}

    def run_once(self):
        self.stub_bar_popups()
        tools = Path(tempfile.mkdtemp(prefix='github-no-gh-bin-'))
        (tools / 'gh').write_text('#!/no/such/program\n')  # As with no gh at all, it can't be started
        (tools / 'gh').chmod(0o755)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{tools}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        self.values = {key: json.loads(value) for key, value in self.run_harness().items()}

    def test_a_gh_that_cannot_start_is_an_error_not_a_wait(self):
        self.assertNotIn('Checking…', self.values['no gh'])


if __name__ == '__main__':
    unittest.main()
